"""Endpoints of the source catalog (in development)."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict

from app.auth.dependencies import require_admin
from app.auth.sessions import ActiveSession
from app.catalog.repository import CatalogConflictError, SourceCatalog


router = APIRouter(prefix="/sources", tags=["Sources"])


class SourceCreate(BaseModel):
    """A catalog entry in the same format as the catalog and the seed file."""

    model_config = ConfigDict(extra="forbid")

    type: str
    config: dict
    license: str | None = None


class SourceDetails(BaseModel):
    """A catalog source as returned to an admin."""

    id: str
    type: str
    config: dict
    prefixes: list[str]
    status: str
    status_reason: str | None
    license: str | None
    created_at: datetime
    updated_at: datetime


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
    _admin: ActiveSession = Depends(require_admin),
    catalog: SourceCatalog = Depends(get_catalog),
):
    """Add a source to the catalog as proposed; it is loaded only after approval."""
    entry = {"type": body.type, "config": body.config}
    try:
        return catalog.add(entry, license=body.license)
    except CatalogConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc