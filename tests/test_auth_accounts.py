from datetime import datetime, timezone

import pytest
from argon2 import PasswordHasher
from sqlalchemy import create_engine, text

from app.auth.accounts import AccountStore
from app.catalog.db import upgrade_database


START = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
PASSWORD = "correct horse battery"
# Weak parameters keep the tests fast; production uses the library defaults.
FAST_HASHER = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)


@pytest.fixture
def engine(catalog_url):
    upgrade_database(catalog_url)
    engine = create_engine(catalog_url)
    yield engine
    engine.dispose()


@pytest.fixture
def accounts(engine):
    return AccountStore(engine, hasher=FAST_HASHER, clock=lambda: START)


def test_create_user_stores_only_a_hash(accounts, engine):
    user = accounts.create_user("alice", PASSWORD, "admin")

    assert (user.username, user.role, user.disabled, user.created_at) == (
        "alice",
        "admin",
        False,
        START,
    )
    with engine.connect() as connection:
        stored = connection.execute(
            text("SELECT password_hash FROM users WHERE username = 'alice'")
        ).scalar_one()
    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored


def test_authenticate_accepts_only_the_right_password(accounts):
    accounts.create_user("alice", PASSWORD, "user")

    assert accounts.authenticate("alice", PASSWORD).username == "alice"
    assert accounts.authenticate("alice", "wrong password 123") is None
    assert accounts.authenticate("bob", PASSWORD) is None


def test_disabled_user_cannot_authenticate(accounts):
    accounts.create_user("alice", PASSWORD, "user")

    accounts.disable_user("alice")

    assert accounts.authenticate("alice", PASSWORD) is None
    assert accounts.list_users()[0].disabled is True


def test_set_password_replaces_the_old_one(accounts):
    accounts.create_user("alice", PASSWORD, "user")

    accounts.set_password("alice", "another long password")

    assert accounts.authenticate("alice", PASSWORD) is None
    assert accounts.authenticate("alice", "another long password").username == "alice"


@pytest.mark.parametrize(
    "username, password, role",
    [
        ("al", PASSWORD, "user"),
        ("Alice", PASSWORD, "user"),
        ("al ice", PASSWORD, "user"),
        ("alice", "too short", "user"),
        ("alice", PASSWORD, "root"),
    ],
)
def test_create_user_rejects_invalid_input(accounts, username, password, role):
    with pytest.raises(ValueError):
        accounts.create_user(username, password, role)
    assert accounts.list_users() == []


def test_duplicate_username_is_rejected(accounts):
    accounts.create_user("alice", PASSWORD, "user")

    with pytest.raises(ValueError):
        accounts.create_user("alice", PASSWORD, "admin")


def test_list_users_sorted_by_name(accounts):
    accounts.create_user("carol", PASSWORD, "user")
    accounts.create_user("alice", PASSWORD, "admin")

    assert [(user.username, user.role) for user in accounts.list_users()] == [
        ("alice", "admin"),
        ("carol", "user"),
    ]


@pytest.mark.parametrize("action", ["set_password", "disable_user"])
def test_unknown_user_is_rejected(accounts, action):
    arguments = ("bob", PASSWORD) if action == "set_password" else ("bob",)

    with pytest.raises(ValueError):
        getattr(accounts, action)(*arguments)