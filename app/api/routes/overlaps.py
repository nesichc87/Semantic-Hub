"""Overlap report between sources (in development)."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, model_validator

from app.api.routes.sources import BLOCKED_LOCATION, PreviewEntry, _is_admin, get_catalog, get_fetcher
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
    """Either a source ID or a complete entry to compare with the registered sources."""

    model_config = ConfigDict(extra="forbid")

    source_id: str | None = None
    entry: PreviewEntry | None = None

    @model_validator(mode="after")
    def check_one_way(self) -> "OverlapRequest":
        if (self.source_id is None) == (self.entry is None):
            raise ValueError("Give either 'source_id' or 'entry'")
        return self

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
    request: Request,
    active: ActiveSession = Depends(require_user),
    auth: AuthServices = Depends(get_auth),
    fetcher: SafeFetcher = Depends(get_fetcher),
    registry: SemanticRegistry = Depends(get_registry),
):
    """Overlaps of one source with the other registered sources.

    By source ID (admin only): a registered source is compared as it is,
    otherwise the catalog entry is loaded. By entry: allowed for the same
    callers as the preview. A candidate that has to be loaded is loaded
    first, so that problems with its location or data are answered with 422.
    A registered source with the same ID is not compared.
    """
    if body.source_id is not None:
        if not _is_admin(active):
            raise HTTPException(status_code=403, detail="Only admins can check sources by ID")
        candidate_id = body.source_id
        candidate = dict(registry.sources()).get(candidate_id)
        if candidate is None:
            record = get_catalog(request).get(candidate_id)
            if record is None:
                raise HTTPException(status_code=404, detail=f"Unknown source ID: {candidate_id}")
            candidate = _load_candidate({"type": record.type, "config": record.config}, fetcher)
    else:
        if not _is_admin(active) and not auth.settings.user_proposals_enabled():
            raise HTTPException(status_code=403, detail="User proposals are disabled")
        entry = body.entry.model_dump()
        candidate = _load_candidate(entry, fetcher)
        candidate_id = entry["config"]["id"]
    sources = [(source_id, source) for source_id, source in registry.sources() if source_id != candidate_id]
    return overlap_report(sources, candidate=(candidate_id, candidate))


def _load_candidate(entry: dict, fetcher: SafeFetcher):
    """Build a source from a catalog entry and load it; answer problems with 422."""
    try:
        source = create_source(entry, fetcher)
        source.names()
    except BlockedAddressError as exc:
        raise HTTPException(status_code=422, detail=BLOCKED_LOCATION) from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return source