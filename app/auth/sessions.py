"""Login sessions with random tokens (ADR-006).

Only SHA-256 hashes of the session token and the CSRF token are stored;
the plain tokens are returned once, when the session is created. Sessions
expire 12 hours after login and are not extended.
"""

import hashlib
import hmac
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import sessionmaker

from app.auth.accounts import UserRecord
from app.auth.models import User, UserSession


SESSION_LIFETIME = timedelta(hours=12)


@dataclass(frozen=True)
class NewSession:
    token: str
    csrf_token: str
    expires_at: datetime


@dataclass(frozen=True)
class ActiveSession:
    user: UserRecord
    expires_at: datetime
    csrf_hash: str


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(value: str) -> str:
    # Tokens are long random values, so a plain SHA-256 hash is enough.
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class SessionStore:

    def __init__(
        self,
        engine: Engine,
        clock: Callable[[], datetime] = _utc_now,
        lifetime: timedelta = SESSION_LIFETIME,
    ):
        self._sessions = sessionmaker(engine, expire_on_commit=False)
        self._clock = clock
        self._lifetime = lifetime

    def create(self, user_id: int) -> NewSession:
        token = secrets.token_urlsafe(32)
        csrf_token = secrets.token_urlsafe(32)
        now = self._clock()
        expires_at = now + self._lifetime
        with self._sessions.begin() as session:
            session.add(
                UserSession(
                    token_hash=_hash(token),
                    csrf_hash=_hash(csrf_token),
                    user_id=user_id,
                    created_at=now,
                    expires_at=expires_at,
                )
            )
        return NewSession(token=token, csrf_token=csrf_token, expires_at=expires_at)

    def get(self, token: str | None) -> ActiveSession | None:
        """The active session for a token, or None (unknown, expired, user disabled)."""
        if not token:
            return None
        with self._sessions.begin() as session:
            row = session.scalar(select(UserSession).where(UserSession.token_hash == _hash(token)))
            if row is None:
                return None
            expires_at = _aware(row.expires_at)
            if expires_at <= self._clock():
                session.delete(row)
                return None
            user = session.get(User, row.user_id)
            if user is None or user.disabled:
                return None
            return ActiveSession(
                user=UserRecord(
                    id=user.id,
                    username=user.username,
                    role=user.role,
                    disabled=user.disabled,
                    created_at=_aware(user.created_at),
                ),
                expires_at=expires_at,
                csrf_hash=row.csrf_hash,
            )

    def delete(self, token: str | None) -> None:
        if not token:
            return
        with self._sessions.begin() as session:
            session.execute(delete(UserSession).where(UserSession.token_hash == _hash(token)))

    @staticmethod
    def csrf_matches(active: ActiveSession, csrf_token: str | None) -> bool:
        if not csrf_token:
            return False
        return hmac.compare_digest(active.csrf_hash, _hash(csrf_token))


def _aware(value: datetime) -> datetime:
    # SQLite stores no time zone; all times are UTC.
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)