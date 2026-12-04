import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.auth.dependencies import (
    CSRF_HEADER,
    SESSION_COOKIE,
    optional_session,
    require_admin,
    require_user,
)



PASSWORD = "correct horse battery"


def make_app(auth):
    app = FastAPI()
    app.state.auth = auth

    @app.get("/user-only")
    def user_only(active=Depends(require_user)):
        return {"username": active.user.username}

    @app.post("/user-action")
    def user_action(active=Depends(require_user)):
        return {"ok": True}

    @app.post("/admin-action")
    def admin_action(active=Depends(require_admin)):
        return {"ok": True}

    @app.get("/maybe-user")
    def maybe_user(active=Depends(optional_session)):
        return {"username": active.user.username if active else None}

    return app



def log_in(auth, client, username, role):
    user = auth.accounts.create_user(username, PASSWORD, role)
    new = auth.sessions.create(user.id)
    client.cookies.set(SESSION_COOKIE, new.token)
    return new


def test_without_session_is_unauthorized(auth):
    client = TestClient(make_app(auth))

    assert client.get("/user-only").status_code == 401


def test_valid_session_reads_without_csrf_token(auth):
    client = TestClient(make_app(auth))
    log_in(auth, client, "alice", "user")

    response = client.get("/user-only")

    assert response.status_code == 200
    assert response.json() == {"username": "alice"}


def test_changing_request_needs_matching_csrf_token(auth):
    client = TestClient(make_app(auth))
    new = log_in(auth, client, "alice", "user")

    assert client.post("/user-action").status_code == 403
    assert client.post("/user-action", headers={CSRF_HEADER: "wrong"}).status_code == 403
    assert client.post("/user-action", headers={CSRF_HEADER: new.csrf_token}).status_code == 200


def test_admin_action_needs_admin_role(auth):
    user_client = TestClient(make_app(auth))
    user_session = log_in(auth, user_client, "alice", "user")
    admin_client = TestClient(make_app(auth))
    admin_session = log_in(auth, admin_client, "root-admin", "admin")

    user_response = user_client.post(
        "/admin-action", headers={CSRF_HEADER: user_session.csrf_token}
    )
    admin_response = admin_client.post(
        "/admin-action", headers={CSRF_HEADER: admin_session.csrf_token}
    )

    assert user_response.status_code == 403
    assert admin_response.status_code == 200


def test_unavailable_accounts_answer_503():
    client = TestClient(make_app(None))

    assert client.get("/user-only").status_code == 503


def test_optional_session_without_cookie_is_none(auth):
    client = TestClient(make_app(auth))

    response = client.get("/maybe-user")

    assert response.status_code == 200
    assert response.json() == {"username": None}


def test_optional_session_with_invalid_cookie_is_none(auth):
    client = TestClient(make_app(auth))
    client.cookies.set(SESSION_COOKIE, "not-a-valid-token")

    response = client.get("/maybe-user")

    assert response.status_code == 200
    assert response.json() == {"username": None}


def test_optional_session_with_valid_session(auth):
    client = TestClient(make_app(auth))
    log_in(auth, client, "alice", "user")

    assert client.get("/maybe-user").json() == {"username": "alice"}


def test_optional_session_without_accounts_is_none():
    client = TestClient(make_app(None))

    response = client.get("/maybe-user")

    assert response.status_code == 200
    assert response.json() == {"username": None}
