import json

import pytest

from app.catalog.downloads import DEFAULT_DOWNLOADS_PATH, load_downloads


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
    assert load_downloads(DEFAULT_DOWNLOADS_PATH) == []


@pytest.mark.parametrize(
    "data",
    [
        {"entries": []},
        [{**MINIMAL, "url": "https://example.org/other.ttl"}],
        [{key: value for key, value in MINIMAL.items() if key != "location"}],
        [{**MINIMAL, "name": ""}],
        [MINIMAL, {**MINIMAL, "name": "Same namespace"}],
    ],
    ids=["not-a-list", "unknown-field", "missing-location", "empty-name", "duplicate-namespace"],
)
def test_load_downloads_rejects_invalid_file(tmp_path, data):
    with pytest.raises(ValueError):
        load_downloads(write(tmp_path, data))


def test_load_downloads_rejects_invalid_json(tmp_path):
    path = tmp_path / "downloads.json"
    path.write_text("[", encoding="utf-8")

    with pytest.raises(ValueError):
        load_downloads(str(path))