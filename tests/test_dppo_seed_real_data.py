"""The DPPO seed source with real data.

Runs only with real data: SEMANTIC_HUB_TEST_SOURCES_DIR must point to a folder
with the five DPPO modules (dpp-odp.ttl, dpp-core.ttl, ...). Until December 2026
the hub had a built-in DPPO source; the seed source was compared with it for
every class before it was removed.
"""

import os
from pathlib import Path

import pytest

from app.catalog.seed import DEFAULT_SEED_PATH, load_seed
from app.sources.generic.factory import create_source

MODULES = ("dpp-odp", "dpp-core", "dpp-info", "dpp-comp", "dpp-prov")
SOURCES_DIR = os.environ.get("SEMANTIC_HUB_TEST_SOURCES_DIR")
DPPO_FILES = [Path(SOURCES_DIR) / f"{module}.ttl" for module in MODULES] if SOURCES_DIR else []

pytestmark = pytest.mark.skipif(
    not DPPO_FILES or not all(path.is_file() for path in DPPO_FILES),
    reason="needs the five DPPO modules in SEMANTIC_HUB_TEST_SOURCES_DIR",
)


@pytest.fixture(scope="module")
def source():
    seed = {seed.id: seed for seed in load_seed(DEFAULT_SEED_PATH)}["dppo"]

    def fetch(location, fmt):
        return (Path(SOURCES_DIR) / location.rsplit("/", 1)[1]).read_bytes()

    return create_source(seed.entry, fetch)


def test_resolves_the_component_dpp(source):
    concept = source.resolve("dppo:dpp-core:ComponentDPP")
    assert concept.semantic_id == "dppo:dpp-core:ComponentDPP"
    assert concept.source == "dppo"
    assert concept.name == "ComponentDPP"
    assert concept.data_type is None


def test_iri_with_version_segment_is_not_resolvable(source):
    with pytest.raises(ValueError):
        source.resolve("dppo:dpp-info:0.1:CompositionInformation")


def test_suggests_the_component_dpp(source):
    assert "dppo:dpp-core:ComponentDPP" in source.suggest("component")
