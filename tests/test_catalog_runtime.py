import json
import logging
import time

import pytest

from app.catalog.repository import CatalogConflictError
from app.catalog.runtime import (
    BUILTIN_IDS,
    BUILTIN_PREFIXES,
    check_database,
    init_catalog,
    start_worker,
)
from app.registry.registry import SemanticRegistry


def sqlite_url(path) -> str:
    return f"sqlite:///{path.as_posix()}"


def rdf_entry(source_id, prefix):
    return {
        "type": "rdf",
        "config": {
            "id": source_id,
            "prefix": prefix,
            "namespace": f"https://example.org/{source_id}/",
            "locations": [f"https://example.org/{source_id}.ttl"],
            "format": "turtle",
        },
    }


def write_seed(tmp_path):
    path = tmp_path / "seed.json"
    seed = [{"id": "units", "description": "Units", "license": "MIT", "entry": rdf_entry("units", "u:")}]
    path.write_text(json.dumps(seed), encoding="utf-8")
    return path


@pytest.fixture
def ok_state(catalog_url):
    state = init_catalog({"SEMANTIC_HUB_DATABASE_URL": catalog_url})
    yield state
    state.close()


def test_init_creates_catalog_on_reachable_database(ok_state):
    assert ok_state.error is None
    assert ok_state.catalog.list_sources() == []
    assert check_database(ok_state)


def test_init_reports_unreachable_database_instead_of_raising(tmp_path):
    state = init_catalog(
        {"SEMANTIC_HUB_DATABASE_URL": sqlite_url(tmp_path / "missing" / "catalog.db")}
    )
    try:
        assert state.catalog is None
        assert state.error
        assert not check_database(state)
    finally:
        state.close()


def test_builtin_prefixes_are_reserved(ok_state):
    assert set(BUILTIN_PREFIXES) == {"mock:"}

    with pytest.raises(CatalogConflictError):
        ok_state.catalog.add(rdf_entry("other", "mock:x:"))


def test_init_preselects_seed_sources(tmp_path, catalog_url):
    state = init_catalog(
        {
            "SEMANTIC_HUB_DATABASE_URL": catalog_url,
            "SEMANTIC_HUB_SEED_SOURCES": "units",
        },
        seed_path=write_seed(tmp_path),
    )
    try:
        assert [(record.id, record.status) for record in state.catalog.list_sources()] == [
            ("units", "approved")
        ]
    finally:
        state.close()


def test_failed_preselection_keeps_catalog_usable(tmp_path, catalog_url, caplog):
    with caplog.at_level(logging.WARNING):
        state = init_catalog(
            {
                "SEMANTIC_HUB_DATABASE_URL": catalog_url,
                "SEMANTIC_HUB_SEED_SOURCES": "missing",
            },
            seed_path=write_seed(tmp_path),
        )
    try:
        assert state.error is None
        assert state.catalog.list_sources() == []
        assert "missing" in caplog.text
    finally:
        state.close()

def test_builtin_source_ids_are_reserved(ok_state):
    assert set(BUILTIN_IDS) == {"mock"}

    with pytest.raises(CatalogConflictError):
        ok_state.catalog.add(rdf_entry("mock", "x:"))

def test_start_worker_loads_only_loadable_sources(tmp_path, catalog_url):
    state = init_catalog({"SEMANTIC_HUB_DATABASE_URL": catalog_url})
    state.catalog.add(rdf_entry("approved-one", "a:"))
    state.catalog.set_status("approved-one", "approved")
    state.catalog.add(rdf_entry("proposed-one", "p:"))
    registry = SemanticRegistry()

    worker = start_worker(
        state,
        registry,
        {"SEMANTIC_HUB_CACHE_DIR": str(tmp_path / "cache")},
        fetch=lambda location, fmt: b"",  # empty but valid Turtle
    )
    try:
        deadline = time.monotonic() + 5
        while state.catalog.get("approved-one").status != "active" and time.monotonic() < deadline:
            time.sleep(0.02)
    finally:
        worker.stop()
        state.close()

    assert registry.source_ids() == ["approved-one"]


def test_start_worker_without_catalog_returns_none(tmp_path):
    state = init_catalog(
        {"SEMANTIC_HUB_DATABASE_URL": sqlite_url(tmp_path / "missing" / "catalog.db")}
    )

    assert start_worker(state, SemanticRegistry(), {}) is None


class FakeTime:
    """Clock and sleep for init_catalog; sleeping advances the clock at once."""

    def __init__(self, on_sleep=lambda count: None):
        self.now = 0.0
        self.waits = []
        self.on_sleep = on_sleep

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.waits.append(seconds)
        self.now += seconds
        self.on_sleep(len(self.waits))


def test_init_makes_a_single_attempt_by_default(tmp_path):
    fake = FakeTime()
    state = init_catalog(
        {"SEMANTIC_HUB_DATABASE_URL": sqlite_url(tmp_path / "missing" / "catalog.db")},
        sleep=fake.sleep,
        clock=fake.clock,
    )

    assert state.catalog is None
    assert fake.waits == []


def test_init_retries_until_the_database_is_reachable(tmp_path):
    folder = tmp_path / "later"

    def create_folder_after_second_wait(count):
        if count == 2:
            folder.mkdir()

    fake = FakeTime(on_sleep=create_folder_after_second_wait)
    state = init_catalog(
        {"SEMANTIC_HUB_DATABASE_URL": sqlite_url(folder / "catalog.db")},
        retry_seconds=60,
        retry_interval=2,
        sleep=fake.sleep,
        clock=fake.clock,
    )
    try:
        assert state.error is None
        assert state.catalog.list_sources() == []
        assert fake.waits == [2, 2]
    finally:
        state.close()


def test_init_gives_up_when_the_time_is_over(tmp_path):
    fake = FakeTime()
    state = init_catalog(
        {"SEMANTIC_HUB_DATABASE_URL": sqlite_url(tmp_path / "missing" / "catalog.db")},
        retry_seconds=5,
        retry_interval=2,
        sleep=fake.sleep,
        clock=fake.clock,
    )

    # Attempts at 0, 2 and 4 seconds; another one at 6 would be too late.
    assert state.catalog is None
    assert state.error
    assert fake.waits == [2, 2]


def test_init_logs_each_failed_attempt_before_retrying(tmp_path, caplog):
    fake = FakeTime()
    with caplog.at_level(logging.INFO, logger="app.catalog.runtime"):
        init_catalog(
            {"SEMANTIC_HUB_DATABASE_URL": sqlite_url(tmp_path / "missing" / "catalog.db")},
            retry_seconds=5,
            retry_interval=2,
            sleep=fake.sleep,
            clock=fake.clock,
        )

    own = [record for record in caplog.records if record.name == "app.catalog.runtime"]
    retries = [record for record in own if record.levelno == logging.INFO]
    warnings = [record for record in own if record.levelno == logging.WARNING]
    assert len(retries) == 2
    assert len(warnings) == 1
