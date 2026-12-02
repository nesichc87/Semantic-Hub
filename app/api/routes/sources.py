"""Endpoints of the source catalog (in development)."""

from dataclasses import asdict, replace
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.auth.dependencies import (
    AuthServices,
    get_auth,
    optional_session,
    require_admin,
    require_user,
)
from app.auth.sessions import ActiveSession
from app.catalog.repository import CatalogConflictError, SourceCatalog, SourceRecord
from app.catalog.seed import SeedSource, activate_seed
from app.catalog.worker import LOADABLE_STATUSES, SourceWorker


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
    active: ActiveSession = Depends(require_user),
    auth: AuthServices = Depends(get_auth),
    catalog: SourceCatalog = Depends(get_catalog),
):
    """Propose a source: admins always, users only while user proposals are enabled.

    The source is loaded only after an admin approved it.
    """
    if not _is_admin(active) and not auth.settings.user_proposals_enabled():
        raise HTTPException(status_code=403, detail="User proposals are disabled")
    entry = {"type": body.type, "config": body.config}
    try:
        return catalog.add(entry, license=body.license, proposed_by=active.user.username)
    except CatalogConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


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
    """Approve a source with the confirmed license and queue it for loading."""
    if catalog.get(source_id) is None:
        raise HTTPException(status_code=404, detail=f"Unknown source ID: {source_id}")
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
    """Copy a seed source into the catalog as approved and queue it for loading."""
    if not any(seed.id == seed_id for seed in seeds):
        raise HTTPException(status_code=404, detail=f"Unknown seed source: {seed_id}")
    try:
        record = activate_seed(catalog, seeds, seed_id, license_confirmed=body.license_confirmed)
    except CatalogConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    worker.enqueue(seed_id)
    return record
