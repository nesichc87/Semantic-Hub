import os

import pytest
from argon2 import PasswordHasher
from sqlalchemy import create_engine

from app.auth.accounts import AccountStore
from app.auth.dependencies import AuthServices
from app.auth.rate_limit import LoginRateLimiter
from app.auth.sessions import SessionStore
from app.auth.settings import SettingsStore
from app.catalog.db import downgrade_database, upgrade_database


TEST_DATABASE_VARIABLE = "SEMANTIC_HUB_TEST_DATABASE_URL"
# Fast Argon2 parameters for tests; the application uses the library defaults.
FAST_HASHER = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)


@pytest.fixture
def catalog_url(tmp_path):
    """Database URL for catalog tests.

    Uses SEMANTIC_HUB_TEST_DATABASE_URL if set (e.g. PostgreSQL in CI),
    otherwise a SQLite file in tmp_path. An external database is emptied
    before and after each test by undoing all migrations.
    """
    url = os.environ.get(TEST_DATABASE_VARIABLE)
    if not url:
        yield f"sqlite:///{(tmp_path / 'catalog.db').as_posix()}"
        return
    downgrade_database(url)
    yield url
    downgrade_database(url)


@pytest.fixture
def engine(catalog_url):
    """Engine for the migrated test database."""
    upgrade_database(catalog_url)
    engine = create_engine(catalog_url)
    yield engine
    engine.dispose()


@pytest.fixture
def auth(engine):
    """Auth services on the test database, with a fast password hasher."""
    return AuthServices(
        accounts=AccountStore(engine, hasher=FAST_HASHER),
        sessions=SessionStore(engine),
        limiter=LoginRateLimiter(),
        settings=SettingsStore(engine),
        cookie_secure=False,
    )
