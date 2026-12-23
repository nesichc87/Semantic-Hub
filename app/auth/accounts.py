"""Accounts with Argon2 password hashes (ADR-006).

Accounts are created by the admin only; there is no self-registration.
Returned records never contain the password hash.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.auth.models import ROLES, User


USERNAME_PATTERN = re.compile(r"[a-z0-9._-]{3,50}")
MIN_PASSWORD_LENGTH = 12


@dataclass(frozen=True)
class UserRecord:
    id: int
    username: str
    role: str
    disabled: bool
    created_at: datetime


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AccountStore:

    def __init__(
        self,
        engine: Engine,
        hasher: PasswordHasher | None = None,
        clock: Callable[[], datetime] = _utc_now,
    ):
        self._sessions = sessionmaker(engine, expire_on_commit=False)
        self._hasher = hasher if hasher is not None else PasswordHasher()
        self._clock = clock
        # Verified against for unknown users, so they take as long as known ones.
        self._dummy_hash = self._hasher.hash("placeholder for unknown users")

    def create_user(self, username: str, password: str, role: str) -> UserRecord:
        if not USERNAME_PATTERN.fullmatch(username):
            raise ValueError(
                "Username must have 3 to 50 characters: lowercase letters, digits, '.', '_', '-'"
            )
        _check_password(password)
        if role not in ROLES:
            raise ValueError(f"Unknown role: {role}")
        try:
            with self._sessions.begin() as session:
                if session.scalar(select(User).where(User.username == username)) is not None:
                    raise ValueError(f"Username already exists: {username}")
                row = User(
                    username=username,
                    password_hash=self._hasher.hash(password),
                    role=role,
                    disabled=False,
                    created_at=self._clock(),
                )
                session.add(row)
                session.flush()  # assigns the ID
                record = _to_record(row)
        except IntegrityError as exc:
            raise ValueError(f"Username already exists: {username}") from exc
        return record

    def authenticate(self, username: str, password: str) -> UserRecord | None:
        """The user for a correct password of an enabled account, else None."""
        with self._sessions.begin() as session:
            row = session.scalar(select(User).where(User.username == username))
            if row is None:
                self._verify(self._dummy_hash, password)
                return None
            if not self._verify(row.password_hash, password) or row.disabled:
                return None
            if self._hasher.check_needs_rehash(row.password_hash):
                row.password_hash = self._hasher.hash(password)
            return _to_record(row)

    def set_password(self, username: str, password: str) -> None:
        _check_password(password)
        with self._sessions.begin() as session:
            row = self._get(session, username)
            row.password_hash = self._hasher.hash(password)

    def disable_user(self, username: str) -> None:
        with self._sessions.begin() as session:
            self._get(session, username).disabled = True

    def list_users(self) -> list[UserRecord]:
        with self._sessions() as session:
            rows = session.scalars(select(User).order_by(User.username))
            return [_to_record(row) for row in rows]

    def _verify(self, password_hash: str, password: str) -> bool:
        try:
            return self._hasher.verify(password_hash, password)
        except (VerificationError, InvalidHashError):
            return False

    @staticmethod
    def _get(session, username: str) -> User:
        row = session.scalar(select(User).where(User.username == username))
        if row is None:
            raise ValueError(f"Unknown user: {username}")
        return row


def _check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must have at least {MIN_PASSWORD_LENGTH} characters")


def _aware(value: datetime) -> datetime:
    # SQLite stores no time zone; all times are UTC.
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def _to_record(row: User) -> UserRecord:
    return UserRecord(
        id=row.id,
        username=row.username,
        role=row.role,
        disabled=row.disabled,
        created_at=_aware(row.created_at),
    )