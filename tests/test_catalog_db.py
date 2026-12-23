from sqlalchemy import create_engine, inspect

from app.catalog.db import downgrade_database, upgrade_database


def table_columns(url: str) -> dict[str, set[str]]:
    engine = create_engine(url)
    try:
        inspector = inspect(engine)
        return {
            table: {column["name"] for column in inspector.get_columns(table)}
            for table in inspector.get_table_names()
        }
    finally:
        engine.dispose()


def test_upgrade_creates_catalog_tables(catalog_url):
    upgrade_database(catalog_url)

    columns = table_columns(catalog_url)
    assert columns["sources"] == {
        "id",
        "type",
        "config",
        "prefixes",
        "status",
        "status_reason",
        "license",
        "created_at",
        "updated_at",
        "proposed_by",
    }
    assert columns["source_loads"] == {
        "id",
        "source_id",
        "started_at",
        "finished_at",
        "outcome",
        "message",
        "from_cache",
    }


def test_upgrade_twice_is_harmless(catalog_url):
    upgrade_database(catalog_url)
    upgrade_database(catalog_url)

    assert {"sources", "source_loads"} <= set(table_columns(catalog_url))


def test_downgrade_removes_catalog_tables(catalog_url):
    upgrade_database(catalog_url)

    downgrade_database(catalog_url)

    assert not {"sources", "source_loads"} & set(table_columns(catalog_url))


def test_downgrade_of_empty_database_is_harmless(catalog_url):
    downgrade_database(catalog_url)

    assert not {"sources", "source_loads"} & set(table_columns(catalog_url))

def test_upgrade_creates_auth_and_settings_tables(catalog_url):
    upgrade_database(catalog_url)

    columns = table_columns(catalog_url)
    assert columns["users"] == {
        "id",
        "username",
        "password_hash",
        "role",
        "disabled",
        "created_at",
    }
    assert columns["sessions"] == {
        "id",
        "token_hash",
        "csrf_hash",
        "user_id",
        "created_at",
        "expires_at",
    }
    assert columns["settings"] == {"key", "value"}


def test_downgrade_removes_auth_and_settings_tables(catalog_url):
    upgrade_database(catalog_url)

    downgrade_database(catalog_url)

    assert not {"users", "sessions", "settings"} & set(table_columns(catalog_url))