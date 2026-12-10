import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import auth as auth_routes
from app.api.routes import overlaps as overlap_routes
from app.api.routes.sources import BLOCKED_LOCATION
from app.auth.dependencies import CSRF_COOKIE, CSRF_HEADER
from app.auth.settings import USER_PROPOSALS
from app.catalog.repository import SourceCatalog
from app.catalog.runtime import BUILTIN_IDS, BUILTIN_PREFIXES, CatalogState
from app.fetch.safe_fetcher import BlockedAddressError, FetchError, FetchResult
from app.registry.registry import SemanticRegistry
from app.sources.base import SemanticSource


PASSWORD = "correct horse battery"


class FakeSource(SemanticSource):
    """Source with names and equivalences that finds its own semantic IDs."""

    def __init__(self, names, equivalents=None):
        self._names = names
        self._equivalents = equivalents or {}

    def can_resolve(self, semantic_id: str) -> bool:
        return semantic_id in self._names

    def resolve(self, semantic_id: str):
        raise NotImplementedError

    def suggest(self, query: str) -> list[str]:
        return []

    def names(self) -> dict[str, list[str]]:
        return self._names

    def equivalents(self) -> dict[str, set[str]]:
        return self._equivalents

    def find(self, reference: str) -> str | None:
        return reference if reference in self._names else None


class BuiltinLikeSource(SemanticSource):
    """Source without names and find, like the built-in sources."""

    def can_resolve(self, semantic_id: str) -> bool:
        return False

    def resolve(self, semantic_id: str):
        raise NotImplementedError

    def suggest(self, query: str) -> list[str]:
        return []


def make_registry():
    registry = SemanticRegistry()
    registry.register("kbl", BuiltinLikeSource())
    registry.register(
        "qudt",
        FakeSource({"qudt:M": ["Metre"], "qudt:SEC": ["Second"]}, {"qudt:M": {"si:metre", "ucum:m"}}),
    )
    registry.register("si", FakeSource({"si:metre": ["metre"], "si:second": ["second"]}))
    return registry


def make_app(auth, registry, fetcher=None, catalog_state=None):
    app = FastAPI()
    app.state.auth = auth
    app.state.registry = registry
    app.state.fetcher = fetcher
    app.state.catalog = catalog_state
    app.include_router(auth_routes.router, prefix="/api")
    app.include_router(overlap_routes.router, prefix="/api")
    return app


def logged_in_client(auth, role, registry, fetcher=None, catalog_state=None):
    """Client with a session of a new user and the CSRF header set."""
    auth.accounts.create_user("alice", PASSWORD, role)
    client = TestClient(make_app(auth, registry, fetcher, catalog_state))
    response = client.post(
        "/api/auth/login", json={"username": "alice", "password": PASSWORD}
    )
    assert response.status_code == 200
    client.headers[CSRF_HEADER] = client.cookies.get(CSRF_COOKIE)
    return client


def test_admin_gets_report_over_registered_sources(auth):
    client = logged_in_client(auth, "admin", make_registry())

    response = client.get("/api/overlaps")

    assert response.status_code == 200
    assert response.json() == {
        "confirmed": [{"source_a": "qudt", "a": "qudt:M", "source_b": "si", "b": "si:metre"}],
        "external": [{"namespace": "ucum:", "references": 1}],
        "candidates": [
            {"name": "second", "source_a": "qudt", "a": "qudt:SEC", "source_b": "si", "b": "si:second"}
        ],
        "skipped": [{"source": "kbl", "reason": "unsupported"}],
    }


def test_user_may_not_get_report(auth):
    client = logged_in_client(auth, "user", make_registry())

    assert client.get("/api/overlaps").status_code == 403


class FakeFetcher:
    """Answers with prepared bodies, or raises a prepared error."""

    def __init__(self, answers):
        self.answers = answers

    def fetch(self, location, fmt=None):
        answer = self.answers.get(location)
        if answer is None:
            raise FetchError(f"Fetching failed: {location}")
        if isinstance(answer, Exception):
            raise answer
        return FetchResult(answer, "text/csv")

    def __call__(self, location, fmt):
        return self.fetch(location, fmt).body


UNITS_URL = "https://data.example/units.csv"
UNITS_CSV = b"""Code;Name;Definition;Same as
m;metre;;
kg;kilogram;;http://other.example/units/kg
"""


def units_entry():
    return {
        "type": "table",
        "config": {
            "id": "ucum",
            "prefix": "ucum:",
            "location": UNITS_URL,
            "format": "csv",
            "header_row": 1,
            "columns": {"id": "Code", "name": "Name", "description": "Definition", "equivalence": "Same as"},
        },
    }


UNITS_REPORT = {
    "confirmed": [{"source_a": "qudt", "a": "qudt:M", "source_b": "ucum", "b": "ucum:m"}],
    "external": [{"namespace": "http://other.example/units/", "references": 1}],
    "candidates": [{"name": "metre", "source_a": "si", "a": "si:metre", "source_b": "ucum", "b": "ucum:m"}],
    "skipped": [{"source": "kbl", "reason": "unsupported"}],
}


def entry_client(auth, role="admin", registry=None, answers=None):
    fetcher = FakeFetcher({UNITS_URL: UNITS_CSV} if answers is None else answers)
    return logged_in_client(auth, role, registry or make_registry(), fetcher)


def test_admin_checks_entry_against_registered_sources(auth):
    client = entry_client(auth)

    response = client.post("/api/overlaps", json={"entry": units_entry()})

    assert response.status_code == 200
    assert response.json() == UNITS_REPORT


def test_registered_source_with_the_same_id_is_not_compared(auth):
    registry = make_registry()
    registry.register(
        "ucum", FakeSource({"ucum:m": ["metre"]}, {"ucum:m": {"http://other.example/units/m"}})
    )
    client = entry_client(auth, registry=registry)

    response = client.post("/api/overlaps", json={"entry": units_entry()})

    assert response.json() == UNITS_REPORT


def test_user_checks_entry_only_with_user_proposals(auth):
    client = entry_client(auth, role="user")

    assert client.post("/api/overlaps", json={"entry": units_entry()}).status_code == 403
    auth.settings.set(USER_PROPOSALS, True)
    assert client.post("/api/overlaps", json={"entry": units_entry()}).status_code == 200


def test_unusable_entry_is_rejected_with_422(auth):
    client = entry_client(auth, answers={})

    unreachable = client.post("/api/overlaps", json={"entry": units_entry()})
    unknown_type = client.post("/api/overlaps", json={"entry": {"type": "pdf", "config": {}}})

    assert unreachable.status_code == 422
    assert "Fetching failed" in unreachable.json()["detail"]
    assert unknown_type.status_code == 422


def test_blocked_location_is_rejected_with_422(auth):
    client = entry_client(auth, answers={UNITS_URL: BlockedAddressError("private address")})

    response = client.post("/api/overlaps", json={"entry": units_entry()})

    assert response.status_code == 422
    assert response.json()["detail"] == BLOCKED_LOCATION


@pytest.fixture
def catalog_state(engine):
    catalog = SourceCatalog(
        engine, reserved_prefixes=BUILTIN_PREFIXES, reserved_ids=BUILTIN_IDS
    )
    return CatalogState(engine=engine, catalog=catalog)


def test_admin_checks_catalog_source_by_id(auth, catalog_state):
    catalog_state.catalog.add(units_entry())
    fetcher = FakeFetcher({UNITS_URL: UNITS_CSV})
    client = logged_in_client(auth, "admin", make_registry(), fetcher, catalog_state)

    response = client.post("/api/overlaps", json={"source_id": "ucum"})

    assert response.status_code == 200
    assert response.json() == UNITS_REPORT


def test_registered_source_is_compared_without_catalog_and_loading(auth):
    client = logged_in_client(auth, "admin", make_registry(), FakeFetcher({}))

    response = client.post("/api/overlaps", json={"source_id": "si"})

    assert response.status_code == 200
    assert response.json() == {
        "confirmed": [{"source_a": "qudt", "a": "qudt:M", "source_b": "si", "b": "si:metre"}],
        "external": [],
        "candidates": [
            {"name": "second", "source_a": "qudt", "a": "qudt:SEC", "source_b": "si", "b": "si:second"}
        ],
        "skipped": [{"source": "kbl", "reason": "unsupported"}],
    }


def test_unknown_source_id_is_answered_with_404(auth, catalog_state):
    client = logged_in_client(auth, "admin", make_registry(), FakeFetcher({}), catalog_state)

    assert client.post("/api/overlaps", json={"source_id": "nope"}).status_code == 404


def test_user_may_not_check_by_source_id_even_with_user_proposals(auth, catalog_state):
    auth.settings.set(USER_PROPOSALS, True)
    client = logged_in_client(auth, "user", make_registry(), FakeFetcher({}), catalog_state)

    assert client.post("/api/overlaps", json={"source_id": "si"}).status_code == 403


def test_request_needs_exactly_one_of_source_id_and_entry(auth):
    client = entry_client(auth)

    both = client.post("/api/overlaps", json={"source_id": "si", "entry": units_entry()})
    neither = client.post("/api/overlaps", json={})

    assert both.status_code == 422
    assert neither.status_code == 422
