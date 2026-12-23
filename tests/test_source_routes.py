from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import auth as auth_routes
from app.api.routes import sources as source_routes
from app.auth.dependencies import CSRF_COOKIE, CSRF_HEADER
from app.auth.settings import USER_PROPOSALS
from app.catalog.downloads import DownloadEntry
from app.catalog.repository import SourceCatalog
from app.catalog.runtime import BUILTIN_IDS, BUILTIN_PREFIXES, CatalogState
from app.catalog.seed import SeedSource
from app.fetch.safe_fetcher import BlockedAddressError, FetchError, FetchResult


PASSWORD = "correct horse battery"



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
def catalog_state(engine):
    catalog = SourceCatalog(
        engine, reserved_prefixes=BUILTIN_PREFIXES, reserved_ids=BUILTIN_IDS
    )
    return CatalogState(engine=engine, catalog=catalog)


def make_app(auth, catalog_state, worker=None, fetcher=None):
    app = FastAPI()
    app.state.auth = auth
    app.state.catalog = catalog_state
    app.state.worker = worker
    app.state.fetcher = fetcher
    app.include_router(auth_routes.router, prefix="/api")
    app.include_router(source_routes.router, prefix="/api")
    app.include_router(source_routes.seed_router, prefix="/api")
    return app


def logged_in_client(auth, catalog_state, role, worker=None, fetcher=None):
    """Client with a session of a new user and the CSRF header set."""
    auth.accounts.create_user("alice", PASSWORD, role)
    client = TestClient(make_app(auth, catalog_state, worker, fetcher))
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
    reserved_prefix = client.post("/api/sources", json=rdf_entry("other", "mock:"))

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
    """Records queued, removed and forgotten source IDs instead of using a registry."""

    def __init__(self):
        self.queued = []
        self.removed = []
        self.forgotten = []

    def enqueue(self, source_id, refresh=False):
        self.queued.append((source_id, refresh))

    def remove(self, source_id):
        self.removed.append(source_id)

    def forget(self, source_id):
        self.forgotten.append(source_id)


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


def make_disabled(catalog, source_id="demo"):
    make_active(catalog, source_id)
    catalog.set_status(source_id, "disabled")


def test_admin_deletes_disabled_source(auth, catalog_state):
    worker = FakeWorker()
    make_disabled(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.delete("/api/sources/demo")

    assert response.status_code == 204
    assert response.content == b""
    assert catalog_state.catalog.get("demo") is None
    assert worker.forgotten == ["demo"]
    assert client.get("/api/sources/demo").status_code == 404


def test_admin_deletes_rejected_source(auth, catalog_state):
    catalog_state.catalog.add(rdf_entry())
    catalog_state.catalog.set_status("demo", "rejected", "Wrong prefix")
    client = logged_in_client(auth, catalog_state, "admin", FakeWorker())

    assert client.delete("/api/sources/demo").status_code == 204
    assert catalog_state.catalog.list_sources() == []


def test_delete_of_active_source_is_409_and_keeps_its_files(auth, catalog_state):
    worker = FakeWorker()
    make_active(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.delete("/api/sources/demo")

    assert response.status_code == 409
    assert response.json() == {"detail": "Source 'demo' cannot be deleted in status active"}
    assert catalog_state.catalog.get("demo").status == "active"
    assert worker.forgotten == []


def test_delete_keeps_source_if_its_files_cannot_be_removed(auth, catalog_state):
    class LockedFilesWorker(FakeWorker):
        def forget(self, source_id):
            raise PermissionError("file in use")

    make_disabled(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "admin", LockedFilesWorker())

    response = client.delete("/api/sources/demo")

    assert response.status_code == 500
    assert response.json() == {
        "detail": "Cached files of source 'demo' could not be removed; the source was not deleted"
    }
    assert catalog_state.catalog.get("demo").status == "disabled"


def test_delete_unknown_source_is_404(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "admin", FakeWorker())

    response = client.delete("/api/sources/nothing")

    assert response.status_code == 404
    assert response.json() == {"detail": "Unknown source ID: nothing"}


def test_delete_needs_admin_role(auth, catalog_state):
    worker = FakeWorker()
    make_disabled(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "user", worker)

    assert client.delete("/api/sources/demo").status_code == 403
    assert catalog_state.catalog.get("demo") is not None
    assert worker.forgotten == []


def test_delete_needs_login(auth, catalog_state):
    worker = FakeWorker()
    make_disabled(catalog_state.catalog)
    client = TestClient(make_app(auth, catalog_state, worker))

    assert client.delete("/api/sources/demo").status_code == 401
    assert catalog_state.catalog.get("demo") is not None
    assert worker.forgotten == []


@pytest.mark.parametrize("token", [None, "wrong"])
def test_delete_needs_csrf_token(auth, catalog_state, token):
    worker = FakeWorker()
    make_disabled(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "admin", worker)
    del client.headers[CSRF_HEADER]
    headers = {CSRF_HEADER: token} if token else {}

    assert client.delete("/api/sources/demo", headers=headers).status_code == 403
    assert catalog_state.catalog.get("demo") is not None
    assert worker.forgotten == []


def test_delete_without_worker_is_503(auth, catalog_state):
    make_disabled(catalog_state.catalog)
    client = logged_in_client(auth, catalog_state, "admin")

    assert client.delete("/api/sources/demo").status_code == 503
    assert catalog_state.catalog.get("demo").status == "disabled"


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


class FakeFetcher:
    """Answers with prepared bodies and content types, or raises a prepared error."""

    def __init__(self, answers):
        self.answers = answers

    def fetch(self, location, fmt=None):
        answer = self.answers.get(location)
        if answer is None:
            raise FetchError(f"Fetching failed: {location}")
        if isinstance(answer, Exception):
            raise answer
        body, content_type = answer
        return FetchResult(body, content_type)

    def __call__(self, location, fmt):
        return self.fetch(location, fmt).body


VOCAB_URL = "https://data.example/vocab/"
VOCAB_TTL = b"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix ex: <https://data.example/vocab#> .

ex:Wire a owl:Class ;
    rdfs:label "Wire"@en .
ex:Cable a owl:Class ;
    rdfs:label "Cable"@en .
"""


def preview_client(auth, catalog_state, answers, role="admin"):
    return logged_in_client(auth, catalog_state, role, fetcher=FakeFetcher(answers))


def test_preview_suggests_rdf_entry_with_format_from_content_type(auth, catalog_state):
    client = preview_client(auth, catalog_state, {VOCAB_URL: (VOCAB_TTL, "text/turtle")})

    response = client.post("/api/sources/preview", json={"location": VOCAB_URL})

    assert response.status_code == 200
    body = response.json()
    assert body["entry"]["type"] == "rdf"
    assert body["entry"]["config"]["id"] == "vocab"
    assert body["entry"]["config"]["format"] == "turtle"
    assert body["complete"] is True
    assert body["facts"]["triples"] == 4
    assert body["concepts"] == 2
    assert [example["name"] for example in body["examples"]] == ["Cable", "Wire"]
    assert body["warnings"] == []


def test_preview_without_login_is_401(auth, catalog_state):
    client = TestClient(make_app(auth, catalog_state, fetcher=FakeFetcher({})))

    response = client.post("/api/sources/preview", json={"location": VOCAB_URL})

    assert response.status_code == 401


def test_preview_by_user_needs_user_proposals(auth, catalog_state):
    client = preview_client(auth, catalog_state, {VOCAB_URL: (VOCAB_TTL, "text/turtle")}, "user")

    response = client.post("/api/sources/preview", json={"location": VOCAB_URL})

    assert response.status_code == 403
    assert response.json()["detail"] == "User proposals are disabled"


@pytest.mark.parametrize(
    "body",
    [{}, {"location": VOCAB_URL, "entry": rdf_entry()}],
)
def test_preview_needs_either_location_or_entry(auth, catalog_state, body):
    client = preview_client(auth, catalog_state, {})

    assert client.post("/api/sources/preview", json=body).status_code == 422


def test_preview_of_unreachable_location_is_422_with_message(auth, catalog_state):
    client = preview_client(auth, catalog_state, {})

    response = client.post("/api/sources/preview", json={"location": VOCAB_URL})

    assert response.status_code == 422
    assert response.json()["detail"] == f"Fetching failed: {VOCAB_URL}"


def test_preview_of_blocked_location_does_not_reveal_the_address(auth, catalog_state):
    blocked = BlockedAddressError("Address not allowed for host internal.example: 10.0.0.1")
    client = preview_client(auth, catalog_state, {VOCAB_URL: blocked})

    response = client.post("/api/sources/preview", json={"location": VOCAB_URL})

    assert response.status_code == 422
    assert "not allowed" in response.json()["detail"]
    assert "10.0.0.1" not in response.json()["detail"]
    assert "internal.example" not in response.json()["detail"]


def test_preview_without_detectable_format_is_422(auth, catalog_state):
    client = preview_client(
        auth, catalog_state, {VOCAB_URL: (VOCAB_TTL, "application/octet-stream")}
    )

    response = client.post("/api/sources/preview", json={"location": VOCAB_URL})

    assert response.status_code == 422
    assert "format" in response.json()["detail"]


def test_preview_of_unparsable_rdf_is_422(auth, catalog_state):
    client = preview_client(auth, catalog_state, {VOCAB_URL: (b"not turtle {{", "text/turtle")})

    response = client.post("/api/sources/preview", json={"location": VOCAB_URL})

    assert response.status_code == 422
    assert "parse" in response.json()["detail"]


WIRES_URL = "https://data.example/wires.xsd"
WIRES_XSD = b"""<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:w="urn:wires" targetNamespace="urn:wires">
  <xs:complexType name="Wire"/>
</xs:schema>"""

UNITS_URL = "https://data.example/units.csv"
UNITS_CSV = b"Code;Name\nm;Metre\nkg;Kilogram\n"
GROUPS_CSV = b"Group;Value\na;1\na;1\n"


def test_preview_suggests_xsd_entry(auth, catalog_state):
    client = preview_client(auth, catalog_state, {WIRES_URL: (WIRES_XSD, "application/xml")})

    response = client.post("/api/sources/preview", json={"location": WIRES_URL})

    assert response.status_code == 200
    body = response.json()
    assert body["entry"]["type"] == "xsd"
    assert body["entry"]["config"]["prefix"] == "w:"
    assert body["facts"]["target_namespace"] == "urn:wires"
    assert body["concepts"] == 1
    assert body["examples"][0]["semantic_id"] == "w:Wire"


def test_preview_suggests_table_entry(auth, catalog_state):
    client = preview_client(auth, catalog_state, {UNITS_URL: (UNITS_CSV, "text/csv")})

    response = client.post("/api/sources/preview", json={"location": UNITS_URL})

    assert response.status_code == 200
    body = response.json()
    assert body["entry"]["type"] == "table"
    assert body["entry"]["config"]["columns"] == {"id": "Code", "name": "Name"}
    assert body["complete"] is True
    assert body["facts"]["header_row"] == 1
    assert body["facts"]["row_count"] == 2
    assert body["concepts"] == 2


def test_preview_of_table_without_identifier_column_is_incomplete(auth, catalog_state):
    client = preview_client(auth, catalog_state, {UNITS_URL: (GROUPS_CSV, "text/csv")})

    response = client.post("/api/sources/preview", json={"location": UNITS_URL})

    assert response.status_code == 200
    body = response.json()
    assert body["complete"] is False
    assert body["concepts"] is None
    assert body["examples"] is None
    assert body["warnings"] == ["Assign the identifier column."]
    assert [column["name"] for column in body["facts"]["columns"]] == ["Group", "Value"]


def test_preview_of_table_uses_given_columns(auth, catalog_state):
    client = preview_client(auth, catalog_state, {UNITS_URL: (UNITS_CSV, "text/csv")})

    response = client.post(
        "/api/sources/preview",
        json={"location": UNITS_URL, "table": {"columns": {"id": "Name"}}},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["entry"]["config"]["columns"] == {"id": "Name"}
    assert [example["semantic_id"] for example in body["examples"]] == [
        "units:Kilogram",
        "units:Metre",
    ]


DEMO_URL = "https://data.example/demo.ttl"
DEMO_TTL = b"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix demo: <https://data.example/demo#> .

demo:A rdfs:label "A"@en .
demo:B rdfs:label "B"@en .
"""


def demo_entry_with_labels():
    entry = rdf_entry()
    entry["config"]["label"] = ["http://www.w3.org/2000/01/rdf-schema#label"]
    return entry


def test_preview_checks_given_entry(auth, catalog_state):
    client = preview_client(auth, catalog_state, {DEMO_URL: (DEMO_TTL, "text/turtle")})
    entry = demo_entry_with_labels()

    response = client.post("/api/sources/preview", json={"entry": entry})

    assert response.status_code == 200
    body = response.json()
    assert body["entry"] == entry
    assert body["complete"] is True
    assert body["facts"] is None
    assert body["concepts"] == 2
    assert [example["semantic_id"] for example in body["examples"]] == ["demo:A", "demo:B"]


def test_preview_of_invalid_entry_is_422(auth, catalog_state):
    client = preview_client(auth, catalog_state, {})

    response = client.post(
        "/api/sources/preview", json={"entry": {"type": "unknown", "config": {}}}
    )

    assert response.status_code == 422
    assert "Unknown source type" in response.json()["detail"]


def test_preview_of_entry_with_unreachable_data_is_422(auth, catalog_state):
    client = preview_client(auth, catalog_state, {})

    response = client.post("/api/sources/preview", json={"entry": demo_entry_with_labels()})

    assert response.status_code == 422
    assert response.json()["detail"] == f"Fetching failed: {DEMO_URL}"


def test_preview_warns_about_existing_id_and_overlapping_prefix(auth, catalog_state):
    catalog_state.catalog.add(rdf_entry("vocab", "ex:"))
    client = preview_client(auth, catalog_state, {VOCAB_URL: (VOCAB_TTL, "text/turtle")})

    response = client.post("/api/sources/preview", json={"location": VOCAB_URL})

    assert response.status_code == 200
    assert response.json()["warnings"] == [
        "Source ID already exists: vocab",
        "Prefix 'ex:' overlaps with 'ex:' (vocab)",
    ]


def test_preview_warns_about_reserved_id_and_prefix(auth, catalog_state):
    client = preview_client(auth, catalog_state, {VOCAB_URL: (VOCAB_TTL, "text/turtle")})

    response = client.post(
        "/api/sources/preview",
        json={"location": VOCAB_URL, "source_id": "mock", "prefix": "mock:"},
    )

    assert response.status_code == 200
    assert response.json()["warnings"] == [
        "Source ID is reserved: mock",
        "Prefix 'mock:' overlaps with 'mock:' (reserved)",
    ]


def test_preview_without_catalog_says_conflicts_were_not_checked(auth):
    client = logged_in_client(
        auth,
        CatalogState(),
        "admin",
        fetcher=FakeFetcher({VOCAB_URL: (VOCAB_TTL, "text/turtle")}),
    )

    response = client.post("/api/sources/preview", json={"location": VOCAB_URL})

    assert response.status_code == 200
    assert response.json()["warnings"] == [
        "Conflicts with existing sources could not be checked"
    ]


CONTEXT_URL = "https://data.example/context.jsonld"
CONTEXT_JSON = b"""{"@context": {
    "demo": "https://data.example/demo#",
    "units": "https://units.example/",
    "codes": "https://codes.example/",
    "Wire": "demo:Wire",
    "metre": "units:metre",
    "code": "codes:code"
}}"""
UNITS_DOWNLOAD = DownloadEntry(
    namespace="https://units.example/",
    name="Units",
    location="https://units.example/units.ttl",
    format="turtle",
)


def context_client(auth, catalog_state, role="admin", answers=None):
    if answers is None:
        answers = {CONTEXT_URL: (CONTEXT_JSON, "application/ld+json")}
    return logged_in_client(auth, catalog_state, role, fetcher=FakeFetcher(answers))


def test_context_lists_namespaces_with_hits(auth, catalog_state):
    make_active(catalog_state.catalog)
    client = context_client(auth, catalog_state)
    client.app.state.downloads = [UNITS_DOWNLOAD]
    client.app.state.seeds = demo_seeds()

    response = client.post("/api/sources/context", json={"location": CONTEXT_URL})

    assert response.status_code == 200
    body = response.json()
    assert [
        (row["namespace"], row["prefix"], row["references"], row["try_preview"])
        for row in body["namespaces"]
    ] == [
        ("https://codes.example/", "codes", 1, True),
        ("https://data.example/demo#", "demo", 1, False),
        ("https://units.example/", "units", 1, False),
    ]
    codes, demo, units = body["namespaces"]
    assert codes["hits"] == []
    assert [(hit["origin"], hit["source_id"], hit["status"]) for hit in demo["hits"]] == [
        ("catalog", "demo", "active"),
        ("seed", "demo", None),
        ("seed", "other", None),
    ]
    assert units["hits"] == [
        {
            "origin": "table",
            "source_id": None,
            "status": None,
            "locations": ["https://units.example/units.ttl"],
            "format": "turtle",
            "license": None,
        }
    ]
    assert body["imports"] == []
    assert body["warnings"] == []


def test_context_shows_users_only_sources_they_may_see(auth, catalog_state):
    auth.settings.set(USER_PROPOSALS, True)
    add_proposals(catalog_state.catalog)
    client = context_client(auth, catalog_state, "user")
    client.app.state.seeds = demo_seeds()

    response = client.post("/api/sources/context", json={"location": CONTEXT_URL})

    assert response.status_code == 200
    demo = response.json()["namespaces"][1]
    assert demo["namespace"] == "https://data.example/demo#"
    assert sorted(hit["source_id"] for hit in demo["hits"]) == ["failed", "mine", "theirs"]


def test_context_by_user_needs_user_proposals(auth, catalog_state):
    client = context_client(auth, catalog_state, "user")

    response = client.post("/api/sources/context", json={"location": CONTEXT_URL})

    assert response.status_code == 403


def test_context_of_unparsable_data_is_422(auth, catalog_state):
    client = context_client(
        auth, catalog_state, answers={CONTEXT_URL: (b"not json", "application/json")}
    )

    response = client.post("/api/sources/context", json={"location": CONTEXT_URL})

    assert response.status_code == 422
    assert "Could not parse the data as JSON" in response.json()["detail"]


def test_context_of_blocked_location_does_not_reveal_the_address(auth, catalog_state):
    blocked = BlockedAddressError("Address not allowed for host intranet.example: 10.0.0.1")
    client = context_client(auth, catalog_state, answers={CONTEXT_URL: blocked})

    response = client.post("/api/sources/context", json={"location": CONTEXT_URL})

    assert response.status_code == 422
    assert response.json()["detail"] == source_routes.BLOCKED_LOCATION


def test_context_without_catalog_and_download_table_warns(auth):
    client = context_client(auth, CatalogState())

    response = client.post("/api/sources/context", json={"location": CONTEXT_URL})

    assert response.status_code == 200
    body = response.json()
    assert body["warnings"] == [
        source_routes.CATALOG_SOURCES_UNCHECKED,
        source_routes.DOWNLOADS_UNAVAILABLE,
    ]
    assert all(row["try_preview"] for row in body["namespaces"])


def test_admin_adds_and_approves_source_in_one_step(auth, catalog_state):
    worker = FakeWorker()
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.post(
        "/api/sources", json={**rdf_entry(), "license": "CC BY 4.0", "approve": True}
    )

    assert response.status_code == 201
    assert response.json()["status"] == "approved"
    assert response.json()["license"] == "CC BY 4.0"
    assert catalog_state.catalog.get("demo").proposed_by == "alice"
    assert worker.queued == [("demo", False)]


def test_approve_on_add_needs_license(auth, catalog_state):
    worker = FakeWorker()
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.post("/api/sources", json={**rdf_entry(), "approve": True})

    assert response.status_code == 422
    assert response.json()["detail"] == "An approved source needs a license"
    assert catalog_state.catalog.get("demo") is None
    assert worker.queued == []


def test_user_cannot_approve_on_add(auth, catalog_state):
    auth.settings.set(USER_PROPOSALS, True)
    worker = FakeWorker()
    client = logged_in_client(auth, catalog_state, "user", worker)

    response = client.post(
        "/api/sources", json={**rdf_entry(), "license": "MIT", "approve": True}
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Only admins can approve sources"
    assert catalog_state.catalog.get("demo") is None
    assert worker.queued == []


def test_approve_on_add_without_worker_is_503_and_stores_nothing(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "admin")

    response = client.post(
        "/api/sources", json={**rdf_entry(), "license": "MIT", "approve": True}
    )

    assert response.status_code == 503
    assert catalog_state.catalog.get("demo") is None


def test_approve_on_add_must_be_a_boolean(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "admin", FakeWorker())

    response = client.post(
        "/api/sources", json={**rdf_entry(), "license": "MIT", "approve": "yes"}
    )

    assert response.status_code == 422
    assert catalog_state.catalog.get("demo") is None


DUPLICATE_OF_FIRST = "Location 'https://data.example/demo.ttl' is already used by source 'first'"


def duplicate_detail():
    return {"message": source_routes.DUPLICATE_SOURCE, "duplicates": [DUPLICATE_OF_FIRST]}


def test_approve_of_source_with_used_location_is_409_with_duplicates(auth, catalog_state):
    worker = FakeWorker()
    catalog_state.catalog.add(rdf_entry("first", "first:"))
    catalog_state.catalog.add(rdf_entry())
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.post("/api/sources/demo/approve", json={"license": "MIT"})

    assert response.status_code == 409
    assert response.json()["detail"] == duplicate_detail()
    assert catalog_state.catalog.get("demo").status == "proposed"
    assert worker.queued == []


def test_approve_of_source_with_used_location_after_confirmation(auth, catalog_state):
    worker = FakeWorker()
    catalog_state.catalog.add(rdf_entry("first", "first:"))
    catalog_state.catalog.add(rdf_entry())
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.post(
        "/api/sources/demo/approve", json={"license": "MIT", "confirm_duplicate": True}
    )

    assert response.status_code == 202
    assert response.json()["status"] == "approved"
    assert worker.queued == [("demo", False)]


def test_add_and_approve_with_used_location_is_409_and_stores_nothing(auth, catalog_state):
    worker = FakeWorker()
    catalog_state.catalog.add(rdf_entry("first", "first:"))
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.post(
        "/api/sources", json={**rdf_entry(), "license": "MIT", "approve": True}
    )

    assert response.status_code == 409
    assert response.json()["detail"] == duplicate_detail()
    assert catalog_state.catalog.get("demo") is None
    assert worker.queued == []


def test_add_and_approve_with_used_location_after_confirmation(auth, catalog_state):
    worker = FakeWorker()
    catalog_state.catalog.add(rdf_entry("first", "first:"))
    client = logged_in_client(auth, catalog_state, "admin", worker)

    response = client.post(
        "/api/sources",
        json={**rdf_entry(), "license": "MIT", "approve": True, "confirm_duplicate": True},
    )

    assert response.status_code == 201
    assert response.json()["status"] == "approved"
    assert worker.queued == [("demo", False)]


def test_proposing_source_with_used_location_is_not_blocked(auth, catalog_state):
    catalog_state.catalog.add(rdf_entry("first", "first:"))
    client = logged_in_client(auth, catalog_state, "admin")

    response = client.post("/api/sources", json={**rdf_entry(), "license": "MIT"})

    assert response.status_code == 201
    assert response.json()["status"] == "proposed"


def test_activate_seed_with_used_location_needs_confirmation(auth, catalog_state):
    worker = FakeWorker()
    catalog_state.catalog.add(rdf_entry("first", "first:"))
    client = logged_in_client(auth, catalog_state, "admin", worker)
    client.app.state.seeds = demo_seeds()

    refused = client.post("/api/seed-sources/demo/activate", json={"license_confirmed": True})
    stored_after_refusal = catalog_state.catalog.get("demo")
    confirmed = client.post(
        "/api/seed-sources/demo/activate",
        json={"license_confirmed": True, "confirm_duplicate": True},
    )

    assert refused.status_code == 409
    assert refused.json()["detail"] == duplicate_detail()
    assert stored_after_refusal is None
    assert confirmed.status_code == 202
    assert worker.queued == [("demo", False)]


def test_confirm_duplicate_must_be_a_boolean(auth, catalog_state):
    catalog_state.catalog.add(rdf_entry())
    client = logged_in_client(auth, catalog_state, "admin", FakeWorker())

    response = client.post(
        "/api/sources/demo/approve", json={"license": "MIT", "confirm_duplicate": "yes"}
    )

    assert response.status_code == 422
    assert catalog_state.catalog.get("demo").status == "proposed"


def test_preview_warns_about_source_with_the_same_location(auth, catalog_state):
    catalog_state.catalog.add(rdf_entry("first", "first:"))
    client = preview_client(auth, catalog_state, {DEMO_URL: (DEMO_TTL, "text/turtle")})

    response = client.post("/api/sources/preview", json={"entry": demo_entry_with_labels()})

    assert response.status_code == 200
    assert response.json()["warnings"] == [DUPLICATE_OF_FIRST]
