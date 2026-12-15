"""Comparison of the VEC seed source with the built-in VEC source (ADR-007).

Runs only with real data: SEMANTIC_HUB_TEST_SOURCES_DIR must point to a folder
with vec-2.2.0-ontology.ttl. Both sources read the same local file.

Known deviation: the VEC ontology contains empty rdfs:comment literals. The
built-in source returns them as "" and, because "" sorts first, even prefers
them over a real comment. The seed source ignores empty texts and returns the
real comment or None.
"""

import os
from pathlib import Path

import pytest
from rdflib import OWL, RDF, Graph, URIRef

from app.catalog.seed import DEFAULT_SEED_PATH, load_seed
from app.sources.generic.factory import create_source
from app.sources.vec.client import VECClient
from app.sources.vec.service import VEC_NAMESPACE, VECService
from app.sources.vec.source import VECSemanticSource

SOURCES_DIR = Path(os.environ["SEMANTIC_HUB_TEST_SOURCES_DIR"]) if os.environ.get("SEMANTIC_HUB_TEST_SOURCES_DIR") else None
VEC_FILE = SOURCES_DIR / "vec-2.2.0-ontology.ttl" if SOURCES_DIR else None
FIELDS = ("semantic_id", "source", "name", "description", "data_type", "properties")
PROPERTY_FIELDS = ("semantic_id", "name", "description", "data_type", "unit", "provenance")
QUERIES = ("part", "version", "wire", "connector", "terminal", "harness")

pytestmark = pytest.mark.skipif(
    VEC_FILE is None or not VEC_FILE.is_file(),
    reason="needs vec-2.2.0-ontology.ttl in SEMANTIC_HUB_TEST_SOURCES_DIR",
)


@pytest.fixture(scope="module")
def sources():
    builtin = VECSemanticSource(VECService(VECClient(VEC_FILE.as_uri())))
    seed = {seed.id: seed for seed in load_seed(DEFAULT_SEED_PATH)}["vec"]

    def fetch(location, fmt):
        return VEC_FILE.read_bytes()

    catalog = create_source(seed.entry, fetch)
    return builtin, catalog


def empty_comment_ignored(old, new):
    """The known deviation: the built-in source returns "", the seed source does not."""
    return old == "" and new != ""


def differences(semantic_id, old, new):
    """Differing fields of two concepts, apart from the known deviation."""
    result = []
    for name in FIELDS:
        a, b = getattr(old, name), getattr(new, name)
        if name == "properties":
            if [p.semantic_id for p in a] != [p.semantic_id for p in b]:
                result.append((semantic_id, name, a, b))
                continue
            for prop_a, prop_b in zip(a, b):
                for field in PROPERTY_FIELDS:
                    x, y = getattr(prop_a, field), getattr(prop_b, field)
                    if field == "description" and empty_comment_ignored(x, y):
                        continue
                    if x != y:
                        result.append((prop_a.semantic_id, field, x, y))
        elif name == "description" and empty_comment_ignored(a, b):
            continue
        elif a != b:
            result.append((semantic_id, name, a, b))
    return result


def test_seed_source_has_the_classes_of_the_file(sources):
    _, catalog = sources
    graph = Graph()
    graph.parse(VEC_FILE, format="turtle")
    expected = {
        "vec:" + str(cls)[len(VEC_NAMESPACE):]
        for cls in graph.subjects(RDF.type, OWL.Class)
        if isinstance(cls, URIRef) and str(cls).startswith(VEC_NAMESPACE)
    }
    assert catalog.semantic_ids() == sorted(expected)


def test_seed_source_resolves_every_class_like_the_builtin_source(sources):
    builtin, catalog = sources
    found = []
    for semantic_id in catalog.semantic_ids():
        found += differences(semantic_id, builtin.resolve(semantic_id), catalog.resolve(semantic_id))
    assert not found, f"{len(found)} differences, first ones: {found[:10]}"


def test_seed_source_ignores_empty_comments(sources):
    builtin, catalog = sources
    assert builtin.resolve("vec:GrommetType").description == ""
    assert catalog.resolve("vec:GrommetType").description is None
    used_seals = {
        prop.semantic_id: prop.description
        for prop in catalog.resolve("vec:CableLeadThroughReference").properties
    }["vec:cableLeadThroughReferenceUsedSeals"]
    assert used_seals.startswith("Use a cable seal as supplementary part instead.")


@pytest.mark.parametrize("query", QUERIES)
def test_seed_source_suggests_the_same_classes(sources, query):
    builtin, catalog = sources
    assert set(catalog.suggest(query)) == set(builtin.suggest(query))