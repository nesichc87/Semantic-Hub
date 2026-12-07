"""Download table: where the file for a namespace can be fetched.

A namespace is often not the location of a downloadable file. The table
maps a namespace to a location, an optional format and an optional license
note. The note is only shown, never taken over. The file is only read.
"""

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError


DEFAULT_DOWNLOADS_PATH = Path(__file__).parent / "downloads.json"


class DownloadEntry(BaseModel):
    """One namespace with the location of its file."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    namespace: str = Field(min_length=1)
    name: str = Field(min_length=1)
    location: str = Field(min_length=1)
    format: str | None = None
    license_note: str | None = None


def load_downloads(path: Path | str) -> list[DownloadEntry]:
    """Read and check the download table; raises ValueError if it is invalid."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"Download table must contain a list: {path}")
    try:
        entries = [DownloadEntry.model_validate(item) for item in data]
    except ValidationError as exc:
        raise ValueError(f"Invalid download table {path}: {exc}") from exc

    seen: set[str] = set()
    for entry in entries:
        if entry.namespace in seen:
            raise ValueError(f"Duplicate namespace in download table: {entry.namespace}")
        seen.add(entry.namespace)
    return entries