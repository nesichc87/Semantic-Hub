"""Endpoints of the admin settings (in development)."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, StrictBool

from app.auth.dependencies import AuthServices, get_auth, require_admin, require_user
from app.auth.sessions import ActiveSession
from app.auth.settings import DEFAULTS


router = APIRouter(prefix="/settings", tags=["Settings"])


class Settings(BaseModel):
    """All settings with their current values."""

    user_proposals_enabled: bool


class SettingsUpdate(BaseModel):
    """Settings to change; fields that are left out keep their value."""

    model_config = ConfigDict(extra="forbid")

    user_proposals_enabled: StrictBool | None = None


def _current(auth: AuthServices) -> dict:
    return {key: auth.settings.get(key) for key in DEFAULTS}


@router.get("", response_model=Settings)
def read_settings(
    _user: ActiveSession = Depends(require_user),
    auth: AuthServices = Depends(get_auth),
):
    """Show all settings to logged-in users, e.g. whether proposing sources is enabled."""
    return _current(auth)


@router.patch("", response_model=Settings)
def update_settings(
    body: SettingsUpdate,
    _admin: ActiveSession = Depends(require_admin),
    auth: AuthServices = Depends(get_auth),
):
    """Change settings (admins only)."""
    for key, value in body.model_dump(exclude_none=True).items():
        auth.settings.set(key, value)
    return _current(auth)