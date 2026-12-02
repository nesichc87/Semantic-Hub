from app.models.semantic import SemanticConcept, SemanticProperty
from app.sources.base import SemanticSource
from app.sources.provenance import ProvenanceSource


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