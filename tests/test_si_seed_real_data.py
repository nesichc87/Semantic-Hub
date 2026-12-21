"""The SI seed source with real data.

Runs only with real data: SEMANTIC_HUB_TEST_SOURCES_DIR must point to a folder
with si-units.ttl, the Turtle file of https://si-digital-framework.org/SI/units
(SI Reference Point 1.0.0).
"""

import os
from pathlib import Path

import pytest

from app.catalog.seed import DEFAULT_SEED_PATH, load_seed
from app.models.semantic import SemanticUnit
from app.sources.generic.factory import create_source

SOURCES_DIR = os.environ.get("SEMANTIC_HUB_TEST_SOURCES_DIR")
SI_FILE = Path(SOURCES_DIR) / "si-units.ttl" if SOURCES_DIR else None

pytestmark = pytest.mark.skipif(
    SI_FILE is None or not SI_FILE.is_file(),
    reason="needs si-units.ttl in SEMANTIC_HUB_TEST_SOURCES_DIR",
)


@pytest.fixture(scope="module")
def source():
    seed = {seed.id: seed for seed in load_seed(DEFAULT_SEED_PATH)}["si"]
    data = SI_FILE.read_bytes()
    return create_source(seed.entry, lambda location, fmt: data)


def test_has_the_31_si_units_and_the_14_non_si_units(source):
    assert len(source.names()) == 45


def test_resolves_the_metre(source):
    concept = source.resolve("si:metre")
    assert concept.source == "si"
    assert concept.name == "metre"
    assert concept.description is None
    assert concept.properties == []
    assert concept.data_type is None


def test_resolves_a_unit_accepted_for_use_with_the_si(source):
    assert source.resolve("si:astronomicalunit").name == "astronomical unit"


def test_suggests_the_metre(source):
    assert "si:metre" in source.suggest("metre")


def test_resolves_the_unit_values_of_the_ampere(source):
    assert source.resolve("si:ampere").unit == SemanticUnit(
        symbol="A",
        quantity_kind="https://si-digital-framework.org/quantities/ELCU",
    )