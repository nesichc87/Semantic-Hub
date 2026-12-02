"""FastAPI dependencies for session authentication and CSRF protection."""

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request

from app.auth.accounts import AccountStore
from app.auth.rate_limit import LoginRateLimiter
from app.auth.sessions import ActiveSession, SessionStore
from app.auth.settings import SettingsStore


SESSION_COOKIE = "semantic_hub_session"
CSRF_COOKIE = "semantic_hub_csrf"
CSRF_HEADER = "X-CSRF-Token"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


@dataclass
class AuthServices:
    """Bundle of the stores the auth endpoints and dependencies need."""

    accounts: AccountStore
    sessions: SessionStore
    limiter: LoginRateLimiter
    settings: SettingsStore
    cookie_secure: bool


def get_auth(request: Request) -> AuthServices:
    """Return the auth services, or answer 503 if they are unavailable."""
    auth = getattr(request.app.state, "auth", None)
    if auth is None:
        raise HTTPException(status_code=503, detail="Accounts are unavailable")
    return auth


def require_user(
    request: Request, auth: AuthServices = Depends(get_auth)
) -> ActiveSession:
    """Require a valid session; changing requests also need the CSRF token."""
    token = request.cookies.get(SESSION_COOKIE)
    active = auth.sessions.get(token) if token else None
    if active is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if request.method not in SAFE_METHODS:
        csrf_token = request.headers.get(CSRF_HEADER)
        if not csrf_token or not SessionStore.csrf_matches(active, csrf_token):
            raise HTTPException(status_code=403, detail="Invalid CSRF token")
    return active


def require_admin(active: ActiveSession = Depends(require_user)) -> ActiveSession:
    """Require a valid session of a user with the admin role."""
    if active.user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    return active


def optional_session(request: Request) -> ActiveSession | None:
    """Return the session if a valid one is present, otherwise None.

    Meant for reading endpoints whose answer depends on the role: a missing,
    invalid or expired session and unavailable accounts all count as
    anonymous. There is no CSRF check, so do not use it for changing requests.
    """
    auth = getattr(request.app.state, "auth", None)
    token = request.cookies.get(SESSION_COOKIE)
    if auth is None or not token:
        return None
    return auth.sessions.get(token)
