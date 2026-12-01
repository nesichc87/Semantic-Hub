"""Login, logout and current-user endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from app.auth.dependencies import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    AuthServices,
    get_auth,
    require_user,
)
from app.auth.sessions import ActiveSession


router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


class CurrentUser(BaseModel):
    username: str
    role: str


def _set_cookie(
    response: Response, name: str, value: str, http_only: bool, secure: bool
) -> None:
    # No max_age: the cookie ends with the browser session; the server
    # enforces the session lifetime on its own.
    response.set_cookie(
        name, value, path="/", secure=secure, httponly=http_only, samesite="strict"
    )


@router.post("/login", response_model=CurrentUser)
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    auth: AuthServices = Depends(get_auth),
) -> CurrentUser:
    """Log in; sets an HttpOnly session cookie and a readable CSRF cookie."""
    address = request.client.host if request.client else "unknown"
    if auth.limiter.is_blocked(body.username, address):
        raise HTTPException(status_code=429, detail="Too many failed login attempts")
    user = auth.accounts.authenticate(body.username, body.password)
    if user is None:
        auth.limiter.record_failure(body.username, address)
        raise HTTPException(status_code=401, detail="Invalid username or password")
    auth.limiter.record_success(body.username)
    new = auth.sessions.create(user.id)
    _set_cookie(response, SESSION_COOKIE, new.token, True, auth.cookie_secure)
    _set_cookie(response, CSRF_COOKIE, new.csrf_token, False, auth.cookie_secure)
    return CurrentUser(username=user.username, role=user.role)


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    active: ActiveSession = Depends(require_user),
    auth: AuthServices = Depends(get_auth),
) -> Response:
    """End the current session and remove both cookies."""
    auth.sessions.delete(request.cookies.get(SESSION_COOKIE))
    response = Response(status_code=204)
    for name, http_only in ((SESSION_COOKIE, True), (CSRF_COOKIE, False)):
        response.delete_cookie(
            name,
            path="/",
            secure=auth.cookie_secure,
            httponly=http_only,
            samesite="strict",
        )
    return response


@router.get("/me", response_model=CurrentUser)
def me(active: ActiveSession = Depends(require_user)) -> CurrentUser:
    """Name and role of the logged-in user."""
    return CurrentUser(username=active.user.username, role=active.user.role)