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
from app.auth.settings import SettingsStore
from app.catalog.db import upgrade_database
from app.catalog.repository import SourceCatalog
from app.catalog.runtime import BUILTIN_IDS, BUILTIN_PREFIXES, CatalogState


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


def make_app(auth, catalog_state):
    app = FastAPI()
    app.state.auth = auth
    app.state.catalog = catalog_state
    app.include_router(auth_routes.router, prefix="/api")
    app.include_router(source_routes.router, prefix="/api")
    return app


def logged_in_client(auth, catalog_state, role):
    """Client with a session of a new user and the CSRF header set."""
    auth.accounts.create_user("alice", PASSWORD, role)
    client = TestClient(make_app(auth, catalog_state))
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


def test_add_source_needs_admin_role(auth, catalog_state):
    client = logged_in_client(auth, catalog_state, "user")

    assert client.post("/api/sources", json=rdf_entry()).status_code == 403


def test_add_source_needs_login(auth, catalog_state):
    client = TestClient(make_app(auth, catalog_state))

    assert client.post("/api/sources", json=rdf_entry()).status_code == 401


def test_add_source_without_catalog_is_503(auth):
    client = logged_in_client(auth, CatalogState(), "admin")

    assert client.post("/api/sources", json=rdf_entry()).status_code == 503