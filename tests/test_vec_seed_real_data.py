"""The VEC seed source with real data.

Runs only with real data: SEMANTIC_HUB_TEST_SOURCES_DIR must point to a folder
with vec-2.2.0-ontology.ttl. Until December 2026 the hub had a built-in VEC
source; the seed source was compared with it for every class before it was
removed. Empty rdfs:comment literals were the only difference: the built-in
source returned "", the seed source returns the real comment or None.
"""

import os
from pathlib import Path

import pytest

from app.catalog.seed import DEFAULT_SEED_PATH, load_seed
from app.sources.generic.factory import create_source

SOURCES_DIR = os.environ.get("SEMANTIC_HUB_TEST_SOURCES_DIR")
VEC_FILE = Path(SOURCES_DIR) / "vec-2.2.0-ontology.ttl" if SOURCES_DIR else None

pytestmark = pytest.mark.skipif(
    VEC_FILE is None or not VEC_FILE.is_file(),
    reason="needs vec-2.2.0-ontology.ttl in SEMANTIC_HUB_TEST_SOURCES_DIR",
)


@pytest.fixture(scope="module")
def source():
    seed = {seed.id: seed for seed in load_seed(DEFAULT_SEED_PATH)}["vec"]
    return create_source(seed.entry, lambda location, fmt: VEC_FILE.read_bytes())


def test_resolves_the_part_version_with_inherited_properties(source):
    concept = source.resolve("vec:PartVersion")
    assert concept.source == "vec"
    assert concept.name == "PartVersion"
    assert concept.data_type is None
    assert len(concept.properties) == 21
    assert concept.properties[0].semantic_id == "vec:extendableElementCustomProperty"


def test_empty_comments_are_no_descriptions(source):
    assert source.resolve("vec:GrommetType").description is None


def test_suggests_the_part_version(source):
    assert "vec:PartVersion" in source.suggest("part")