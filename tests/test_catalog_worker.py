import time
from datetime import datetime

import pytest
from sqlalchemy import create_engine

from app.catalog.db import upgrade_database
from app.catalog.repository import SourceCatalog
from app.catalog.worker import SourceWorker
from app.fetch.cache import SourceCache
from app.registry.registry import SemanticRegistry


LOCATION = "https://example.org/vocab.ttl"

ENTRY = {
    "type": "rdf",
    "config": {
        "id": "example",
        "prefix": "ex:",
        "namespace": "https://example.org/vocab/",
        "locations": [LOCATION],
        "format": "turtle",
        "prefixes": {
            "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
            "t": "https://example.org/types/",
        },
        "types": ["t:Unit"],
        "label": ["rdfs:label"],
    },
}


def turtle(label: str) -> bytes:
    return f"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix ex: <https://example.org/vocab/> .
@prefix t: <https://example.org/types/> .
ex:Metre a t:Unit ; rdfs:label "{label}"@en .
""".encode("utf-8")


class FakeFetch:
    def __init__(self, data: bytes):
        self.data = data
        self.fail = False
        self.calls = []

    def __call__(self, location: str, fmt: str) -> bytes:
        self.calls.append(location)
        if self.fail:
            raise RuntimeError("source unavailable")
        return self.data


@pytest.fixture
def catalog(catalog_url):
    upgrade_database(catalog_url)
    engine = create_engine(catalog_url)
    yield SourceCatalog(engine)
    engine.dispose()


@pytest.fixture
def cache(tmp_path):
    return SourceCache(tmp_path / "cache")


def approve(catalog):
    catalog.add(ENTRY)
    catalog.set_status("example", "approved")


def make_worker(catalog, cache, fetch, registry=None):
    registry = registry if registry is not None else SemanticRegistry()
    return SourceWorker(catalog, registry, cache, fetch), registry


def test_empty_queue(catalog, cache):
    worker, _ = make_worker(catalog, cache, FakeFetch(turtle("metre")))

    assert worker.process_next() is False


def test_enqueue_registers_placeholder_answering_unavailable(catalog, cache):
    approve(catalog)
    worker, registry = make_worker(catalog, cache, FakeFetch(turtle("metre")))

    worker.enqueue("example")

    assert registry.source_ids() == ["example"]
    with pytest.raises(RuntimeError):
        registry.get_source("ex:Metre").resolve("ex:Metre")


@pytest.mark.parametrize("status", [None, "proposed", "rejected"])
def test_enqueue_rejects_unknown_or_not_loadable_source(catalog, cache, status):
    if status is not None:
        catalog.add(ENTRY)
        if status == "rejected":
            catalog.set_status("example", "rejected")
    worker, registry = make_worker(catalog, cache, FakeFetch(turtle("metre")))

    with pytest.raises(ValueError):
        worker.enqueue("example")
    assert registry.source_ids() == []


def test_first_load_activates_source(catalog, cache):
    approve(catalog)
    fetch = FakeFetch(turtle("metre"))
    worker, registry = make_worker(catalog, cache, fetch)
    worker.enqueue("example")

    assert worker.process_next() is True

    assert registry.get_source("ex:Metre").resolve("ex:Metre").name == "metre"
    record = catalog.get("example")
    assert (record.status, record.status_reason) == ("active", None)
    load = catalog.list_loads("example")[0]
    assert (load.outcome, load.message, load.from_cache) == ("ok", "concepts: 1", False)
    assert fetch.calls == [LOCATION]


def test_failed_first_load_sets_error_and_keeps_placeholder(catalog, cache):
    approve(catalog)
    fetch = FakeFetch(turtle("metre"))
    fetch.fail = True
    worker, registry = make_worker(catalog, cache, fetch)
    worker.enqueue("example")

    worker.process_next()

    record = catalog.get("example")
    assert record.status == "error"
    assert "source unavailable" in record.status_reason
    with pytest.raises(RuntimeError):
        registry.get_source("ex:Metre").resolve("ex:Metre")
    assert catalog.list_loads("example")[0].outcome == "error"


def test_load_after_restart_comes_from_cache_without_fetching(catalog, cache):
    approve(catalog)
    worker, _ = make_worker(catalog, cache, FakeFetch(turtle("metre")))
    worker.enqueue("example")
    worker.process_next()

    offline = FakeFetch(turtle("ignored"))
    offline.fail = True
    restarted, registry = make_worker(catalog, cache, offline)
    restarted.enqueue("example")
    restarted.process_next()

    assert registry.get_source("ex:Metre").resolve("ex:Metre").name == "metre"
    assert catalog.get("example").status == "active"
    assert catalog.list_loads("example")[0].from_cache is True
    assert offline.calls == []


def test_successful_reload_replaces_source(catalog, cache):
    approve(catalog)
    fetch = FakeFetch(turtle("metre"))
    worker, registry = make_worker(catalog, cache, fetch)
    worker.enqueue("example")
    worker.process_next()

    fetch.data = turtle("meter")
    worker.enqueue("example", refresh=True)
    worker.process_next()

    assert registry.source_ids() == ["example"]
    assert registry.get_source("ex:Metre").resolve("ex:Metre").name == "meter"
    assert catalog.get("example").status == "active"


def test_failed_reload_keeps_old_version_active(catalog, cache):
    approve(catalog)
    fetch = FakeFetch(turtle("metre"))
    worker, registry = make_worker(catalog, cache, fetch)
    worker.enqueue("example")
    worker.process_next()

    fetch.fail = True
    worker.enqueue("example", refresh=True)
    worker.process_next()

    record = catalog.get("example")
    assert record.status == "active"
    assert record.status_reason.startswith("Last reload failed")
    assert registry.get_source("ex:Metre").resolve("ex:Metre").name == "metre"
    assert catalog.list_loads("example")[0].outcome == "error"

def wait_for_status(catalog, status, timeout=5.0):
    deadline = time.monotonic() + timeout
    while catalog.get("example").status != status and time.monotonic() < deadline:
        time.sleep(0.02)


def test_thread_processes_queued_jobs(catalog, cache):
    approve(catalog)
    worker, registry = make_worker(catalog, cache, FakeFetch(turtle("metre")))

    worker.start()
    try:
        worker.enqueue("example")
        wait_for_status(catalog, "active")
    finally:
        worker.stop()

    assert catalog.get("example").status == "active"
    assert registry.get_source("ex:Metre").resolve("ex:Metre").name == "metre"
    assert not worker.is_running()


def test_thread_survives_unexpected_error_in_a_job(catalog, cache, monkeypatch):
    approve(catalog)
    worker, _ = make_worker(catalog, cache, FakeFetch(turtle("metre")))
    original_load = worker._load
    calls = []

    def flaky_load(source_id, refresh):
        calls.append(source_id)
        if len(calls) == 1:
            raise RuntimeError("database gone")
        original_load(source_id, refresh)

    monkeypatch.setattr(worker, "_load", flaky_load)

    worker.start()
    try:
        worker.enqueue("example")
        worker.enqueue("example")
        wait_for_status(catalog, "active")
    finally:
        worker.stop()

    assert calls == ["example", "example"]
    assert catalog.get("example").status == "active"


def test_remove_unregisters_loaded_source(catalog, cache):
    approve(catalog)
    worker, registry = make_worker(catalog, cache, FakeFetch(turtle("metre")))
    worker.enqueue("example")
    worker.process_next()
    assert "example" in registry.source_ids()

    worker.remove("example")

    assert "example" not in registry.source_ids()


def test_remove_of_unregistered_source_does_nothing(catalog, cache):
    worker, registry = make_worker(catalog, cache, FakeFetch(turtle("metre")))

    worker.remove("example")

    assert "example" not in registry.source_ids()


def test_forget_unregisters_source_and_clears_its_cache(catalog, cache):
    approve(catalog)
    worker, registry = make_worker(catalog, cache, FakeFetch(turtle("metre")))
    worker.enqueue("example")
    worker.process_next()

    worker.forget("example")

    assert "example" not in registry.source_ids()
    assert cache.get("example", LOCATION) is None


def test_source_added_again_after_deletion_loads_new_data(catalog, cache):
    approve(catalog)
    fetch = FakeFetch(turtle("old"))
    worker, registry = make_worker(catalog, cache, fetch)
    worker.enqueue("example")
    worker.process_next()
    catalog.set_status("example", "disabled")

    worker.forget("example")
    catalog.delete("example")
    fetch.data = turtle("new")
    approve(catalog)
    worker.enqueue("example")
    worker.process_next()

    assert registry.get_source("ex:Metre").resolve("ex:Metre").name == "new"
    assert len(fetch.calls) == 2


def test_loaded_source_resolves_with_catalog_provenance(catalog, cache):
    catalog.add(ENTRY, license="CC BY 4.0")
    catalog.set_status("example", "approved")
    worker, registry = make_worker(catalog, cache, FakeFetch(turtle("metre")))
    worker.enqueue("example")
    worker.process_next()

    concept = registry.get_source("ex:Metre").resolve("ex:Metre")

    assert concept.provenance["source"] == "example"
    assert concept.provenance["license"] == "CC BY 4.0"
    assert concept.provenance["locations"] == [LOCATION]
    assert datetime.fromisoformat(concept.provenance["loaded_at"]).tzinfo is not None
