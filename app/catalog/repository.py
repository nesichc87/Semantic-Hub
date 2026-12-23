"""Repository of the source catalog.

Entries use the catalog format {"type": ..., "config": {...}} and are
validated with the source factory, without loading the source.
"""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import Engine, delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.catalog.models import (
    DELETABLE_STATUSES,
    SOURCE_STATUSES,
    STATUS_TRANSITIONS,
    Source,
    SourceLoad,
)
from app.sources.generic.factory import create_source


class CatalogConflictError(ValueError):
    """A source ID or prefix conflicts with an existing or reserved one."""


@dataclass(frozen=True)
class SourceRecord:
    id: str
    type: str
    config: dict
    prefixes: list[str]
    status: str
    status_reason: str | None
    license: str | None
    created_at: datetime
    updated_at: datetime
    proposed_by: str | None = None


LOAD_OUTCOMES = ("ok", "error")


@dataclass(frozen=True)
class LoadRecord:
    id: int
    source_id: str
    started_at: datetime
    finished_at: datetime | None
    outcome: str | None
    message: str | None
    from_cache: bool


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _no_fetch(location: str, fmt: str) -> bytes:
    raise RuntimeError("Sources are not loaded when they are added to the catalog")


def _overlaps(first: str, second: str) -> bool:
    """Two prefixes overlap if they are equal or one starts with the other."""
    return first.startswith(second) or second.startswith(first)

def _prefixes(source) -> list[str]:
    """Main prefix and, for XSD sources, the prefixes of imported namespaces."""
    return [source.config.prefix, *getattr(source.config, "import_prefixes", {}).values()]

def _locations(config: Mapping) -> list[tuple[str, str | None]]:
    """Locations of a source; for tables with the sheet, since the sheets of one file can be separate sources."""
    if "locations" in config:
        return [(location, None) for location in config["locations"]]
    return [(config["location"], config.get("sheet"))]

def _duplicate_message(location: str, sheet: str | None, owner: str) -> str:
    where = f"Location '{location}', sheet '{sheet}'," if sheet is not None else f"Location '{location}'"
    return f"{where} is already used by source '{owner}'"

def _check_transition(row: Source, status: str) -> None:
    if status not in STATUS_TRANSITIONS[row.status]:
        raise ValueError(
            f"Status change not allowed for {row.id}: {row.status} -> {status}"
        )


class SourceCatalog:

    def __init__(
            self,
            engine: Engine,
            reserved_prefixes: Iterable[str] = (),
            reserved_ids: Iterable[str] = (),
            clock: Callable[[], datetime] = _utc_now,
    ):
        self._sessions = sessionmaker(engine, expire_on_commit=False)
        self._reserved = list(reserved_prefixes)
        self._reserved_ids = set(reserved_ids)
        self._clock = clock

    def add(
            self,
            entry: Mapping,
            license: str | None = None,
            proposed_by: str | None = None,
            approved: bool = False,
    ) -> SourceRecord:
        """Validate an entry and store it as a proposed source.

        With approved=True the source is stored as approved in the same step;
        an approved source needs a license.
        """
        if approved and not license:
            raise ValueError("An approved source needs a license")
        source = create_source(entry, _no_fetch)  # raises ValueError if invalid
        source_id = source.config.id
        prefixes = _prefixes(source)

        try:
            with self._sessions.begin() as session:
                conflicts = self._find_conflicts(session, source)
                if conflicts:
                    raise CatalogConflictError(conflicts[0])

                now = self._clock()
                row = Source(
                    id=source_id,
                    type=entry["type"],
                    config=dict(entry["config"]),
                    prefixes=prefixes,
                    status="approved" if approved else "proposed",
                    status_reason=None,
                    license=license,
                    created_at=now,
                    updated_at=now,
                    proposed_by=proposed_by,
                )
                session.add(row)
                record = _to_record(row)
        except IntegrityError as exc:
            # Another request stored the same source ID in the meantime.
            raise CatalogConflictError(f"Source ID already exists: {source_id}") from exc
        return record

    def conflicts(self, entry: Mapping) -> list[str]:
        """Conflicts of an entry with reserved and stored sources; nothing is stored.

        Raises ValueError if the entry is invalid.
        """
        source = create_source(entry, _no_fetch)
        with self._sessions() as session:
            return self._find_conflicts(session, source)

    def duplicates(self, entry: Mapping) -> list[str]:
        """Other sources that use the same location as the entry; nothing is stored.

        For tables, the sheet is compared as well. The source with the same ID
        and rejected sources are ignored. Raises ValueError if the entry is invalid.
        """
        source = create_source(entry, _no_fetch)
        wanted = _locations(entry["config"])
        found = []
        with self._sessions() as session:
            for row in session.scalars(select(Source).order_by(Source.id)):
                if row.id == source.config.id or row.status == "rejected":
                    continue
                for location, sheet in _locations(row.config):
                    if (location, sheet) in wanted:
                        found.append(_duplicate_message(location, sheet, row.id))
        return found

    def _find_conflicts(self, session, source) -> list[str]:
        """Reserved or existing source ID, then overlapping prefixes, in this order."""
        source_id = source.config.id
        found = []
        if source_id in self._reserved_ids:
            found.append(f"Source ID is reserved: {source_id}")
        elif session.get(Source, source_id) is not None:
            found.append(f"Source ID already exists: {source_id}")

        taken = [(prefix, "reserved") for prefix in self._reserved]
        for other in session.scalars(select(Source)):
            taken += [(prefix, other.id) for prefix in other.prefixes]
        for prefix in _prefixes(source):
            for existing, owner in taken:
                if _overlaps(prefix, existing):
                    found.append(f"Prefix '{prefix}' overlaps with '{existing}' ({owner})")
        return found


    def get(self, source_id: str) -> SourceRecord | None:
        with self._sessions() as session:
            row = session.get(Source, source_id)
            return _to_record(row) if row is not None else None

    def list_sources(self) -> list[SourceRecord]:
        with self._sessions() as session:
            rows = session.scalars(select(Source).order_by(Source.created_at, Source.id))
            return [_to_record(row) for row in rows]

    def set_status(self, source_id: str, status: str, reason: str | None = None) -> SourceRecord:
        if status not in SOURCE_STATUSES:
            raise ValueError(f"Unknown status: {status}")
        with self._sessions.begin() as session:
            row = session.get(Source, source_id)
            if row is None:
                raise ValueError(f"Unknown source ID: {source_id}")
            _check_transition(row, status)
            row.status = status
            row.status_reason = reason
            row.updated_at = self._clock()
            record = _to_record(row)
        return record

    def approve(self, source_id: str, license: str) -> SourceRecord:
        """Approve a source and store the license the admin confirmed.

        Status, license and reason change together or not at all.
        """
        with self._sessions.begin() as session:
            row = session.get(Source, source_id)
            if row is None:
                raise ValueError(f"Unknown source ID: {source_id}")
            _check_transition(row, "approved")
            row.status = "approved"
            row.status_reason = None
            row.license = license
            row.updated_at = self._clock()
            record = _to_record(row)
        return record

    def delete(self, source_id: str) -> None:
        """Delete a disabled or rejected source with its load attempts.

        Its source ID and prefixes can be used again afterwards.
        """
        with self._sessions.begin() as session:
            row = session.get(Source, source_id)
            if row is None:
                raise ValueError(f"Unknown source ID: {source_id}")
            if row.status not in DELETABLE_STATUSES:
                raise ValueError(f"Source '{source_id}' cannot be deleted in status {row.status}")
            # Deleted explicitly: SQLite does not enforce foreign keys by default.
            session.execute(delete(SourceLoad).where(SourceLoad.source_id == source_id))
            session.delete(row)

    def record_load(
        self,
        source_id: str,
        started_at: datetime,
        finished_at: datetime,
        outcome: str,
        message: str,
        from_cache: bool,
    ) -> LoadRecord:
        """Store the result of one load attempt."""
        if outcome not in LOAD_OUTCOMES:
            raise ValueError(f"Unknown load outcome: {outcome}")
        with self._sessions.begin() as session:
            # Checked explicitly: SQLite does not enforce foreign keys by default.
            if session.get(Source, source_id) is None:
                raise ValueError(f"Unknown source ID: {source_id}")
            row = SourceLoad(
                source_id=source_id,
                started_at=started_at,
                finished_at=finished_at,
                outcome=outcome,
                message=message,
                from_cache=from_cache,
            )
            session.add(row)
            session.flush()  # assigns the ID
            record = _to_load_record(row)
        return record

    def list_loads(self, source_id: str) -> list[LoadRecord]:
        """Load attempts of a source, newest first."""
        with self._sessions() as session:
            rows = session.scalars(
                select(SourceLoad)
                .where(SourceLoad.source_id == source_id)
                .order_by(SourceLoad.started_at.desc(), SourceLoad.id.desc())
            )
            return [_to_load_record(row) for row in rows]


def _aware(value: datetime) -> datetime:
    # SQLite stores no time zone; all times in the catalog are UTC.
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def _to_record(row: Source) -> SourceRecord:
    return SourceRecord(
        id=row.id,
        type=row.type,
        config=dict(row.config),
        prefixes=list(row.prefixes),
        status=row.status,
        status_reason=row.status_reason,
        license=row.license,
        created_at=_aware(row.created_at),
        updated_at=_aware(row.updated_at),
        proposed_by=row.proposed_by,
    )

def _to_load_record(row: SourceLoad) -> LoadRecord:
    return LoadRecord(
        id=row.id,
        source_id=row.source_id,
        started_at=_aware(row.started_at),
        finished_at=_aware(row.finished_at) if row.finished_at is not None else None,
        outcome=row.outcome,
        message=row.message,
        from_cache=row.from_cache,
    )
