"""The QUDT seed source with real data.

Runs only with real data: SEMANTIC_HUB_TEST_SOURCES_DIR must point to a folder
with qudt-unit.ttl; the overlap test also needs si-units.ttl. Until December
2026 the hub had a built-in QUDT source; the seed source was compared with it
for every unit before it was removed.
"""

import os
from pathlib import Path

import pytest

from app.catalog.seed import DEFAULT_SEED_PATH, load_seed
from app.models.semantic import SemanticUnit
from app.registry.overlaps import overlap_report
from app.sources.generic.factory import create_source

SOURCES_DIR = os.environ.get("SEMANTIC_HUB_TEST_SOURCES_DIR")
QUDT_FILE = Path(SOURCES_DIR) / "qudt-unit.ttl" if SOURCES_DIR else None
SI_FILE = Path(SOURCES_DIR) / "si-units.ttl" if SOURCES_DIR else None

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


def test_links_the_ampere_to_the_si_reference_point(source):
    targets = source.equivalents().get("qudt:unit:A", set())
    assert "https://si-digital-framework.org/SI/units/ampere" in targets


@pytest.mark.skipif(
    SI_FILE is None or not SI_FILE.is_file(),
    reason="needs si-units.ttl in SEMANTIC_HUB_TEST_SOURCES_DIR",
)
def test_confirms_the_ampere_of_the_si_reference_point(source):
    seed = {seed.id: seed for seed in load_seed(DEFAULT_SEED_PATH)}["si"]
    data = SI_FILE.read_bytes()
    si = create_source(seed.entry, lambda location, fmt: data)
    report = overlap_report([("qudt", source), ("si", si)])
    assert {
        "source_a": "qudt",
        "a": "qudt:unit:A",
        "source_b": "si",
        "b": "si:ampere",
    } in report["confirmed"]



def test_resolves_the_si_link_of_the_ampere(source):
    concept = source.resolve("qudt:unit:A")
    assert "https://si-digital-framework.org/SI/units/ampere" in concept.equivalents


def test_resolves_the_unit_values_of_the_ampere(source):
    assert source.resolve("qudt:unit:A").unit == SemanticUnit(
        symbol="A",
        quantity_kind=None,
        specific_unit_id="0112/2///62720#UAA101",
        classification_system="IEC CDD",
    )