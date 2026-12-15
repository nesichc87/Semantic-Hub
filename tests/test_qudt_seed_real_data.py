"""The QUDT seed source with real data.

Runs only with real data: SEMANTIC_HUB_TEST_SOURCES_DIR must point to a folder
with qudt-unit.ttl. Until December 2026 the hub had a built-in QUDT source; the
seed source was compared with it for every unit before it was removed.
"""

import os
from pathlib import Path

import pytest

from app.catalog.seed import DEFAULT_SEED_PATH, load_seed
from app.sources.generic.factory import create_source

SOURCES_DIR = os.environ.get("SEMANTIC_HUB_TEST_SOURCES_DIR")
QUDT_FILE = Path(SOURCES_DIR) / "qudt-unit.ttl" if SOURCES_DIR else None

pytestmark = pytest.mark.skipif(
    QUDT_FILE is None or not QUDT_FILE.is_file(),
    reason="needs qudt-unit.ttl in SEMANTIC_HUB_TEST_SOURCES_DIR",
)


@pytest.fixture(scope="module")
def source():
    seed = {seed.id: seed for seed in load_seed(DEFAULT_SEED_PATH)}["qudt"]
    data = QUDT_FILE.read_bytes()
    return create_source(seed.entry, lambda location, fmt: data)


def test_resolves_the_metre(source):
    concept = source.resolve("qudt:unit:M")
    assert concept.source == "qudt"
    assert concept.name == "Metre"
    assert concept.description.startswith("The metric and SI base unit of distance.")
    assert concept.properties == []
    assert concept.data_type is None


def test_suggests_the_metre(source):
    assert "qudt:unit:M" in source.suggest("metre")