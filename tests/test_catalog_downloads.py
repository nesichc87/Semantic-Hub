import json
from datetime import datetime, timezone

import pytest

from app.catalog.downloads import (
    DEFAULT_DOWNLOADS_PATH,
    DownloadEntry,
    find_locations,
    load_downloads,
)
from app.catalog.repository import SourceRecord
from app.catalog.seed import SeedSource


QUDT = {
    "namespace": "http://qudt.org/vocab/unit/",
    "name": "QUDT units",
    "location": "https://qudt.org/vocab/unit/",
    "format": "turtle",
    "license_note": "CC BY 4.0",
}
MINIMAL = {
    "namespace": "https://example.org/vocab/",
    "name": "Example vocabulary",
    "location": "https://example.org/files/vocab.ttl",
}


def write(tmp_path, data) -> str:
    path = tmp_path / "downloads.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def test_load_downloads_reads_entries(tmp_path):
    entries = load_downloads(write(tmp_path, [QUDT, MINIMAL]))

    assert [entry.model_dump() for entry in entries] == [
        QUDT,
        {**MINIMAL, "format": None, "license_note": None},
    ]


def test_shipped_downloads_file_is_valid():
    assert load_downloads(DEFAULT_DOWNLOADS_PATH) == [
        DownloadEntry(
            namespace="https://schema.org/",
            name="schema.org",
            location="https://schema.org/version/latest/schemaorg-current-https.ttl",
            format="turtle",
            license_note="CC BY-SA 3.0 (schema.org terms and conditions)",
        ),
    ]


@pytest.mark.parametrize(
    "data",
    [
        {"entries": []},
        [{**MINIMAL, "url": "https://example.org/other.ttl"}],
        [{key: value for key, value in MINIMAL.items() if key != "location"}],
        [{**MINIMAL, "name": ""}],
        [{**MINIMAL, "format": "ttl"}],
        [MINIMAL, {**MINIMAL, "name": "Same namespace"}],
    ],
    ids=[
        "not-a-list",
        "unknown-field",
        "missing-location",
        "empty-name",
        "unknown-format",
        "duplicate-namespace",
    ],
)
def test_load_downloads_rejects_invalid_file(tmp_path, data):
    with pytest.raises(ValueError):
        load_downloads(write(tmp_path, data))


def test_load_downloads_rejects_invalid_json(tmp_path):
    path = tmp_path / "downloads.json"
    path.write_text("[", encoding="utf-8")

    with pytest.raises(ValueError):
        load_downloads(str(path))


def record(source_id, status="active", source_type="rdf", config=None):
    now = datetime(2026, 12, 7, tzinfo=timezone.utc)
    return SourceRecord(
        id=source_id,
        type=source_type,
        config=config if config is not None else rdf_config(source_id),
        prefixes=[f"{source_id}:"],
        status=status,
        status_reason=None,
        license="CC BY 4.0",
        created_at=now,
        updated_at=now,
    )


def rdf_config(source_id, namespace="https://example.org/vocab/"):
    return {
        "id": source_id,
        "prefix": f"{source_id}:",
        "namespace": namespace,
        "locations": [f"https://example.org/files/{source_id}.ttl"],
        "format": "turtle",
    }


def test_find_locations_collects_catalog_seed_and_table_hits():
    table = [DownloadEntry.model_validate(MINIMAL)]
    records = [
        record("vocab", status="disabled"),
        record("other", config=rdf_config("other", "https://other.org/")),
    ]
    seeds = [
        SeedSource(
            id="seeded",
            description="Seed",
            license="MIT",
            entry={"type": "rdf", "config": rdf_config("seeded")},
        ),
    ]

    assert find_locations("https://example.org/vocab/", table, records, seeds) == [
        {
            "origin": "catalog",
            "source_id": "vocab",
            "status": "disabled",
            "locations": ["https://example.org/files/vocab.ttl"],
            "format": "turtle",
            "license": "CC BY 4.0",
        },
        {
            "origin": "seed",
            "source_id": "seeded",
            "status": None,
            "locations": ["https://example.org/files/seeded.ttl"],
            "format": "turtle",
            "license": "MIT",
        },
        {
            "origin": "table",
            "source_id": None,
            "status": None,
            "locations": ["https://example.org/files/vocab.ttl"],
            "format": None,
            "license": None,
        },
    ]


@pytest.mark.parametrize(
    "namespace",
    ["http://example.org/vocab/", "https://example.org/vocab", "https://example.org/vocab#"],
)
def test_find_locations_compares_namespaces_exactly(namespace):
    table = [DownloadEntry.model_validate(MINIMAL)]

    assert find_locations(namespace, table, [record("vocab")], []) == []


def test_find_locations_skips_sources_without_namespace():
    xsd = record(
        "schema",
        source_type="xsd",
        config={"id": "schema", "prefix": "s:", "location": "https://example.org/s.xsd"},
    )

    assert find_locations("https://example.org/vocab/", [], [xsd], []) == []