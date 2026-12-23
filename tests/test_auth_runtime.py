import pytest
from sqlalchemy import create_engine

from app.auth.dependencies import AuthServices
from app.auth.runtime import init_auth
from app.catalog.db import upgrade_database
from app.catalog.runtime import CatalogState


COOKIE_SECURE = "SEMANTIC_HUB_COOKIE_SECURE"


@pytest.fixture
def catalog_state(catalog_url):
    upgrade_database(catalog_url)
    engine = create_engine(catalog_url)
    yield CatalogState(engine=engine)
    engine.dispose()


def test_init_auth_builds_services_on_catalog_engine(catalog_state):
    auth = init_auth(catalog_state, {})

    assert isinstance(auth, AuthServices)
    assert auth.cookie_secure is False
    assert auth.settings.user_proposals_enabled() is False


def test_init_auth_reads_cookie_secure(catalog_state):
    auth = init_auth(catalog_state, {COOKIE_SECURE: "true"})

    assert auth.cookie_secure is True


def test_init_auth_returns_none_without_database():
    assert init_auth(CatalogState(error="OperationalError: down"), {}) is None


def test_init_auth_rejects_invalid_cookie_secure_without_database():
    with pytest.raises(ValueError, match=COOKIE_SECURE):
        init_auth(CatalogState(error="OperationalError: down"), {COOKIE_SECURE: "ture"})