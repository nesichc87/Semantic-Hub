import json

import pytest

from app.sources.generic.context import describe_context


EX = "https://example.org/vocab/"
XSD = "http://www.w3.org/2001/XMLSchema#"


def _context(context) -> bytes:
    return json.dumps({"@context": context}).encode("utf-8")


def test_counts_references_per_prefix_namespace():
    raw = _context({
        "ex": EX,
        "other": "https://other.org/ns#",
        "xsd": XSD,
        "Thing": {"@id": "ex:Thing"},
        "name": {"@id": "ex:name", "@type": "xsd:string"},
        "code": "other:code",
        "unknown": "nope:term",
    })

    assert describe_context(raw)["namespaces"] == [
        {"namespace": EX, "prefix": "ex", "references": 2},
        {"namespace": "https://other.org/ns#", "prefix": "other", "references": 1},
        {"namespace": XSD, "prefix": "xsd", "references": 0},
    ]


def test_reads_scoped_vocab_in_nested_contexts():
    raw = _context({
        "ex": EX,
        "Product": {
            "@id": "ex:Product",
            "@context": {
                "country": {
                    "@id": "ex:country",
                    "@type": "@vocab",
                    "@context": {"@vocab": "https://codes.example.org/Country#"},
                },
            },
        },
    })

    assert describe_context(raw)["namespaces"] == [
        {"namespace": EX, "prefix": "ex", "references": 2},
        {"namespace": "https://codes.example.org/Country#", "prefix": None, "references": 1},
    ]


def test_groups_full_iris_by_namespace():
    raw = _context({
        "ex": EX,
        "format": EX + "format",
        "digest": {"@id": "https://w3id.org/security#digestMultibase"},
    })

    assert describe_context(raw)["namespaces"] == [
        {"namespace": EX, "prefix": "ex", "references": 1},
        {"namespace": "https://w3id.org/security#", "prefix": None, "references": 1},
    ]


def test_lists_imported_contexts_without_fetching_them():
    raw = _context(["https://example.org/base.jsonld", {"ex": EX}])

    assert describe_context(raw) == {
        "namespaces": [{"namespace": EX, "prefix": "ex", "references": 0}],
        "imports": ["https://example.org/base.jsonld"],
    }


@pytest.mark.parametrize("raw", [b"not json", b"[]", b'{"name": "x"}'])
def test_rejects_data_without_context(raw):
    with pytest.raises(ValueError):
        describe_context(raw)