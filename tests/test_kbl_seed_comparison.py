"""Comparison of the KBL seed source with the built-in KBL source (ADR-007).

Runs only with real data: SEMANTIC_HUB_TEST_SOURCES_DIR must point to a folder
with kbl2.5-sr1.xsd. Both sources read the same local file.
"""

import os
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app.catalog.seed import DEFAULT_SEED_PATH, load_seed
from app.sources.generic.factory import create_source
from app.sources.kbl.client import KBLClient
from app.sources.kbl.parser import KBLParser
from app.sources.kbl.service import KBLService
from app.sources.kbl.source import KBLSemanticSource

SOURCES_DIR = Path(os.environ["SEMANTIC_HUB_TEST_SOURCES_DIR"]) if os.environ.get("SEMANTIC_HUB_TEST_SOURCES_DIR") else None
KBL_FILE = SOURCES_DIR / "kbl2.5-sr1.xsd" if SOURCES_DIR else None
XS = "{http://www.w3.org/2001/XMLSchema}"
FIELDS = ("semantic_id", "source", "name", "description", "data_type", "properties")
PROPERTY_FIELDS = ("semantic_id", "name", "description", "data_type", "unit", "provenance")
QUERIES = ("component", "part", "wire", "connector", "terminal", "harness", "unit")

pytestmark = pytest.mark.skipif(
    KBL_FILE is None or not KBL_FILE.is_file(),
    reason="needs kbl2.5-sr1.xsd in SEMANTIC_HUB_TEST_SOURCES_DIR",
)


@pytest.fixture(scope="module")
def sources():
    builtin = KBLSemanticSource(KBLService(KBLClient(KBL_FILE.as_uri()), KBLParser()))
    seed = {seed.id: seed for seed in load_seed(DEFAULT_SEED_PATH)}["kbl"]

    def fetch(location, fmt):
        return KBL_FILE.read_bytes()

    catalog = create_source(seed.entry, fetch)
    return builtin, catalog


def differences(semantic_id, old, new):
    """Differing fields of two concepts."""
    result = []
    for name in FIELDS:
        a, b = getattr(old, name), getattr(new, name)
        if name != "properties":
            if a != b:
                result.append((semantic_id, name, a, b))
            continue
        ids_a, ids_b = [p.semantic_id for p in a], [p.semantic_id for p in b]
        if ids_a != ids_b:
            result.append((semantic_id, name, ids_a, ids_b))
            continue
        for prop_a, prop_b in zip(a, b):
            for field in PROPERTY_FIELDS:
                x, y = getattr(prop_a, field), getattr(prop_b, field)
                if x != y:
                    result.append((prop_a.semantic_id, field, x, y))
    return result


def test_seed_source_has_the_types_of_the_file(sources):
    _, catalog = sources
    root = ET.parse(KBL_FILE).getroot()
    expected = {
        "kbl:" + node.get("name")
        for tag in ("complexType", "simpleType")
        for node in root.findall(XS + tag)
        if node.get("name")
    }
    assert len(expected) == 123
    assert catalog.semantic_ids() == sorted(expected)


def test_seed_source_resolves_every_type_like_the_builtin_source(sources):
    builtin, catalog = sources
    found = []
    for semantic_id in catalog.semantic_ids():
        found += differences(semantic_id, builtin.resolve(semantic_id), catalog.resolve(semantic_id))
    assert not found, f"{len(found)} differences, first ones: {found[:10]}"


@pytest.mark.parametrize("query", QUERIES)
def test_seed_source_suggests_the_same_types(sources, query):
    builtin, catalog = sources
    assert set(catalog.suggest(query)) == set(builtin.suggest(query))