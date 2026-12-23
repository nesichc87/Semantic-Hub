import pytest
from sqlalchemy import create_engine

from app.auth.accounts import AccountStore
from app.catalog.db import upgrade_database
from app.cli import main


PASSWORD = "correct horse battery"
NEW_PASSWORD = "another long password"


@pytest.fixture
def environ(catalog_url):
    return {"SEMANTIC_HUB_DATABASE_URL": catalog_url}


@pytest.fixture
def store(catalog_url):
    upgrade_database(catalog_url)
    engine = create_engine(catalog_url)
    yield AccountStore(engine)
    engine.dispose()


def answers(*values):
    """Password prompt that returns the given values in order."""
    iterator = iter(values)
    return lambda prompt: next(iterator)


def run(environ, *argv, passwords=()):
    return main(list(argv), environ=environ, ask_password=answers(*passwords))


def test_create_user_has_role_user_by_default(environ, store, capsys):
    code = run(environ, "create-user", "alice", passwords=(PASSWORD, PASSWORD))

    assert code == 0
    assert [(u.username, u.role) for u in store.list_users()] == [("alice", "user")]
    assert "alice" in capsys.readouterr().out


def test_create_user_with_admin_role(environ, store):
    code = run(
        environ, "create-user", "root-admin", "--role", "admin",
        passwords=(PASSWORD, PASSWORD),
    )

    assert code == 0
    assert [(u.username, u.role) for u in store.list_users()] == [
        ("root-admin", "admin")
    ]


def test_create_user_rejects_mismatched_passwords(environ, store, capsys):
    code = run(environ, "create-user", "alice", passwords=(PASSWORD, NEW_PASSWORD))

    assert code == 1
    assert "do not match" in capsys.readouterr().err
    assert store.list_users() == []


def test_create_user_reports_invalid_input(environ, capsys):
    run(environ, "create-user", "alice", passwords=(PASSWORD, PASSWORD))
    capsys.readouterr()

    duplicate = run(environ, "create-user", "alice", passwords=(PASSWORD, PASSWORD))
    too_short = run(environ, "create-user", "bob", passwords=("short", "short"))

    assert duplicate == 1
    assert too_short == 1
    assert capsys.readouterr().err.count("Error:") == 2


def test_set_password_replaces_password(environ, store):
    run(environ, "create-user", "alice", passwords=(PASSWORD, PASSWORD))

    code = run(environ, "set-password", "alice", passwords=(NEW_PASSWORD, NEW_PASSWORD))

    assert code == 0
    assert store.authenticate("alice", NEW_PASSWORD) is not None
    assert store.authenticate("alice", PASSWORD) is None


def test_disable_user_blocks_login_and_unknown_user_fails(environ, store, capsys):
    run(environ, "create-user", "alice", passwords=(PASSWORD, PASSWORD))

    assert run(environ, "disable-user", "alice") == 0
    assert store.authenticate("alice", PASSWORD) is None
    assert run(environ, "disable-user", "nobody") == 1
    assert "Error:" in capsys.readouterr().err


def test_list_users_shows_role_and_state(environ, capsys):
    run(environ, "create-user", "bob", passwords=(PASSWORD, PASSWORD))
    run(
        environ, "create-user", "alice", "--role", "admin",
        passwords=(PASSWORD, PASSWORD),
    )
    run(environ, "disable-user", "bob")
    capsys.readouterr()

    code = run(environ, "list-users")

    assert code == 0
    assert capsys.readouterr().out.splitlines() == [
        "alice\tadmin\tactive",
        "bob\tuser\tdisabled",
    ]


def test_unknown_role_is_rejected_by_argument_parser(environ):
    with pytest.raises(SystemExit) as exit_info:
        run(environ, "create-user", "alice", "--role", "root")

    assert exit_info.value.code == 2