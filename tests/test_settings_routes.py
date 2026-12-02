import pytest
from argon2 import PasswordHasher
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.api.routes import settings as settings_routes
from app.auth.accounts import AccountStore
from app.auth.dependencies import CSRF_HEADER, SESSION_COOKIE, AuthServices
from app.auth.rate_limit import LoginRateLimiter
from app.auth.sessions import SessionStore
from app.auth.settings import SettingsStore
from app.catalog.db import upgrade_database


PASSWORD = "correct horse battery"
FAST_HASHER = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)


@pytest.fixture
def auth(catalog_url):
    upgrade_database(catalog_url)
    engine = create_engine(catalog_url)
    yield AuthServices(
        accounts=AccountStore(engine, hasher=FAST_HASHER),
        sessions=SessionStore(engine),
        limiter=LoginRateLimiter(),
        settings=SettingsStore(engine),
        cookie_secure=False,
    )
    engine.dispose()


def client_for(auth, role=None):
    """Test client, anonymous or logged in with the given role and CSRF header set."""
    app = FastAPI()
    app.state.auth = auth
    app.include_router(settings_routes.router, prefix="/api")
    client = TestClient(app)
    if role is not None:
        user = auth.accounts.create_user("alice", PASSWORD, role)
        new = auth.sessions.create(user.id)
        client.cookies.set(SESSION_COOKIE, new.token)
        client.headers[CSRF_HEADER] = new.csrf_token
    return client


def test_user_reads_default_settings(auth):
    client = client_for(auth, "user")

    response = client.get("/api/settings")

    assert response.status_code == 200
    assert response.json() == {"user_proposals_enabled": False}


def test_settings_need_login(auth):
    assert client_for(auth).get("/api/settings").status_code == 401


def test_admin_enables_user_proposals(auth):
    client = client_for(auth, "admin")

    response = client.patch("/api/settings", json={"user_proposals_enabled": True})

    assert response.status_code == 200
    assert response.json() == {"user_proposals_enabled": True}
    assert auth.settings.user_proposals_enabled() is True
    assert client.get("/api/settings").json() == {"user_proposals_enabled": True}


def test_user_cannot_change_settings(auth):
    client = client_for(auth, "user")

    response = client.patch("/api/settings", json={"user_proposals_enabled": True})

    assert response.status_code == 403
    assert auth.settings.user_proposals_enabled() is False


@pytest.mark.parametrize(
    "body",
    [{"user_proposals_enabled": "yes"}, {"user_proposals_enabled": 1}, {"unknown": True}],
)
def test_invalid_settings_are_rejected(auth, body):
    client = client_for(auth, "admin")

    response = client.patch("/api/settings", json=body)

    assert response.status_code == 422
    assert auth.settings.user_proposals_enabled() is False