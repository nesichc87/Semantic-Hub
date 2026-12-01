from datetime import datetime, timedelta, timezone

import pytest
from argon2 import PasswordHasher
from sqlalchemy import create_engine, text

from app.auth.accounts import AccountStore
from app.auth.sessions import SessionStore
from app.catalog.db import upgrade_database


START = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
FAST_HASHER = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)


class Clock:
    def __init__(self):
        self.now = START

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def engine(catalog_url):
    upgrade_database(catalog_url)
    engine = create_engine(catalog_url)
    yield engine
    engine.dispose()


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def accounts(engine):
    return AccountStore(engine, hasher=FAST_HASHER)


@pytest.fixture
def sessions(engine, clock):
    return SessionStore(engine, clock=clock)


@pytest.fixture
def alice(accounts):
    return accounts.create_user("alice", "correct horse battery", "user")


def test_create_and_get_session(sessions, alice, engine):
    new = sessions.create(alice.id)

    active = sessions.get(new.token)
    assert active.user.username == "alice"
    assert active.expires_at == START + timedelta(hours=12)
    assert new.expires_at == active.expires_at
    with engine.connect() as connection:
        stored = connection.execute(text("SELECT token_hash, csrf_hash FROM sessions")).one()
    assert new.token not in stored
    assert new.csrf_token not in stored


def test_tokens_are_long_and_unique(sessions, alice):
    first = sessions.create(alice.id)
    second = sessions.create(alice.id)

    assert len(first.token) >= 43
    assert len(first.csrf_token) >= 43
    assert len({first.token, second.token, first.csrf_token, second.csrf_token}) == 4


def test_csrf_token_must_match(sessions, alice):
    new = sessions.create(alice.id)
    active = sessions.get(new.token)

    assert sessions.csrf_matches(active, new.csrf_token)
    assert not sessions.csrf_matches(active, "wrong")
    assert not sessions.csrf_matches(active, None)


def test_expired_session_is_gone(sessions, alice, clock):
    new = sessions.create(alice.id)

    clock.now = START + timedelta(hours=12, seconds=1)

    assert sessions.get(new.token) is None
    clock.now = START
    assert sessions.get(new.token) is None  # deleted when found expired


@pytest.mark.parametrize("token", ["", "unknown-token"])
def test_unknown_token_has_no_session(sessions, token):
    assert sessions.get(token) is None


def test_deleted_session_is_gone(sessions, alice):
    new = sessions.create(alice.id)

    sessions.delete(new.token)

    assert sessions.get(new.token) is None


def test_session_of_disabled_user_is_not_valid(sessions, accounts, alice):
    new = sessions.create(alice.id)

    accounts.disable_user("alice")

    assert sessions.get(new.token) is None