from app.models.semantic import SemanticConcept, SemanticProperty
from app.sources.base import SemanticSource
from app.sources.provenance import ProvenanceSource
from app.registry.overlaps import overlap_report


EXTRA = {
    "license": "CC BY 4.0",
    "locations": ["https://example.org/vocab.ttl"],
    "loaded_at": "2026-12-02T08:00:00+00:00",
}


class FakeSource(SemanticSource):
    def __init__(self):
        self.concept = SemanticConcept(
            semantic_id="ex:Metre",
            source="example",
            name="Metre",
            properties=[
                SemanticProperty(
                    semantic_id="ex:symbol", name="symbol", provenance={"source": "example"}
                )
            ],
            provenance={"source": "example", "source_reference": "ex:Metre"},
        )

    def can_resolve(self, semantic_id):
        return semantic_id.startswith("ex:")

    def resolve(self, semantic_id):
        return self.concept

    def suggest(self, query):
        return ["ex:Metre"]


def test_resolve_adds_provenance_to_concept_and_properties():
    concept = ProvenanceSource(FakeSource(), EXTRA).resolve("ex:Metre")

    assert concept.provenance == {"source": "example", "source_reference": "ex:Metre", **EXTRA}
    assert concept.properties[0].provenance == {"source": "example", **EXTRA}


def test_resolve_does_not_change_the_wrapped_concept():
    inner = FakeSource()

    ProvenanceSource(inner, EXTRA).resolve("ex:Metre")

    assert inner.concept.provenance == {"source": "example", "source_reference": "ex:Metre"}
    assert inner.concept.properties[0].provenance == {"source": "example"}


def test_can_resolve_and_suggest_are_passed_through():
    source = ProvenanceSource(FakeSource(), EXTRA)

    assert source.can_resolve("ex:Metre") is True
    assert source.can_resolve("other:Metre") is False
    assert source.suggest("metre") == ["ex:Metre"]

class ComparableSource(FakeSource):
    """A source with the optional methods of the generic source types."""

    def names(self):
        return {"ex:Metre": ["Metre"]}

    def find(self, reference):
        return "ex:Metre" if reference == "ex:Metre" else None

    def equivalents(self):
        return {"ex:Metre": {"other:Metre"}}

    def suggest_ranked(self, query):
        return [(0, "ex:Metre")]


def test_names_find_and_equivalents_are_passed_through():
    source = ProvenanceSource(ComparableSource(), EXTRA)

    assert source.names() == {"ex:Metre": ["Metre"]}
    assert source.find("ex:Metre") == "ex:Metre"
    assert source.equivalents() == {"ex:Metre": {"other:Metre"}}


def test_methods_the_wrapped_source_lacks_are_missing():
    source = ProvenanceSource(FakeSource(), EXTRA)

    assert not hasattr(source, "names")
    assert not hasattr(source, "find")
    assert not hasattr(source, "equivalents")


def test_suggest_ranked_is_passed_through():
    source = ProvenanceSource(ComparableSource(), EXTRA)

    assert source.suggest_ranked("metre") == [(0, "ex:Metre")]


def test_overlap_report_compares_a_wrapped_source():
    wrapped = ProvenanceSource(ComparableSource(), EXTRA)

    report = overlap_report([("a", wrapped)], candidate=("b", ComparableSource()))

    assert report["skipped"] == []
    assert len(report["candidates"]) == 1