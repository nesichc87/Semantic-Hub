from datetime import datetime, timedelta, timezone

import pytest
from argon2 import PasswordHasher
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.api.routes import auth as auth_routes
from app.api.routes import sources as source_routes
from app.auth.accounts import AccountStore
from app.auth.dependencies import CSRF_COOKIE, CSRF_HEADER, AuthServices
from app.auth.rate_limit import LoginRateLimiter
from app.auth.sessions import SessionStore
from app.auth.settings import USER_PROPOSALS, SettingsStore
from app.catalog.db import upgrade_database
from app.catalog.repository import SourceCatalog
from app.catalog.runtime import BUILTIN_IDS, BUILTIN_PREFIXES, CatalogState
from app.catalog.seed import SeedSource


PASSWORD = "correct horse battery"
FAST_HASHER = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)


def rdf_entry(source_id="demo", prefix="demo:"):
    return {
        "type": "rdf",
        "config": {
            "id": source_id,
            "prefix": prefix,
            "namespace": "https://data.example/demo#",
            "locations": ["https://data.example/demo.ttl"],
            "format": "turtle",
        },
    }


@pytest.fixture
def engine(catalog_url):
    upgrade_database(catalog_url)
    engine = create_engine(catalog_url)
    yield engine
    engine.dispose()


@pytest.fixture
def auth(engine):
    return AuthServices(
        accounts=AccountStore(engine, hasher=FAST_HASHER),
        sessions=SessionStore(engine),
        limiter=LoginRateLimiter(),
        settings=SettingsStore(engine),
        cookie_secure=False,
    )


@pytest.fixture
def catalog_state(engine):
    catalog = SourceCatalog(
        engine, reserved_prefixes=BUILTIN_PREFIXES, reserved_ids=BUILTIN_IDS
    )
    return CatalogState(engine=engine, catalog=catalog)


def make_app(auth, catalog_state, worker=None):
    app = FastAPI()
    app.state.auth = auth
    app.state.catalog = catalog_state
    app.state.worker = worker
    app.include_router(auth_routes.router, prefix="/api")
    app.include_router(source_routes.router, prefix="/api")
    app.include_router(source_routes.seed_router, prefix="/api")
    return app


def logged_in_client(auth, catalog_state, role, worker=None):
    """Client with a session of a new user and the CSRF header set."""
    auth.accounts.create_user("alice", PASSWORD, role)
    client = TestClient(make_app(auth, catalog_state, worker))
    response = client.post(
        "/api/auth/login", json={"username": "alice", "password": PASSWORD}
    )
    assert response.status_code == 200
    client.headers[CSRF_HEADER] = client.cookies.get(CSRF_COOKIE)
    return client


def test_admin_adds_source_as_proposed(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "admin")

    response = client.post("/api/sources", json={**rdf_entry(), "license": "CC BY 4.0"})

    assert response.status_code == 201
    body = response.json()
    assert body["id"] == "demo"
    assert body["type"] == "rdf"
    assert body["config"] == rdf_entry()["config"]
    assert body["prefixes"] == ["demo:"]
    assert body["status"] == "proposed"
    assert body["license"] == "CC BY 4.0"
    assert catalog_state.catalog.get("demo").status == "proposed"
    assert catalog_state.catalog.get("demo").proposed_by == "alice"


def test_add_conflicting_source_is_409(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "admin")
    assert client.post("/api/sources", json=rdf_entry()).status_code == 201

    same_id = client.post("/api/sources", json=rdf_entry(prefix="other:"))
    reserved_prefix = client.post("/api/sources", json=rdf_entry("other", "kbl:"))

    assert same_id.status_code == 409
    assert reserved_prefix.status_code == 409


def test_add_invalid_entry_is_422(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "admin")

    response = client.post("/api/sources", json={"type": "sparql", "config": {}})

    assert response.status_code == 422
    assert catalog_state.catalog.list_sources() == []


def test_user_cannot_propose_while_proposals_are_disabled(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "user")

    response = client.post("/api/sources", json=rdf_entry())

    assert response.status_code == 403
    assert response.json() == {"detail": "User proposals are disabled"}
    assert catalog_state.catalog.get("demo") is None


def test_add_source_needs_login(auth, catalog_state):
    client = TestClient(make_app(auth, catalog_state))

    assert client.post("/api/sources", json=rdf_entry()).status_code == 401


def test_add_source_without_catalog_is_503(auth):
    client = logged_in_client(auth, CatalogState(), "admin")

    assert client.post("/api/sources", json=rdf_entry()).status_code == 503

def make_active(catalog, source_id="demo"):
    """Add a source and move it to active, with a reason as after a failed reload."""
    catalog.add(rdf_entry(source_id, f"{source_id}:"), license="CC BY 4.0")
    catalog.set_status(source_id, "approved")
    catalog.set_status(source_id, "loading")
    catalog.set_status(source_id, "active", "Last reload failed: host.example")


def test_public_list_shows_only_active_sources_without_reason(auth, catalog_state):
    make_active(catalog_state.catalog)
    catalog_state.catalog.add(rdf_entry("draft", "draft:"))
    client = TestClient(make_app(auth, catalog_state))

    response = client.get("/api/sources")

    assert response.status_code == 200
    assert [source["id"] for source in response.json()] == ["demo"]
    assert response.json()[0]["status_reason"] is None


def test_user_list_shows_only_active_sources(auth, catalog_state):
    make_active(catalog_state.catalog)
    catalog_state.catalog.add(rdf_entry("draft", "draft:"))
    client = logged_in_client(auth, catalog_state, "user")

    response = client.get("/api/sources")

    assert [source["id"] for source in response.json()] == ["demo"]


def test_admin_list_shows_all_sources_with_reason(auth, catalog_state):
    make_active(catalog_state.catalog)
    catalog_state.catalog.add(rdf_entry("draft", "draft:"))
    client = logged_in_client(auth, catalog_state, "admin")

    body = {source["id"]: source for source in client.get("/api/sources").json()}

    assert set(body) == {"demo", "draft"}
    assert body["demo"]["status_reason"] == "Last reload failed: host.example"
    assert body["draft"]["status"] == "proposed"


def test_public_detail_of_active_source(auth, catalog_state):
    make_active(catalog_state.catalog)
    client = TestClient(make_app(auth, catalog_state))

    response = client.get("/api/sources/demo")

    assert response.status_code == 200
    assert response.json()["license"] == "CC BY 4.0"
    assert response.json()["status_reason"] is None
    assert response.json()["loads"] is None


def test_hidden_and_unknown_source_look_the_same_to_public(auth, catalog_state):
    catalog_state.catalog.add(rdf_entry("draft", "draft:"))
    client = TestClient(make_app(auth, catalog_state))

    hidden = client.get("/api/sources/draft")
    unknown = client.get("/api/sources/nothing")

    assert hidden.status_code == 404
    assert hidden.json() == {"detail": "Unknown source ID: draft"}
    assert unknown.json() == {"detail": "Unknown source ID: nothing"}


def test_admin_detail_shows_reason_and_latest_loads(auth, catalog_state):
    catalog = catalog_state.catalog
    make_active(catalog)
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    for minute in range(12):
        at = start + timedelta(minutes=minute)
        catalog.record_load("demo", at, at, "ok", f"concepts: {minute}", False)
    client = logged_in_client(auth, catalog_state, "admin")

    body = client.get("/api/sources/demo").json()

    assert body["status_reason"] == "Last reload failed: host.example"
    assert len(body["loads"]) == 10
    assert body["loads"][0]["message"] == "concepts: 11"
    assert body["loads"][-1]["message"] == "concepts: 2"


def test_list_without_catalog_is_503(auth):
    client = TestClient(make_app(auth, CatalogState()))

    assert client.get("/api/sources").status_code == 503


class FakeWorker:
    """Records queued and removed source IDs instead of using a registry."""

    def __init__(self):
        self.queued = []
        self.removed = []

    def enqueue(self, source_id, refresh=False):
        self.queued.append((source_id, refresh))

    def remove(self, source_id):
        self.removed.append(source_id)


def test_admin_approves_source_and_queues_it(auth, catalog_state):
    worker = FakeWorker()
    catalog_state.catalog.add(rdf_entry())
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.post("/api/sources/demo/approve", json={"license": " CC BY 4.0 "})

    assert response.status_code == 202
    assert response.json()["status"] == "approved"
    assert response.json()["license"] == "CC BY 4.0"
    assert worker.queued == [("demo", False)]


def test_approve_needs_license(auth, catalog_state):
    worker = FakeWorker()
    catalog_state.catalog.add(rdf_entry())
    client = logged_in_client(auth, catalog_state, "admin", worker)

    missing = client.post("/api/sources/demo/approve", json={})
    blank = client.post("/api/sources/demo/approve", json={"license": "   "})

    assert missing.status_code == 422
    assert blank.status_code == 422
    assert catalog_state.catalog.get("demo").status == "proposed"
    assert worker.queued == []


def test_approve_unknown_source_is_404(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "admin", FakeWorker())

    response = client.post("/api/sources/nothing/approve", json={"license": "MIT"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Unknown source ID: nothing"}


def test_approve_from_wrong_status_is_409(auth, catalog_state):
    worker = FakeWorker()
    make_active(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.post("/api/sources/demo/approve", json={"license": "MIT"})

    assert response.status_code == 409
    assert worker.queued == []


def test_approve_needs_admin_role(auth, catalog_state):
    catalog_state.catalog.add(rdf_entry())
    client = logged_in_client(auth, catalog_state, "user", FakeWorker())

    response = client.post("/api/sources/demo/approve", json={"license": "MIT"})

    assert response.status_code == 403


def test_approve_without_worker_is_503(auth, catalog_state):
    catalog_state.catalog.add(rdf_entry())
    client = logged_in_client(auth, catalog_state, "admin")

    response = client.post("/api/sources/demo/approve", json={"license": "MIT"})

    assert response.status_code == 503
    assert catalog_state.catalog.get("demo").status == "proposed"


def test_admin_rejects_proposed_source_with_reason(auth, catalog_state):
    catalog_state.catalog.add(rdf_entry())
    client = logged_in_client(auth, catalog_state, "admin")

    response = client.post("/api/sources/demo/reject", json={"reason": " Duplicate of QUDT "})

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert response.json()["status_reason"] == "Duplicate of QUDT"


def test_reject_needs_reason(auth, catalog_state):
    catalog_state.catalog.add(rdf_entry())
    client = logged_in_client(auth, catalog_state, "admin")

    response = client.post("/api/sources/demo/reject", json={"reason": "   "})

    assert response.status_code == 422
    assert catalog_state.catalog.get("demo").status == "proposed"


def test_reject_unknown_source_is_404(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "admin")

    response = client.post("/api/sources/nothing/reject", json={"reason": "Duplicate"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Unknown source ID: nothing"}


def test_reject_from_wrong_status_is_409(auth, catalog_state):
    make_active(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "admin")

    response = client.post("/api/sources/demo/reject", json={"reason": "Duplicate"})

    assert response.status_code == 409
    assert catalog_state.catalog.get("demo").status == "active"


def test_reject_needs_admin_role(auth, catalog_state):
    catalog_state.catalog.add(rdf_entry())
    client = logged_in_client(auth, catalog_state, "user")

    response = client.post("/api/sources/demo/reject", json={"reason": "Duplicate"})

    assert response.status_code == 403


def test_admin_reloads_active_source_from_network(auth, catalog_state):
    worker = FakeWorker()
    make_active(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.post("/api/sources/demo/reload")

    assert response.status_code == 202
    assert response.json()["status"] == "active"
    assert worker.queued == [("demo", True)]


def test_reload_of_not_loadable_source_is_409(auth, catalog_state):
    worker = FakeWorker()
    catalog_state.catalog.add(rdf_entry())
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.post("/api/sources/demo/reload")

    assert response.status_code == 409
    assert worker.queued == []


def test_reload_unknown_source_is_404(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "admin", FakeWorker())

    response = client.post("/api/sources/nothing/reload")

    assert response.status_code == 404
    assert response.json() == {"detail": "Unknown source ID: nothing"}


def test_reload_needs_admin_role(auth, catalog_state):
    make_active(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "user", FakeWorker())

    assert client.post("/api/sources/demo/reload").status_code == 403


def test_reload_without_worker_is_503(auth, catalog_state):
    make_active(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "admin")

    assert client.post("/api/sources/demo/reload").status_code == 503


def test_admin_disables_active_source_and_removes_it(auth, catalog_state):
    worker = FakeWorker()
    make_active(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.post("/api/sources/demo/disable")

    assert response.status_code == 200
    assert response.json()["status"] == "disabled"
    assert worker.removed == ["demo"]


def test_disable_from_wrong_status_is_409(auth, catalog_state):
    worker = FakeWorker()
    catalog_state.catalog.add(rdf_entry())
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.post("/api/sources/demo/disable")

    assert response.status_code == 409
    assert worker.removed == []


def test_disable_unknown_source_is_404(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "admin", FakeWorker())

    response = client.post("/api/sources/nothing/disable")

    assert response.status_code == 404
    assert response.json() == {"detail": "Unknown source ID: nothing"}


def test_disable_needs_admin_role(auth, catalog_state):
    make_active(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "user", FakeWorker())

    assert client.post("/api/sources/demo/disable").status_code == 403


def test_disable_without_worker_is_503(auth, catalog_state):
    make_active(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "admin")

    response = client.post("/api/sources/demo/disable")

    assert response.status_code == 503
    assert catalog_state.catalog.get("demo").status == "active"


def demo_seeds():
    return [
        SeedSource(id="demo", description="Demo vocabulary", license="CC BY 4.0", entry=rdf_entry()),
        SeedSource(
            id="other", description="Other vocabulary", license="MIT", entry=rdf_entry("other", "other:")
        ),
    ]


def test_admin_lists_seed_sources_with_catalog_flag(auth, catalog_state):
    catalog_state.catalog.add(rdf_entry("other", "other:"))
    client = logged_in_client(auth, catalog_state, "admin")
    client.app.state.seeds = demo_seeds()

    response = client.get("/api/seed-sources")

    assert response.status_code == 200
    assert [(seed["id"], seed["in_catalog"]) for seed in response.json()] == [
        ("demo", False),
        ("other", True),
    ]
    assert response.json()[0]["license"] == "CC BY 4.0"


def test_admin_activates_seed_source(auth, catalog_state):
    worker = FakeWorker()
    client = logged_in_client(auth, catalog_state, "admin", worker)
    client.app.state.seeds = demo_seeds()

    response = client.post("/api/seed-sources/demo/activate", json={"license_confirmed": True})

    assert response.status_code == 202
    assert response.json()["status"] == "approved"
    assert response.json()["license"] == "CC BY 4.0"
    assert worker.queued == [("demo", False)]


def test_activate_needs_license_confirmation(auth, catalog_state):
    worker = FakeWorker()
    client = logged_in_client(auth, catalog_state, "admin", worker)
    client.app.state.seeds = demo_seeds()

    response = client.post("/api/seed-sources/demo/activate", json={"license_confirmed": False})

    assert response.status_code == 422
    assert catalog_state.catalog.get("demo") is None
    assert worker.queued == []


def test_activate_unknown_seed_is_404(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "admin", FakeWorker())
    client.app.state.seeds = demo_seeds()

    response = client.post("/api/seed-sources/nothing/activate", json={"license_confirmed": True})

    assert response.status_code == 404
    assert response.json() == {"detail": "Unknown seed source: nothing"}


def test_activate_seed_already_in_catalog_is_409(auth, catalog_state):
    worker = FakeWorker()
    catalog_state.catalog.add(rdf_entry())
    client = logged_in_client(auth, catalog_state, "admin", worker)
    client.app.state.seeds = demo_seeds()

    response = client.post("/api/seed-sources/demo/activate", json={"license_confirmed": True})

    assert response.status_code == 409
    assert worker.queued == []


def test_seed_sources_need_admin_role(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "user")
    client.app.state.seeds = demo_seeds()

    assert client.get("/api/seed-sources").status_code == 403


def test_seed_sources_without_seed_list_is_503(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "admin")

    assert client.get("/api/seed-sources").status_code == 503


def test_license_longer_than_200_characters_is_422(auth, catalog_state):
    worker = FakeWorker()
    catalog_state.catalog.add(rdf_entry("other", "other:"))
    client = logged_in_client(auth, catalog_state, "admin", worker)

    added = client.post("/api/sources", json={**rdf_entry(), "license": "x" * 201})
    too_long = client.post("/api/sources/other/approve", json={"license": "x" * 201})
    just_fits = client.post("/api/sources/other/approve", json={"license": "x" * 200})

    assert added.status_code == 422
    assert catalog_state.catalog.get("demo") is None
    assert too_long.status_code == 422
    assert just_fits.status_code == 202


def test_user_proposes_source_when_proposals_are_enabled(auth, catalog_state):
    auth.settings.set(USER_PROPOSALS, True)
    client = logged_in_client(auth, catalog_state, "user")

    response = client.post("/api/sources", json={**rdf_entry(), "license": "MIT"})

    assert response.status_code == 201
    assert response.json()["status"] == "proposed"
    assert catalog_state.catalog.get("demo").proposed_by == "alice"


def add_proposals(catalog):
    """Sources of alice (rejected, failed) and bob (active, pending)."""
    catalog.add(rdf_entry("mine", "mine:"), proposed_by="alice")
    catalog.set_status("mine", "rejected", "Duplicate")
    catalog.add(rdf_entry("failed", "failed:"), proposed_by="alice")
    catalog.set_status("failed", "approved")
    catalog.set_status("failed", "loading")
    catalog.set_status("failed", "error", "Fetch failed: host.example")
    catalog.add(rdf_entry("theirs", "theirs:"), proposed_by="bob")
    catalog.set_status("theirs", "approved")
    catalog.set_status("theirs", "loading")
    catalog.set_status("theirs", "active")
    catalog.add(rdf_entry("pending", "pending:"), proposed_by="bob")


def test_user_sees_active_and_own_sources(auth, catalog_state):
    add_proposals(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "user")

    body = {source["id"]: source for source in client.get("/api/sources").json()}

    assert set(body) == {"mine", "failed", "theirs"}
    assert body["mine"]["status_reason"] == "Duplicate"
    assert body["mine"]["proposed_by"] == "alice"
    assert body["failed"]["status_reason"] is None
    assert body["theirs"]["proposed_by"] is None


def test_user_sees_details_of_own_proposal_only(auth, catalog_state):
    add_proposals(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "user")

    own = client.get("/api/sources/mine")
    other = client.get("/api/sources/pending")

    assert own.status_code == 200
    assert own.json()["status_reason"] == "Duplicate"
    assert own.json()["loads"] is None
    assert other.status_code == 404


def test_proposer_is_hidden_from_public_and_shown_to_admin(auth, catalog_state):
    add_proposals(catalog_state.catalog)
    public = TestClient(make_app(auth, catalog_state))
    admin = logged_in_client(auth, catalog_state, "admin")

    assert public.get("/api/sources/theirs").json()["proposed_by"] is None
    assert admin.get("/api/sources/pending").json()["proposed_by"] == "bob"
