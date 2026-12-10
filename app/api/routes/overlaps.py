"""Overlap report between sources (in development)."""

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.auth.dependencies import require_admin
from app.auth.sessions import ActiveSession
from app.registry.overlaps import overlap_report
from app.registry.registry import SemanticRegistry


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