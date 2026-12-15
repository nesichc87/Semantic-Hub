"""Comparison of the DPPO seed source with the built-in DPPO source (ADR-007).

Runs only with real data: SEMANTIC_HUB_TEST_SOURCES_DIR must point to a folder
with the five DPPO modules (dpp-odp.ttl, dpp-core.ttl, ...). Both sources read
the same local files.
"""

import os
from pathlib import Path

import pytest
from rdflib import OWL, RDF, Graph, URIRef

from app.catalog.seed import DEFAULT_SEED_PATH, load_seed
from app.sources.dppo.client import DPPOClient
from app.sources.dppo.service import DPPO_MODULES, DPPOService
from app.sources.dppo.source import DPPOSemanticSource
from app.sources.generic.factory import create_source

SOURCES_DIR = Path(os.environ["SEMANTIC_HUB_TEST_SOURCES_DIR"]) if os.environ.get("SEMANTIC_HUB_TEST_SOURCES_DIR") else None
DPPO_FILES = [SOURCES_DIR / f"{module}.ttl" for module in DPPO_MODULES] if SOURCES_DIR else []
NAMESPACE = "http://w3id.org/dppo/ontology/"
FIELDS = ("semantic_id", "source", "name", "description", "data_type", "properties")
QUERIES = ("DPP", "component", "information", "product", "provenance", "passport")

pytestmark = pytest.mark.skipif(
    not DPPO_FILES or not all(path.is_file() for path in DPPO_FILES),
    reason="needs the five DPPO modules in SEMANTIC_HUB_TEST_SOURCES_DIR",
)


@pytest.fixture(scope="module")
def sources():
    builtin = DPPOSemanticSource(DPPOService(DPPOClient(SOURCES_DIR.as_uri() + "/{module}.ttl")))
    seed = {seed.id: seed for seed in load_seed(DEFAULT_SEED_PATH)}["dppo"]

    def fetch(location, fmt):
        return (SOURCES_DIR / location.rsplit("/", 1)[1]).read_bytes()

    catalog = create_source(seed.entry, fetch)
    return builtin, catalog


def test_seed_source_has_the_classes_of_the_files(sources):
    _, catalog = sources
    graph = Graph()
    for path in DPPO_FILES:
        graph.parse(path, format="turtle")
    expected = []
    for cls in graph.subjects(RDF.type, OWL.Class):
        if not isinstance(cls, URIRef) or not str(cls).startswith(NAMESPACE):
            continue
        module, _, name = str(cls)[len(NAMESPACE):].partition("/")
        if module in DPPO_MODULES and name and "/" not in name:
            expected.append(f"dppo:{module}:{name}")
    assert catalog.semantic_ids() == sorted(set(expected))


def test_seed_source_resolves_every_class_like_the_builtin_source(sources):
    builtin, catalog = sources
    differences = []
    for semantic_id in catalog.semantic_ids():
        old = builtin.resolve(semantic_id)
        new = catalog.resolve(semantic_id)
        for name in FIELDS:
            if getattr(old, name) != getattr(new, name):
                differences.append((semantic_id, name, getattr(old, name), getattr(new, name)))
    assert not differences, f"{len(differences)} differences, first ones: {differences[:10]}"


@pytest.mark.parametrize("query", QUERIES)
def test_seed_source_suggests_the_same_classes(sources, query):
    builtin, catalog = sources
    assert set(catalog.suggest(query)) == set(builtin.suggest(query))
