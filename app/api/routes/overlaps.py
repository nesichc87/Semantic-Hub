"""Overlap report between sources (in development)."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict

from app.api.routes.sources import BLOCKED_LOCATION, PreviewEntry, _is_admin, get_fetcher
from app.auth.dependencies import AuthServices, get_auth, require_admin, require_user
from app.auth.sessions import ActiveSession
from app.fetch.safe_fetcher import BlockedAddressError, SafeFetcher
from app.registry.overlaps import overlap_report
from app.registry.registry import SemanticRegistry
from app.sources.generic.factory import create_source


router = APIRouter(prefix="/overlaps", tags=["Overlaps"])


class ConfirmedPair(BaseModel):
    source_a: str
    a: str
    source_b: str
    b: str


class CandidatePair(BaseModel):
    name: str
    source_a: str
    a: str
    source_b: str
    b: str


class ExternalNamespace(BaseModel):
    namespace: str
    references: int


class SkippedSource(BaseModel):
    source: str
    reason: str


class OverlapReport(BaseModel):
    confirmed: list[ConfirmedPair]
    external: list[ExternalNamespace]
    candidates: list[CandidatePair]
    skipped: list[SkippedSource]


class OverlapRequest(BaseModel):
    """A complete catalog entry to compare with the registered sources."""

    model_config = ConfigDict(extra="forbid")

    entry: PreviewEntry

def get_registry(request: Request) -> SemanticRegistry:
    return request.app.state.registry


@router.get("", response_model=OverlapReport)
def get_overlaps(
    _admin: ActiveSession = Depends(require_admin),
    registry: SemanticRegistry = Depends(get_registry),
):
    """Overlap report over all registered sources (admin only).

    Built-in sources are listed as skipped until they become catalog sources.
    """
    return overlap_report(registry.sources())


@router.post("", response_model=OverlapReport)
def check_overlaps(
    body: OverlapRequest,
    active: ActiveSession = Depends(require_user),
    auth: AuthServices = Depends(get_auth),
    fetcher: SafeFetcher = Depends(get_fetcher),
    registry: SemanticRegistry = Depends(get_registry),
):
    """Overlaps of a source that is not registered with the registered sources.

    Allowed for the same callers as the preview. The candidate is loaded
    first, so that problems with its location or data are answered with 422.
    A registered source with the same ID is not compared.
    """
    if not _is_admin(active) and not auth.settings.user_proposals_enabled():
        raise HTTPException(status_code=403, detail="User proposals are disabled")
    entry = body.entry.model_dump()
    try:
        candidate = create_source(entry, fetcher)
        candidate.names()
    except BlockedAddressError as exc:
        raise HTTPException(status_code=422, detail=BLOCKED_LOCATION) from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    candidate_id = entry["config"]["id"]
    sources = [(source_id, source) for source_id, source in registry.sources() if source_id != candidate_id]
    return overlap_report(sources, candidate=(candidate_id, candidate))