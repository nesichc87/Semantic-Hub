import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient


from app.api.routes import settings as settings_routes

from app.auth.dependencies import CSRF_HEADER, SESSION_COOKIE



PASSWORD = "correct horse battery"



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