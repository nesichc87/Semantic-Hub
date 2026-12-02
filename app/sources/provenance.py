"""Wrapper that adds catalog provenance to the concepts of a source (Q4).

The source worker wraps every loaded catalog source, so that each resolved
concept and property names the confirmed license, the locations the data
was loaded from and when it was loaded. The wrapped source is not changed.
"""

from dataclasses import replace

from app.models.semantic import SemanticConcept
from app.sources.base import SemanticSource


class ProvenanceSource(SemanticSource):

    def __init__(self, source: SemanticSource, extra: dict[str, str | list[str]]):
        self.source = source
        self.extra = dict(extra)

    def can_resolve(self, semantic_id: str) -> bool:
        return self.source.can_resolve(semantic_id)

    def resolve(self, semantic_id: str) -> SemanticConcept:
        concept = self.source.resolve(semantic_id)
        return replace(
            concept,
            provenance={**concept.provenance, **self.extra},
            properties=[
                replace(prop, provenance={**prop.provenance, **self.extra})
                for prop in concept.properties
            ],
        )

    def suggest(self, query: str) -> list[str]:
        return self.source.suggest(query)