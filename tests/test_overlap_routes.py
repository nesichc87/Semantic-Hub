from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import auth as auth_routes
from app.api.routes import overlaps as overlap_routes
from app.auth.dependencies import CSRF_COOKIE, CSRF_HEADER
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