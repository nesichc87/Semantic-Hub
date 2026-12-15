"""Comparison of the QUDT seed source with the built-in QUDT source (ADR-007).

Runs only with real data: SEMANTIC_HUB_TEST_SOURCES_DIR must point to a folder
with qudt-unit.ttl. Both sources read the same local file.
"""

import os
from pathlib import Path

import pytest
from rdflib import RDF, Graph, URIRef

from app.catalog.seed import DEFAULT_SEED_PATH, load_seed
from app.sources.generic.factory import create_source
from app.sources.qudt.client import QUDTClient
from app.sources.qudt.service import QUDTService
from app.sources.qudt.source import QUDTSemanticSource

SOURCES_DIR = os.environ.get("SEMANTIC_HUB_TEST_SOURCES_DIR")
QUDT_FILE = Path(SOURCES_DIR) / "qudt-unit.ttl" if SOURCES_DIR else None
NAMESPACE = "http://qudt.org/vocab/unit/"
FIELDS = ("semantic_id", "source", "name", "description", "data_type", "properties")
QUERIES = ("metre", "m", "kilogram", "percent", "degree celsius", "Hz", "newton second")

pytestmark = pytest.mark.skipif(
    QUDT_FILE is None or not QUDT_FILE.is_file(),
    reason="needs qudt-unit.ttl in SEMANTIC_HUB_TEST_SOURCES_DIR",
)


@pytest.fixture(scope="module")
def sources():
    builtin = QUDTSemanticSource(QUDTService(QUDTClient(QUDT_FILE.as_uri())))
    seed = {seed.id: seed for seed in load_seed(DEFAULT_SEED_PATH)}["qudt"]
    data = QUDT_FILE.read_bytes()
    catalog = create_source(seed.entry, lambda location, fmt: data)
    return builtin, catalog


def test_seed_source_has_the_units_of_the_file(sources):
    _, catalog = sources
    graph = Graph().parse(QUDT_FILE, format="turtle")
    unit_type = URIRef("http://qudt.org/schema/qudt/Unit")
    expected = sorted(
        "qudt:unit:" + str(unit)[len(NAMESPACE):]
        for unit in graph.subjects(RDF.type, unit_type)
        if isinstance(unit, URIRef) and str(unit).startswith(NAMESPACE) and str(unit) != NAMESPACE
    )
    assert catalog.semantic_ids() == expected


def test_seed_source_resolves_every_unit_like_the_builtin_source(sources):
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
def test_seed_source_suggests_the_same_units(sources, query):
    builtin, catalog = sources
    assert set(catalog.suggest(query)) == set(builtin.suggest(query))