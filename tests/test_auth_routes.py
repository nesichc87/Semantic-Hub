import pytest
from argon2 import PasswordHasher
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.api.routes import auth as auth_routes
from app.auth.accounts import AccountStore
from app.auth.dependencies import (
    CSRF_COOKIE,
    CSRF_HEADER,
    SESSION_COOKIE,
    AuthServices,
)
from app.auth.rate_limit import LoginRateLimiter
from app.auth.sessions import SessionStore
from app.auth.settings import SettingsStore
from app.catalog.db import upgrade_database


PASSWORD = "correct horse battery"
FAST_HASHER = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
GENERIC_401 = {"detail": "Invalid username or password"}


def make_app(auth):
    app = FastAPI()
    app.state.auth = auth
    app.include_router(auth_routes.router, prefix="/api")
    return app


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


def log_in(client, username="alice", password=PASSWORD):
    return client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )


def cookie_attributes(response, name):
    """Lower-case attributes of the Set-Cookie header for one cookie."""
    for header in response.headers.get_list("set-cookie"):
        first, *attributes = header.split("; ")
        if first.split("=", 1)[0] == name:
            return {attribute.lower() for attribute in attributes}
    raise AssertionError(f"no Set-Cookie header for {name}")


def test_login_sets_cookies_and_me_returns_user(auth):
    auth.accounts.create_user("alice", PASSWORD, "user")
    client = TestClient(make_app(auth))

    response = log_in(client)

    assert response.status_code == 200
    assert response.json() == {"username": "alice", "role": "user"}
    assert client.cookies.get(SESSION_COOKIE)
    assert client.cookies.get(CSRF_COOKIE)
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json() == {"username": "alice", "role": "user"}


@pytest.mark.parametrize("secure", [False, True])
def test_login_cookie_flags(auth, secure):
    auth.accounts.create_user("alice", PASSWORD, "user")
    auth.cookie_secure = secure
    client = TestClient(make_app(auth))

    response = log_in(client)

    session = cookie_attributes(response, SESSION_COOKIE)
    csrf = cookie_attributes(response, CSRF_COOKIE)
    assert "httponly" in session
    assert "httponly" not in csrf
    assert "samesite=strict" in session
    assert "samesite=strict" in csrf
    assert ("secure" in session) is secure
    assert ("secure" in csrf) is secure


def test_wrong_password_and_unknown_user_get_same_401(auth):
    auth.accounts.create_user("alice", PASSWORD, "user")
    client = TestClient(make_app(auth))

    wrong_password = log_in(client, password="wrong password!")
    unknown_user = log_in(client, username="nobody")

    assert wrong_password.status_code == 401
    assert unknown_user.status_code == 401
    assert wrong_password.json() == GENERIC_401
    assert unknown_user.json() == GENERIC_401
    assert SESSION_COOKIE not in client.cookies


def test_login_is_blocked_after_repeated_failures(auth):
    auth.accounts.create_user("alice", PASSWORD, "user")
    client = TestClient(make_app(auth))
    for _ in range(5):
        assert log_in(client, password="wrong password!").status_code == 401

    response = log_in(client)

    assert response.status_code == 429
    assert SESSION_COOKIE not in client.cookies


def test_me_without_session_is_unauthorized(auth):
    client = TestClient(make_app(auth))

    assert client.get("/api/auth/me").status_code == 401


def test_logout_needs_csrf_and_ends_session(auth):
    auth.accounts.create_user("alice", PASSWORD, "user")
    client = TestClient(make_app(auth))
    log_in(client)
    token = client.cookies.get(SESSION_COOKIE)
    csrf_token = client.cookies.get(CSRF_COOKIE)

    assert client.post("/api/auth/logout").status_code == 403
    response = client.post("/api/auth/logout", headers={CSRF_HEADER: csrf_token})

    assert response.status_code == 204
    assert "max-age=0" in cookie_attributes(response, SESSION_COOKIE)
    assert "max-age=0" in cookie_attributes(response, CSRF_COOKIE)
    assert auth.sessions.get(token) is None
    assert client.get("/api/auth/me").status_code == 401


def test_unavailable_accounts_answer_503():
    client = TestClient(make_app(None))

    assert log_in(client).status_code == 503