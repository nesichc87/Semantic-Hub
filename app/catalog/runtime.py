"""Source catalog at application start: migrate, open, preselect seed sources.

A database or migration failure does not stop the application: the
catalog is then unavailable (``catalog`` is None) and the reason is kept
in ``error``. Opening the database can be retried for a while, e.g. when
the database starts later than the hub. A failed preselection of seed
sources is only logged.
"""

import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine, create_engine, text

from app.catalog.db import upgrade_database
from app.catalog.repository import SourceCatalog
from app.catalog.seed import DEFAULT_SEED_PATH, load_seed, preselect_seed
from app.catalog.worker import LOADABLE_STATUSES, SourceWorker
from app.config import cache_dir, database_url
from app.fetch.cache import Fetch, SourceCache
from app.fetch.safe_fetcher import SafeFetcher
from app.registry.registry import SemanticRegistry


logger = logging.getLogger(__name__)

# Prefixes of the built-in sources; all real sources are catalog sources now.
BUILTIN_PREFIXES = ("mock:",)  # the comma makes it a tuple
# Registry IDs of the built-in sources; catalog sources must not reuse them.
BUILTIN_IDS = ("mock",)  # the comma makes it a tuple


@dataclass
class CatalogState:
    engine: Engine | None = None
    catalog: SourceCatalog | None = None
    error: str | None = None

    def close(self) -> None:
        if self.engine is not None:
            self.engine.dispose()


def init_catalog(
    environ: Mapping[str, str],
    seed_path: Path | str = DEFAULT_SEED_PATH,
    *,
    retry_seconds: float = 0,
    retry_interval: float = 2,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> CatalogState:
    """Open the catalog; retry opening the database for up to `retry_seconds`.

    A new attempt is only made if it starts within `retry_seconds` after the
    first one; 0 means a single attempt. Seed sources are preselected once
    the database is open.
    """
    url = database_url(environ)
    deadline = clock() + retry_seconds
    attempt = 1
    while True:
        try:
            upgrade_database(url)
            engine = create_engine(url, pool_pre_ping=True)
            break
        except Exception as exc:
            if clock() + retry_interval > deadline:
                logger.warning("Source catalog unavailable: %s", exc, exc_info=True)
                return CatalogState(error=f"{type(exc).__name__}: {exc}")
            logger.info(
                "Source catalog not reachable yet (attempt %d), retrying in %s s: %s",
                attempt,
                retry_interval,
                exc,
            )
            sleep(retry_interval)
            attempt += 1

    catalog = SourceCatalog(
        engine, reserved_prefixes=BUILTIN_PREFIXES, reserved_ids=BUILTIN_IDS
    )
    try:
        preselect_seed(catalog, load_seed(seed_path), environ)
    except Exception as exc:
        logger.warning("Preselection of seed sources failed: %s", exc, exc_info=True)
    return CatalogState(engine=engine, catalog=catalog)


def check_database(state: CatalogState) -> bool:
    """True if the catalog database answers a trivial query."""
    if state.engine is None or state.catalog is None:
        return False
    try:
        with state.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        return False
    return True


def start_worker(
    state: CatalogState,
    registry: SemanticRegistry,
    environ: Mapping[str, str],
    fetch: Fetch | None = None,
) -> SourceWorker | None:
    """Queue all loadable catalog sources and start the worker thread.

    Returns None if the catalog is unavailable. A source that cannot be
    queued is logged and skipped.
    """
    if state.catalog is None:
        return None

    worker = SourceWorker(
        state.catalog,
        registry,
        SourceCache(cache_dir(environ)),
        fetch if fetch is not None else SafeFetcher(),
    )
    try:
        records = state.catalog.list_sources()
    except Exception as exc:
        logger.warning("Catalog sources could not be read: %s", exc, exc_info=True)
        records = []
    for record in records:
        if record.status in LOADABLE_STATUSES:
            try:
                worker.enqueue(record.id)
            except Exception as exc:
                logger.warning("Source '%s' could not be queued: %s", record.id, exc, exc_info=True)
    worker.start()
    return worker
