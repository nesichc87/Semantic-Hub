"""Download table: where the file for a namespace can be fetched.

A namespace is often not the location of a downloadable file. The table
maps a namespace to a location, an optional format and an optional license
note. The note is only shown, never taken over. The file is only read.
"""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.catalog.repository import SourceRecord
from app.catalog.seed import SeedSource


DEFAULT_DOWNLOADS_PATH = Path(__file__).parent / "downloads.json"


class DownloadEntry(BaseModel):
    """One namespace with the location of its file."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    namespace: str = Field(min_length=1)
    name: str = Field(min_length=1)
    location: str = Field(min_length=1)
    format: Literal["turtle", "json-ld", "xml", "xsd", "xlsx", "csv"] | None = None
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


def find_locations(
    namespace: str,
    table: Sequence[DownloadEntry],
    records: Sequence[SourceRecord],
    seeds: Sequence[SeedSource],
) -> list[dict]:
    """Where the file for a namespace can be fetched, compared exactly.

    Hits come from catalog records, then seed sources, then the download
    table. Only RDF configurations carry a namespace. The caller passes only
    the records and seeds the user may see.
    """
    hits = []
    for record in records:
        if _rdf_namespace(record.type, record.config) == namespace:
            hits.append(_config_hit("catalog", record.id, record.status, record.config, record.license))
    for seed in seeds:
        config = seed.entry.get("config")
        if _rdf_namespace(seed.entry.get("type"), config) == namespace:
            hits.append(_config_hit("seed", seed.id, None, config, seed.license))
    for entry in table:
        if entry.namespace == namespace:
            hits.append({
                "origin": "table",
                "source_id": None,
                "status": None,
                "locations": [entry.location],
                "format": entry.format,
                "license": entry.license_note,
            })
    return hits


def _rdf_namespace(source_type, config) -> str | None:
    if source_type != "rdf" or not isinstance(config, dict):
        return None
    return config.get("namespace")


def _config_hit(origin, source_id, status, config, license) -> dict:
    return {
        "origin": origin,
        "source_id": source_id,
        "status": status,
        "locations": list(config.get("locations", [])),
        "format": config.get("format"),
        "license": license,
    }