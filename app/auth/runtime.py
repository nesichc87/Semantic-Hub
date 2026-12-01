"""Build the auth services at application start."""

from collections.abc import Mapping

from app.auth.accounts import AccountStore
from app.auth.dependencies import AuthServices
from app.auth.rate_limit import LoginRateLimiter
from app.auth.sessions import SessionStore
from app.auth.settings import SettingsStore
from app.catalog.runtime import CatalogState
from app.config import cookie_secure


def init_auth(
    state: CatalogState, environ: Mapping[str, str]
) -> AuthServices | None:
    """
    Return the auth services on the catalog database, or None without it.

    The cookie setting is read first, so that an invalid value stops the
    start even while the database is unavailable.
    """

    secure = cookie_secure(environ)
    if state.engine is None:
        return None
    engine = state.engine
    return AuthServices(
        accounts=AccountStore(engine),
        sessions=SessionStore(engine),
        limiter=LoginRateLimiter(),
        settings=SettingsStore(engine),
        cookie_secure=secure,
    )