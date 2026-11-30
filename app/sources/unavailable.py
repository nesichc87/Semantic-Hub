"""Placeholder for a catalog source that is not (yet) available.

Registered while a source is loading or after its first load failed, so
that its terms are answered with 503 (source unavailable) instead of 404
(unknown identifier). Suggestions are empty.
"""

from collections.abc import Iterable

from app.models.semantic import SemanticConcept
from app.sources.base import SemanticSource


class UnavailableSource(SemanticSource):

    def __init__(self, prefixes: Iterable[str], reason: str):
        self.prefixes = tuple(prefixes)
        self.reason = reason

    def can_resolve(self, semantic_id: str) -> bool:
        return semantic_id.startswith(self.prefixes)

    def resolve(self, semantic_id: str) -> SemanticConcept:
        raise RuntimeError(self.reason)

    def suggest(self, query: str) -> list[str]:
        return []