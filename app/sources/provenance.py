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
    def suggest_ranked(self, query: str) -> list[tuple[int, str]]:
        # Defined in SemanticSource, so __getattr__ would not pass it on.
        return self.source.suggest_ranked(query)

    def __getattr__(self, name: str):
        """Pass on what the wrapped source offers beyond SemanticSource.

        Only called for attributes the wrapper lacks (e.g. names, find,
        equivalents), so hasattr() answers like on the wrapped source.
        """
        if name == "source":
            # Not set yet, e.g. while the object is copied; avoids endless recursion.
            raise AttributeError(name)
        return getattr(self.source, name)