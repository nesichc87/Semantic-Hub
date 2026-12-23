from typing import Literal

from fastapi import APIRouter, HTTPException, Query
import logging


from app.formatter.original import OriginalFormatter
from app.registry.registry import SemanticRegistry
from app.resolver.resolver import SemanticResolver
from app.sources.mock import MockSemanticSource
from app.formatter.iec61360 import IEC61360Formatter


router = APIRouter()
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Semantic registry and resolver
# ---------------------------------------------------------------------------

registry = SemanticRegistry()

registry.register("mock", MockSemanticSource())


resolver = SemanticResolver(registry)


# ---------------------------------------------------------------------------
# Formatters
# ---------------------------------------------------------------------------

original_formatter = OriginalFormatter()
iec61360_formatter = IEC61360Formatter()
formatters = {
    "original": original_formatter,
    "iec61360": iec61360_formatter,
}


# ---------------------------------------------------------------------------
# Semantic resolution
# ---------------------------------------------------------------------------

@router.get(
    "/resolve/{semantic_id}",
    summary="Resolve a semantic identifier",
    description=(
        "Resolves a semantic identifier through the Semantic Hub "
        "registry and returns the corresponding semantic information "
        "in the requested output format."
    ),
)
def resolve(
    semantic_id: str,
    format: Literal["original", "iec61360"] = Query(
        default="original",
        description=(
                "Output format used to represent the resolved semantic "
                "information. Supported formats: 'original', 'iec61360'."
        ),
    ),
):
    """
    Resolve a semantic identifier.

    The resolver determines the responsible semantic source,
    retrieves the semantic information and converts the internal
    semantic model into the requested API representation.
    """

    try:
        concept = resolver.resolve(semantic_id)

        result = formatters[format].format(concept)

        return {
            "semantic_id": semantic_id,
            "format": format,
            "result": result,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )
    except RuntimeError:
        logger.warning("Resolving '%s' failed", semantic_id, exc_info=True)
        raise HTTPException(
            status_code=503,
            detail="The responsible semantic source is currently unavailable.",
        )


# ---------------------------------------------------------------------------
# Semantic suggestions
# ---------------------------------------------------------------------------

@router.get(
    "/suggest",
    summary="Suggest semantic identifiers",
    description=(
        "Searches the registered semantic sources for semantic "
        "identifiers matching the supplied query."
    ),
)
def suggest(
    query: str = Query(
        ...,
        min_length=1,
        description=(
            "Search text used to find matching semantic identifiers."
        ),
    ),
):
    """
    Suggest semantic identifiers matching a search query.

    The registry delegates the search to all registered semantic
    sources and aggregates their results.
    """

    return {
        "query": query,
        "results": registry.suggest(query),
    }
