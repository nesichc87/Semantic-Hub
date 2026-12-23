from abc import ABC, abstractmethod
from app.models.semantic import SemanticConcept
from app.sources.ranking import UNRANKED


class SemanticSource(ABC):

    @abstractmethod
    def can_resolve(self, semantic_id: str) -> bool:
        """Return whether this source can resolve the given semantic ID."""
        pass

    @abstractmethod
    def resolve(self, semantic_id: str) -> SemanticConcept:
        """Resolve a semantic ID into a concept of the internal semantic model."""
        pass
    @abstractmethod
    def suggest(self, query: str) -> list[str]:
        """
        Return semantic identifiers matching the search query.
        """
        pass

    def suggest_ranked(self, query: str) -> list[tuple[int, str]]:
        """
        Return (rank, semantic identifier) pairs for the search query.

        Ranks are those of app.sources.ranking. This default gives every
        suggestion the rank UNRANKED; sources that rank with rank_scored
        override it, so that suggestions can be ordered across sources.
        """
        return [(UNRANKED, semantic_id) for semantic_id in self.suggest(query)]