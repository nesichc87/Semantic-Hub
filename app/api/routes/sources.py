"""Endpoints of the source catalog."""

from dataclasses import asdict, replace
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    model_validator,
)
from rdflib import Graph

from app.auth.dependencies import (
    AuthServices,
    get_auth,
    optional_session,
    require_admin,
    require_user,
)
from app.auth.sessions import ActiveSession
from app.catalog.models import DELETABLE_STATUSES
from app.catalog.repository import CatalogConflictError, SourceCatalog, SourceRecord
from app.catalog.seed import SeedSource, activate_seed
from app.catalog.worker import LOADABLE_STATUSES, SourceWorker
from app.fetch.safe_fetcher import BlockedAddressError, SafeFetcher
from app.catalog.downloads import find_locations
from app.sources.generic.context import describe_context
from app.sources.generic.analyzer import (
    describe_rdf,
    describe_table,
    describe_xsd,
    sample_entry,
    suggest_rdf_config,
    suggest_table_config,
    suggest_xsd_config,
)
from app.sources.generic.formats import (
    format_from_content_type,
    format_from_location,
    raw_github_url,
)
from app.sources.generic.table import read_table


router = APIRouter(prefix="/sources", tags=["Sources"])

# Same length as the column sources.license (String(200)).
LICENSE_MAX_LENGTH = 200
License = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=LICENSE_MAX_LENGTH)
]


class SourceCreate(BaseModel):
    """A catalog entry in the same format as the catalog and the seed file."""

    model_config = ConfigDict(extra="forbid")

    type: str
    config: dict
    license: License | None = None
    approve: StrictBool = False
    confirm_duplicate: StrictBool = False


class SourceDetails(BaseModel):
    """A catalog source; status_reason is only filled for admins."""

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


def get_catalog(request: Request) -> SourceCatalog:
    """Return the source catalog, or answer 503 if it is unavailable."""
    state = getattr(request.app.state, "catalog", None)
    catalog = state.catalog if state is not None else None
    if catalog is None:
        raise HTTPException(status_code=503, detail="Source catalog is unavailable")
    return catalog


@router.post("", status_code=201, response_model=SourceDetails)
def add_source(
    body: SourceCreate,
    request: Request,
    active: ActiveSession = Depends(require_user),
    auth: AuthServices = Depends(get_auth),
    catalog: SourceCatalog = Depends(get_catalog),
):
    """Propose a source: admins always, users only while user proposals are enabled.

    The source is loaded only after an admin approved it. Admins can approve it
    in the same step with approve=true, which needs a license.
    """
    admin = _is_admin(active)
    if not admin and not auth.settings.user_proposals_enabled():
        raise HTTPException(status_code=403, detail="User proposals are disabled")
    if body.approve and not admin:
        raise HTTPException(status_code=403, detail="Only admins can approve sources")
    # Before storing, so that an approved source is always queued for loading.
    worker = get_worker(request) if body.approve else None
    entry = {"type": body.type, "config": body.config}
    if body.approve:
        _refuse_duplicates(catalog, entry, body.confirm_duplicate)
    try:
        record = catalog.add(
            entry,
            license=body.license,
            proposed_by=active.user.username,
            approved=body.approve,
        )
    except CatalogConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if worker is not None:
        worker.enqueue(record.id)
    return record


def _refuse_duplicates(catalog: SourceCatalog, entry: dict, confirmed: bool) -> None:
    """Answer 409 if another source uses the same location, unless the caller confirmed it."""
    if confirmed:
        return
    try:
        duplicates = catalog.duplicates(entry)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if duplicates:
        raise HTTPException(
            status_code=409, detail={"message": DUPLICATE_SOURCE, "duplicates": duplicates}
        )


class TableHints(BaseModel):
    """Optional settings for analysing a table; missing ones are suggested."""

    model_config = ConfigDict(extra="forbid")

    sheet: str | None = None
    header_row: int | None = Field(default=None, ge=1)
    delimiter: str | None = Field(default=None, min_length=1, max_length=1)
    columns: dict[str, str] | None = None


class PreviewEntry(BaseModel):
    """A complete catalog entry to check (without licence)."""

    model_config = ConfigDict(extra="forbid")

    type: str
    config: dict


class PreviewRequest(BaseModel):
    """Either a location to analyse or a complete entry to check."""

    model_config = ConfigDict(extra="forbid")

    location: str | None = Field(default=None, min_length=1)
    format: Literal["turtle", "json-ld", "xml", "xsd", "xlsx", "csv"] | None = None
    source_id: str | None = None
    prefix: str | None = None
    table: TableHints | None = None
    entry: PreviewEntry | None = None

    @model_validator(mode="after")
    def check_one_way(self) -> "PreviewRequest":
        if (self.location is None) == (self.entry is None):
            raise ValueError("Give either 'location' or 'entry'")
        return self


class PreviewResponse(BaseModel):
    """Suggested or checked entry, facts about the data, sample and warnings."""

    entry: dict
    complete: bool
    facts: dict | None
    concepts: int | None
    examples: list[dict] | None
    warnings: list[str]


RDF_FORMATS = ("turtle", "json-ld", "xml")
MISSING_IDENTIFIER = "Assign the identifier column."
CONFLICTS_UNCHECKED = "Conflicts with existing sources could not be checked"
DUPLICATE_SOURCE = (
    "The source uses the same location as another source. "
    "Send confirm_duplicate=true to continue."
)
# Without host or address, so that the preview cannot be used to probe internal names.
BLOCKED_LOCATION = "The location is not allowed (only public http and https addresses)"


def get_fetcher(request: Request) -> SafeFetcher:
    """Return the fetcher for previews, or answer 503 if it is unavailable."""
    fetcher = getattr(request.app.state, "fetcher", None)
    if fetcher is None:
        raise HTTPException(status_code=503, detail="Fetching is unavailable")
    return fetcher

def optional_catalog(request: Request) -> SourceCatalog | None:
    """The source catalog, or None if it is unavailable (the preview still works)."""
    state = getattr(request.app.state, "catalog", None)
    return state.catalog if state is not None else None


def _conflict_warnings(catalog: SourceCatalog | None, entry: dict) -> list[str]:
    if catalog is None:
        return [CONFLICTS_UNCHECKED]
    return catalog.conflicts(entry) + catalog.duplicates(entry)


@router.post("/preview", response_model=PreviewResponse)
def preview_source(
    body: PreviewRequest,
    active: ActiveSession = Depends(require_user),
    auth: AuthServices = Depends(get_auth),
    fetcher: SafeFetcher = Depends(get_fetcher),
    catalog: SourceCatalog | None = Depends(optional_catalog),
):
    """Analyse a location or check an entry without storing anything.

    Allowed for the same callers as proposing a source. Problems with the
    given location or data are answered with 422.
    """
    if not _is_admin(active) and not auth.settings.user_proposals_enabled():
        raise HTTPException(status_code=403, detail="User proposals are disabled")
    try:
        if body.entry is not None:
            preview = _preview_entry(body.entry.model_dump(), fetcher)
        else:
            preview = _preview_location(body, fetcher)
    except BlockedAddressError as exc:
        raise HTTPException(status_code=422, detail=BLOCKED_LOCATION) from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if preview["complete"]:
        preview["warnings"] += _conflict_warnings(catalog, preview["entry"])
    return preview

def _preview_entry(entry: dict, fetcher: SafeFetcher) -> dict:
    """Load a complete entry from its own locations and sample it; nothing is analysed."""
    sample = sample_entry(entry, fetcher)
    return {"entry": entry, "complete": True, "facts": None, **sample, "warnings": []}


def _preview_location(body: PreviewRequest, fetcher: SafeFetcher) -> dict:
    """Fetch the location once, suggest an entry and sample it from the fetched data."""
    location = raw_github_url(body.location)
    fmt = body.format or format_from_location(location)
    result = fetcher.fetch(location, fmt)
    fmt = fmt or format_from_content_type(result.content_type)
    if fmt is None:
        raise ValueError("The format could not be detected; please give 'format'")
    if fmt in RDF_FORMATS:
        return _preview_rdf(body, location, fmt, result.body, fetcher)
    if fmt == "xsd":
        return _preview_xsd(body, location, result.body, fetcher)
    return _preview_table(body, location, fmt, result.body, fetcher)

def _preview_rdf(
    body: PreviewRequest, location: str, fmt: str, data: bytes, fetcher: SafeFetcher
) -> dict:
    graph = _parse_graph(data, fmt)
    config = suggest_rdf_config(graph, location, fmt, body.source_id, body.prefix)
    facts = describe_rdf(graph, config["namespace"])
    return _with_sample({"type": "rdf", "config": config}, facts, location, data, fetcher)


def _preview_xsd(body: PreviewRequest, location: str, data: bytes, fetcher: SafeFetcher) -> dict:
    config = suggest_xsd_config(data, location, body.source_id, body.prefix)
    facts = describe_xsd(data)
    return _with_sample({"type": "xsd", "config": config}, facts, location, data, fetcher)


def _preview_table(
    body: PreviewRequest, location: str, fmt: str, data: bytes, fetcher: SafeFetcher
) -> dict:
    hints = body.table or TableHints()
    table = read_table(data, fmt, location, hints.sheet, hints.delimiter)
    config = suggest_table_config(
        table,
        location,
        fmt,
        body.source_id,
        body.prefix,
        sheet=hints.sheet,
        header_row=hints.header_row,
        delimiter=hints.delimiter,
        columns=hints.columns,
    )
    entry = {"type": "table", "config": config}
    facts = describe_table(table, config["header_row"])
    if "id" not in config["columns"]:
        return {
            "entry": entry,
            "complete": False,
            "facts": facts,
            "concepts": None,
            "examples": None,
            "warnings": [MISSING_IDENTIFIER],
        }
    return _with_sample(entry, facts, location, data, fetcher)


def _with_sample(
    entry: dict, facts: dict, location: str, data: bytes, fetcher: SafeFetcher
) -> dict:
    """Complete preview: the entry is loaded from the fetched data and sampled."""
    sample = sample_entry(entry, _prefetched(location, data, fetcher))
    return {"entry": entry, "complete": True, "facts": facts, **sample, "warnings": []}


def _parse_graph(data: bytes, fmt: str) -> Graph:
    graph = Graph()
    try:
        graph.parse(data=data, format=fmt)
    except Exception as exc:  # rdflib raises parser-specific errors
        raise ValueError(f"Could not parse the data as {fmt}: {exc}") from exc
    return graph


def _prefetched(location: str, data: bytes, fetcher: SafeFetcher):
    """Fetch function that answers the already fetched location from memory."""

    def fetch(requested: str, fmt: str) -> bytes:
        return data if requested == location else fetcher(requested, fmt)

    return fetch

CATALOG_SOURCES_UNCHECKED = "Catalog sources could not be checked"
DOWNLOADS_UNAVAILABLE = "Download table unavailable"
ABSOLUTE_IRI = ("http://", "https://")


class ContextRequest(BaseModel):
    """Location of a JSON-LD context to analyse."""

    model_config = ConfigDict(extra="forbid")

    location: str = Field(min_length=1)


class ContextNamespace(BaseModel):
    """A namespace of the context with the known locations of its file."""

    namespace: str
    prefix: str | None
    references: int
    hits: list[dict]
    try_preview: bool


class ContextResponse(BaseModel):
    """Namespaces and imported contexts of a JSON-LD context, with warnings."""

    namespaces: list[ContextNamespace]
    imports: list[str]
    warnings: list[str]


@router.post("/context", response_model=ContextResponse)
def analyse_context(
    body: ContextRequest,
    request: Request,
    active: ActiveSession = Depends(require_user),
    auth: AuthServices = Depends(get_auth),
    fetcher: SafeFetcher = Depends(get_fetcher),
    catalog: SourceCatalog | None = Depends(optional_catalog),
):
    """List the namespaces of a JSON-LD context and where their files can be fetched.

    Allowed for the same callers as the preview. Hits come from the sources
    the caller may see, the seed list (admins only) and the download table.
    A namespace without hits can be tried as a location in the preview.
    """
    if not _is_admin(active) and not auth.settings.user_proposals_enabled():
        raise HTTPException(status_code=403, detail="User proposals are disabled")
    try:
        result = fetcher.fetch(raw_github_url(body.location), "json-ld")
        context = describe_context(result.body)
    except BlockedAddressError as exc:
        raise HTTPException(status_code=422, detail=BLOCKED_LOCATION) from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    warnings = []
    records = []
    if catalog is None:
        warnings.append(CATALOG_SOURCES_UNCHECKED)
    else:
        visible = (_visible(record, active) for record in catalog.list_sources())
        records = [record for record in visible if record is not None]
    table = getattr(request.app.state, "downloads", None)
    if table is None:
        warnings.append(DOWNLOADS_UNAVAILABLE)
        table = []
    seeds = getattr(request.app.state, "seeds", None) if _is_admin(active) else None

    namespaces = []
    for row in context["namespaces"]:
        hits = find_locations(row["namespace"], table, records, seeds or [])
        try_preview = not hits and row["namespace"].startswith(ABSOLUTE_IRI)
        namespaces.append({**row, "hits": hits, "try_preview": try_preview})
    return {"namespaces": namespaces, "imports": context["imports"], "warnings": warnings}


VISIBLE_LOADS = 10


class LoadInfo(BaseModel):
    """One load attempt of a source."""

    started_at: datetime
    finished_at: datetime | None
    outcome: str | None
    message: str | None
    from_cache: bool


class SourceWithLoads(SourceDetails):
    """A catalog source with its latest load attempts (admins only, otherwise null)."""

    loads: list[LoadInfo] | None = None


def _is_admin(active: ActiveSession | None) -> bool:
    return active is not None and active.user.role == "admin"


def _visible(record: SourceRecord, active: ActiveSession | None) -> SourceRecord | None:
    """The record as the caller may see it, or None if it is hidden from the caller.

    Admins see everything. Others see active sources and, if logged in, their
    own proposals. Reasons may contain host names or paths, so others only see
    the reason an admin gave when rejecting their own proposal.
    """
    if _is_admin(active):
        return record
    own = active is not None and record.proposed_by == active.user.username
    if record.status != "active" and not own:
        return None
    reason = record.status_reason if own and record.status == "rejected" else None
    return replace(record, status_reason=reason, proposed_by=record.proposed_by if own else None)


@router.get("", response_model=list[SourceDetails])
def list_sources(
    active: ActiveSession | None = Depends(optional_session),
    catalog: SourceCatalog = Depends(get_catalog),
):
    """List the catalog sources the caller may see (rules in _visible)."""
    visible = (_visible(record, active) for record in catalog.list_sources())
    return [record for record in visible if record is not None]


@router.get("/{source_id}", response_model=SourceWithLoads)
def get_source(
    source_id: str,
    active: ActiveSession | None = Depends(optional_session),
    catalog: SourceCatalog = Depends(get_catalog),
):
    """Show one catalog source; hidden sources answer 404 like unknown ones."""
    record = catalog.get(source_id)
    visible = _visible(record, active) if record is not None else None
    if visible is None:
        raise HTTPException(status_code=404, detail=f"Unknown source ID: {source_id}")
    if not _is_admin(active):
        return asdict(visible)
    loads = catalog.list_loads(source_id)[:VISIBLE_LOADS]
    return {**asdict(visible), "loads": [asdict(load) for load in loads]}


NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ApproveRequest(BaseModel):
    """The license the admin confirms when approving a source."""

    model_config = ConfigDict(extra="forbid")

    license: License
    confirm_duplicate: StrictBool = False


def get_worker(request: Request) -> SourceWorker:
    """Return the source worker, or answer 503 if it is unavailable."""
    worker = getattr(request.app.state, "worker", None)
    if worker is None:
        raise HTTPException(status_code=503, detail="Source worker is unavailable")
    return worker


@router.post("/{source_id}/approve", status_code=202, response_model=SourceDetails)
def approve_source(
    source_id: str,
    body: ApproveRequest,
    _admin: ActiveSession = Depends(require_admin),
    catalog: SourceCatalog = Depends(get_catalog),
    worker: SourceWorker = Depends(get_worker),
):
    """Approve a source with the confirmed license and queue it for loading.

    If another source uses the same location, the admin has to confirm it
    with confirm_duplicate=true.
    """
    existing = catalog.get(source_id)
    if existing is None:
        raise HTTPException(status_code=404, detail=f"Unknown source ID: {source_id}")
    _refuse_duplicates(
        catalog, {"type": existing.type, "config": existing.config}, body.confirm_duplicate
    )
    try:
        record = catalog.approve(source_id, body.license)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    worker.enqueue(source_id)
    return record


class RejectRequest(BaseModel):
    """The reason the admin gives when rejecting a source."""

    model_config = ConfigDict(extra="forbid")

    reason: NonEmptyText


@router.post("/{source_id}/reject", response_model=SourceDetails)
def reject_source(
    source_id: str,
    body: RejectRequest,
    _admin: ActiveSession = Depends(require_admin),
    catalog: SourceCatalog = Depends(get_catalog),
):
    """Reject a proposed source with a reason."""
    if catalog.get(source_id) is None:
        raise HTTPException(status_code=404, detail=f"Unknown source ID: {source_id}")
    try:
        return catalog.set_status(source_id, "rejected", body.reason)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{source_id}/reload", status_code=202, response_model=SourceDetails)
def reload_source(
    source_id: str,
    _admin: ActiveSession = Depends(require_admin),
    catalog: SourceCatalog = Depends(get_catalog),
    worker: SourceWorker = Depends(get_worker),
):
    """Queue a source to be fetched again from the network instead of the cache."""
    record = catalog.get(source_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Unknown source ID: {source_id}")
    if record.status not in LOADABLE_STATUSES:
        raise HTTPException(
            status_code=409,
            detail=f"Source '{source_id}' cannot be loaded in status {record.status}",
        )
    try:
        worker.enqueue(source_id, refresh=True)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return record


@router.post("/{source_id}/disable", response_model=SourceDetails)
def disable_source(
    source_id: str,
    _admin: ActiveSession = Depends(require_admin),
    catalog: SourceCatalog = Depends(get_catalog),
    worker: SourceWorker = Depends(get_worker),
):
    """Disable a source and remove it from the registry; approve enables it again."""
    if catalog.get(source_id) is None:
        raise HTTPException(status_code=404, detail=f"Unknown source ID: {source_id}")
    try:
        record = catalog.set_status(source_id, "disabled")
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    worker.remove(source_id)
    return record


@router.delete("/{source_id}", status_code=204)
def delete_source(
    source_id: str,
    _admin: ActiveSession = Depends(require_admin),
    catalog: SourceCatalog = Depends(get_catalog),
    worker: SourceWorker = Depends(get_worker),
) -> None:
    """Delete a disabled or rejected source with its load attempts and cached files.

    The files are removed first: if that fails, the source is kept, so that a
    source added later with the same ID never gets old data.
    """
    record = catalog.get(source_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Unknown source ID: {source_id}")
    if record.status not in DELETABLE_STATUSES:
        raise HTTPException(
            status_code=409,
            detail=f"Source '{source_id}' cannot be deleted in status {record.status}",
        )
    try:
        worker.forget(source_id)
    except OSError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Cached files of source '{source_id}' could not be removed; the source was not deleted",
        ) from exc
    try:
        catalog.delete(source_id)
    except ValueError as exc:  # changed by another request in the meantime
        raise HTTPException(status_code=409, detail=str(exc)) from exc


seed_router = APIRouter(prefix="/seed-sources", tags=["Sources"])


class SeedInfo(BaseModel):
    """A source shipped with the hub, and whether it is already in the catalog."""

    id: str
    description: str
    license: str
    entry: dict
    in_catalog: bool


class ActivateRequest(BaseModel):
    """Activating a seed source confirms the license given in the seed file."""

    model_config = ConfigDict(extra="forbid")

    license_confirmed: Literal[True]
    confirm_duplicate: StrictBool = False


def get_seeds(request: Request) -> list[SeedSource]:
    """Return the seed list, or answer 503 if it is unavailable."""
    seeds = getattr(request.app.state, "seeds", None)
    if seeds is None:
        raise HTTPException(status_code=503, detail="Seed list is unavailable")
    return seeds


@seed_router.get("", response_model=list[SeedInfo])
def list_seed_sources(
    _admin: ActiveSession = Depends(require_admin),
    catalog: SourceCatalog = Depends(get_catalog),
    seeds: list[SeedSource] = Depends(get_seeds),
):
    """List the sources shipped with the hub (admins only)."""
    in_catalog = {record.id for record in catalog.list_sources()}
    return [{**seed.model_dump(), "in_catalog": seed.id in in_catalog} for seed in seeds]


@seed_router.post("/{seed_id}/activate", status_code=202, response_model=SourceDetails)
def activate_seed_source(
    seed_id: str,
    body: ActivateRequest,
    _admin: ActiveSession = Depends(require_admin),
    catalog: SourceCatalog = Depends(get_catalog),
    worker: SourceWorker = Depends(get_worker),
    seeds: list[SeedSource] = Depends(get_seeds),
):
    """Copy a seed source into the catalog as approved and queue it for loading.

    If another source uses the same location, the admin has to confirm it
    with confirm_duplicate=true.
    """
    seed = next((seed for seed in seeds if seed.id == seed_id), None)
    if seed is None:
        raise HTTPException(status_code=404, detail=f"Unknown seed source: {seed_id}")
    _refuse_duplicates(catalog, seed.entry, body.confirm_duplicate)
    try:
        record = activate_seed(catalog, seeds, seed_id, license_confirmed=body.license_confirmed)
    except CatalogConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    worker.enqueue(seed_id)
    return record
