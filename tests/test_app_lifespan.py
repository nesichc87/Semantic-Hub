import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import CSRF_COOKIE, CSRF_HEADER
from app.catalog.seed import DEFAULT_SEED_PATH, load_seed
from app.fetch.safe_fetcher import SafeFetcher
from app import main as main_module
from app.main import app
from app.api.routes import semantic


def sqlite_url(path) -> str:
    return f"sqlite:///{path.as_posix()}"


def test_worker_runs_while_app_is_running(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "catalog.db"))
    monkeypatch.setenv("SEMANTIC_HUB_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)

    with TestClient(app):
        worker = app.state.worker
        assert worker.is_running()

    assert not worker.is_running()
    assert app.state.worker is None


def test_no_worker_without_database(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "missing" / "catalog.db")
    )
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)

    with TestClient(app):
        assert app.state.worker is None




PASSWORD = "correct horse battery"


def test_auth_works_while_app_is_running(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "catalog.db"))
    monkeypatch.setenv("SEMANTIC_HUB_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)
    monkeypatch.delenv("SEMANTIC_HUB_COOKIE_SECURE", raising=False)

    with TestClient(app) as client:
        app.state.auth.accounts.create_user("alice", PASSWORD, "user")
        login = client.post(
            "/api/auth/login", json={"username": "alice", "password": PASSWORD}
        )
        me = client.get("/api/auth/me")

    assert login.status_code == 200
    assert me.json() == {"username": "alice", "role": "user"}
    assert app.state.auth is None


def test_auth_unavailable_without_database(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "missing" / "catalog.db")
    )
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)
    monkeypatch.delenv("SEMANTIC_HUB_COOKIE_SECURE", raising=False)

    with TestClient(app) as client:
        assert app.state.auth is None
        assert client.get("/api/auth/me").status_code == 503


def test_invalid_cookie_secure_stops_start_and_closes_catalog(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "catalog.db"))
    monkeypatch.setenv("SEMANTIC_HUB_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)
    monkeypatch.setenv("SEMANTIC_HUB_COOKIE_SECURE", "ture")

    with pytest.raises(ValueError, match="SEMANTIC_HUB_COOKIE_SECURE"):
        with TestClient(app):
            pass

    assert app.state.catalog is None


def test_admin_adds_source_while_app_is_running(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "catalog.db"))
    monkeypatch.setenv("SEMANTIC_HUB_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)
    monkeypatch.delenv("SEMANTIC_HUB_COOKIE_SECURE", raising=False)
    entry = {
        "type": "rdf",
        "config": {
            "id": "demo",
            "prefix": "demo:",
            "namespace": "https://data.example/demo#",
            "locations": ["https://data.example/demo.ttl"],
            "format": "turtle",
        },
    }

    with TestClient(app) as client:
        app.state.auth.accounts.create_user("alice", PASSWORD, "admin")
        client.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
        response = client.post(
            "/api/sources",
            json=entry,
            headers={CSRF_HEADER: client.cookies.get(CSRF_COOKIE)},
        )
        stored = app.state.catalog.catalog.get("demo")

    assert response.status_code == 201
    assert stored.status == "proposed"


def test_seed_sources_are_available_while_app_is_running(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "catalog.db"))
    monkeypatch.setenv("SEMANTIC_HUB_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)
    monkeypatch.delenv("SEMANTIC_HUB_COOKIE_SECURE", raising=False)

    with TestClient(app) as client:
        app.state.auth.accounts.create_user("alice", PASSWORD, "admin")
        client.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
        response = client.get("/api/seed-sources")

    assert response.status_code == 200
    ids = [item["id"] for item in response.json()]
    assert ids
    assert ids == [seed.id for seed in load_seed(DEFAULT_SEED_PATH)]
    assert app.state.seeds is None


def test_app_starts_without_readable_seed_file(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "catalog.db"))
    monkeypatch.setenv("SEMANTIC_HUB_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)
    monkeypatch.delenv("SEMANTIC_HUB_COOKIE_SECURE", raising=False)
    monkeypatch.setattr("app.main.DEFAULT_SEED_PATH", tmp_path / "missing.json")

    with TestClient(app) as client:
        app.state.auth.accounts.create_user("alice", PASSWORD, "admin")
        client.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
        seeds = client.get("/api/seed-sources")
        health = client.get("/health")

    assert seeds.status_code == 503
    assert health.status_code == 200


def test_settings_are_available_while_app_is_running(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "catalog.db"))
    monkeypatch.setenv("SEMANTIC_HUB_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)
    monkeypatch.delenv("SEMANTIC_HUB_COOKIE_SECURE", raising=False)

    with TestClient(app) as client:
        app.state.auth.accounts.create_user("alice", PASSWORD, "user")
        client.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
        response = client.get("/api/settings")

    assert response.status_code == 200
    assert response.json() == {"user_proposals_enabled": False}


def test_fetcher_for_previews_is_available_while_app_is_running(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "catalog.db"))
    monkeypatch.setenv("SEMANTIC_HUB_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)

    with TestClient(app):
        assert isinstance(app.state.fetcher, SafeFetcher)

    assert app.state.fetcher is None


def test_download_table_is_available_while_app_is_running(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "catalog.db"))
    monkeypatch.setenv("SEMANTIC_HUB_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)

    with TestClient(app):
        assert [entry.namespace for entry in app.state.downloads] == ["https://schema.org/"]

    assert app.state.downloads is None


def test_app_starts_without_readable_download_table(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "catalog.db"))
    monkeypatch.setenv("SEMANTIC_HUB_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)
    monkeypatch.setattr("app.main.DEFAULT_DOWNLOADS_PATH", tmp_path / "missing.json")

    with TestClient(app) as client:
        assert app.state.downloads is None
        health = client.get("/health")

    assert health.status_code == 200


def test_registry_for_overlaps_is_available_while_app_is_running(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "catalog.db"))
    monkeypatch.setenv("SEMANTIC_HUB_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)

    with TestClient(app):
        assert app.state.registry is semantic.registry

    assert app.state.registry is None


def test_overlap_report_route_is_included():
    assert "/api/overlaps" in app.openapi()["paths"]


def test_invalid_database_start_timeout_stops_start(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "catalog.db"))
    monkeypatch.setenv("SEMANTIC_HUB_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_START_TIMEOUT", "soon")

    with pytest.raises(ValueError, match="SEMANTIC_HUB_DATABASE_START_TIMEOUT"):
        with TestClient(app):
            pass


def test_database_start_timeout_is_passed_to_the_catalog(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_URL", sqlite_url(tmp_path / "catalog.db"))
    monkeypatch.setenv("SEMANTIC_HUB_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SEMANTIC_HUB_SEED_SOURCES", raising=False)
    monkeypatch.setenv("SEMANTIC_HUB_DATABASE_START_TIMEOUT", "7")
    real_init_catalog = main_module.init_catalog
    passed = []

    def spy(environ, *args, **kwargs):
        passed.append(kwargs.get("retry_seconds"))
        return real_init_catalog(environ, *args, **kwargs)

    monkeypatch.setattr(main_module, "init_catalog", spy)

    with TestClient(app):
        pass

    assert passed == [7.0]
