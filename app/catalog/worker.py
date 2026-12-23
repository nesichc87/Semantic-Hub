"""Loading of catalog sources into the registry (ADR-005).

``start`` processes jobs in a background thread; ``process_next`` handles
one job without a thread (used by tests). ``remove`` unregisters a source,
``forget`` also removes its cached files.
"""

import logging
import queue
import threading
from collections.abc import Callable
from datetime import datetime, timezone

from app.catalog.repository import SourceCatalog, SourceRecord
from app.fetch.cache import Fetch, SourceCache
from app.registry.registry import SemanticRegistry
from app.sources.generic.factory import create_source
from app.sources.provenance import ProvenanceSource
from app.sources.unavailable import UnavailableSource


logger = logging.getLogger(__name__)

LOADABLE_STATUSES = ("approved", "active", "error", "loading")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _provenance(record: SourceRecord, loaded_at: datetime) -> dict[str, str | list[str]]:
    """Provenance a loaded catalog source adds to its concepts (Q4)."""
    config = record.config
    extra: dict[str, str | list[str]] = {
        "locations": list(config.get("locations") or [config["location"]]),
        "loaded_at": loaded_at.isoformat(),
    }
    if record.license:
        extra["license"] = record.license
    return extra


class SourceWorker:

    def __init__(
            self,
            catalog: SourceCatalog,
            registry: SemanticRegistry,
            cache: SourceCache,
            fetch: Fetch,
            clock: Callable[[], datetime] = _utc_now,
            poll_interval: float = 0.1,
    ):
        self._catalog = catalog
        self._registry = registry
        self._cache = cache
        self._fetch = fetch
        self._clock = clock
        self._poll_interval = poll_interval
        self._queue: queue.Queue[tuple[str, bool]] = queue.Queue()
        self._stopping = threading.Event()
        self._thread: threading.Thread | None = None

    def enqueue(self, source_id: str, refresh: bool = False) -> None:
        """Queue a load job; until it is done, the source answers with 503."""
        record = self._catalog.get(source_id)
        if record is None:
            raise ValueError(f"Unknown source ID: {source_id}")
        if record.status not in LOADABLE_STATUSES:
            raise ValueError(f"Source '{source_id}' cannot be loaded in status {record.status}")
        if source_id not in self._registry.source_ids():
            self._registry.register(
                source_id, UnavailableSource(record.prefixes, f"Source '{source_id}' is loading")
            )
        self._queue.put((source_id, refresh))

    def remove(self, source_id: str) -> None:
        """Unregister a source, e.g. after it was disabled; unknown IDs are ignored."""
        try:
            self._registry.unregister(source_id)
        except ValueError:
            pass  # not registered

    def forget(self, source_id: str) -> None:
        """Unregister a source and remove its cached files, before it is deleted.

        Raises OSError if the files cannot be removed.
        """
        self.remove(source_id)
        self._cache.clear(source_id)

    def process_next(self) -> bool:
        """Handle one job; False if the queue is empty."""
        try:
            source_id, refresh = self._queue.get_nowait()
        except queue.Empty:
            return False
        try:
            self._load(source_id, refresh)
        finally:
            self._queue.task_done()
        return True

    def start(self) -> None:
        """Process jobs in a background thread until stop() is called."""
        if self.is_running():
            return
        self._stopping.clear()
        self._thread = threading.Thread(target=self._run, name="source-worker", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stopping.set()
        if self._thread is not None:
            self._thread.join(timeout)
            if not self._thread.is_alive():
                self._thread = None

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _run(self) -> None:
        while not self._stopping.is_set():
            try:
                busy = self.process_next()
            except Exception:
                # e.g. the database is gone in the middle of a job; keep the thread alive
                logger.exception("Load job failed unexpectedly")
                busy = True
            if not busy:
                self._stopping.wait(self._poll_interval)

    def _load(self, source_id: str, refresh: bool) -> None:
        record = self._catalog.get(source_id)
        if record is None or record.status not in LOADABLE_STATUSES:
            logger.info("Load job for source '%s' skipped", source_id)
            return  # removed or status changed since the job was queued

        was_active = record.status == "active"
        if record.status != "loading":  # "loading" may be left over from a crash
            self._catalog.set_status(source_id, "loading")
        started = self._clock()

        fetch_count = 0

        def counting_fetch(location: str, fmt: str) -> bytes:
            nonlocal fetch_count
            fetch_count += 1
            return self._fetch(location, fmt)

        try:
            source = create_source(
                {"type": record.type, "config": record.config},
                self._cache.fetcher(source_id, counting_fetch, refresh=refresh),
            )
            count = source.load()
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            logger.warning("Loading source '%s' failed: %s", source_id, message, exc_info=True)
            if was_active:
                # The old version stays registered and active (decision 2a).
                self._catalog.set_status(source_id, "active", reason=f"Last reload failed: {message}")
            else:
                self._catalog.set_status(source_id, "error", reason=message)
                self._put(
                    source_id,
                    UnavailableSource(record.prefixes, f"Source '{source_id}' could not be loaded"),
                )
            self._catalog.record_load(
                source_id, started, self._clock(), "error", message, from_cache=fetch_count == 0
            )
            return

        self._put(source_id, ProvenanceSource(source, _provenance(record, started)))
        self._catalog.set_status(source_id, "active")
        self._catalog.record_load(
            source_id, started, self._clock(), "ok", f"concepts: {count}", from_cache=fetch_count == 0
        )

    def _put(self, source_id: str, source) -> None:
        if source_id in self._registry.source_ids():
            self._registry.replace(source_id, source)
        else:
            self._registry.register(source_id, source)
