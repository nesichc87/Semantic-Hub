from fastapi.testclient import TestClient

from app.main import app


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