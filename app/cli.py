"""
Command line for managing user accounts.

Usage: python -m app.cli <command> [arguments]
Passwords are asked interactively, never passed as arguments.
"""

import argparse
import getpass
import os
import sys
from collections.abc import Callable, Mapping, Sequence

from sqlalchemy import create_engine

from app.auth.accounts import AccountStore
from app.auth.models import ROLES
from app.catalog.db import upgrade_database
from app.config import database_url


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli",
        description="Manage Semantic Hub user accounts.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create-user", help="create a user")
    create.add_argument("username")
    create.add_argument("--role", choices=ROLES, default="user")

    set_password = commands.add_parser("set-password", help="set a new password")
    set_password.add_argument("username")

    disable = commands.add_parser("disable-user", help="disable a user")
    disable.add_argument("username")

    commands.add_parser("list-users", help="list all users")
    return parser


def _new_password(ask_password: Callable[[str], str]) -> str:
    password = ask_password("Password: ")
    if ask_password("Repeat password: ") != password:
        raise ValueError("Passwords do not match")
    return password


def main(
    argv: Sequence[str] | None = None,
    environ: Mapping[str, str] = os.environ,
    ask_password: Callable[[str], str] = getpass.getpass,
) -> int:
    """Run one command; return 0 on success and 1 on invalid input."""
    args = _parser().parse_args(argv)
    url = database_url(environ)
    upgrade_database(url)
    engine = create_engine(url)
    try:
        store = AccountStore(engine)
        if args.command == "create-user":
            user = store.create_user(
                args.username, _new_password(ask_password), args.role
            )
            print(f"Created user {user.username} ({user.role})")
        elif args.command == "set-password":
            store.set_password(args.username, _new_password(ask_password))
            print(f"Password changed for {args.username}")
        elif args.command == "disable-user":
            store.disable_user(args.username)
            print(f"Disabled user {args.username}")
        else:
            for user in store.list_users():
                state = "disabled" if user.disabled else "active"
                print(f"{user.username}\t{user.role}\t{state}")
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())