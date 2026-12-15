"""The KBL seed source with real data.

Runs only with real data: SEMANTIC_HUB_TEST_SOURCES_DIR must point to a folder
with kbl2.5-sr1.xsd. Until December 2026 the hub had a built-in KBL source; the
seed source was compared with it for every type before it was removed, without
any difference.
"""

import os
from pathlib import Path

import pytest

from app.catalog.seed import DEFAULT_SEED_PATH, load_seed
from app.sources.generic.factory import create_source

SOURCES_DIR = os.environ.get("SEMANTIC_HUB_TEST_SOURCES_DIR")
KBL_FILE = Path(SOURCES_DIR) / "kbl2.5-sr1.xsd" if SOURCES_DIR else None

pytestmark = pytest.mark.skipif(
    KBL_FILE is None or not KBL_FILE.is_file(),
    reason="needs kbl2.5-sr1.xsd in SEMANTIC_HUB_TEST_SOURCES_DIR",
)


@pytest.fixture(scope="module")
def source():
    seed = {seed.id: seed for seed in load_seed(DEFAULT_SEED_PATH)}["kbl"]
    return create_source(seed.entry, lambda location, fmt: KBL_FILE.read_bytes())


def test_resolves_the_component_with_inherited_properties(source):
    concept = source.resolve("kbl:Component")
    assert concept.source == "kbl"
    assert concept.name == "Component"
    assert concept.description is None
    assert concept.data_type is None
    assert len(concept.properties) == 16


def test_resolves_a_simple_type_with_its_base_type(source):
    concept = source.resolve("kbl:SI_unit_name")
    assert concept.data_type == "xs:string"
    assert concept.properties == []


def test_reference_hints_are_no_descriptions(source):
    properties = source.resolve("kbl:Accessory_occurrence").properties
    assert properties
    assert all(prop.description is None for prop in properties)


def test_suggests_the_component(source):
    assert "kbl:Component" in source.suggest("component")