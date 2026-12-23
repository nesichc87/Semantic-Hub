import re
from collections.abc import Iterable, Mapping


EXACT = 0
PREFIX = 1
SUBSTRING = 2
# Added to the rank of a property, so that properties come after all matching concepts.
PROPERTY_OFFSET = 3
# For suggestions of sources that do not report a rank; after all ranked ones.
UNRANKED = 6

# Spaces, underscores and hyphens are ignored when comparing, so that
# "part version", "part_version" and "PartVersion" match each other.
SEPARATORS = re.compile(r"[\s_-]+")


def rank_scored(
    query: str,
    candidates: Mapping[str, Iterable[str]],
    properties: Mapping[str, Iterable[str]] | None = None,
) -> list[tuple[int, str]]:
    """
    Return (rank, semantic identifier) pairs for the candidates matching the query.

    Matching is case-insensitive and ignores spaces, underscores and
    hyphens. A candidate gets the rank of its best matching text: exact
    match, then prefix match, then substring match. The pairs are sorted by
    rank, then alphabetically by identifier. Candidates without a matching
    text are excluded.

    Properties are ranked the same way among themselves, but come after all
    matching candidates: their names repeat a lot (e.g. "Id", "Part") and
    would otherwise hide the concepts.
    """

    search = _normalize(query)

    if not search:
        return []

    ranked = []

    for offset, group in ((0, candidates), (PROPERTY_OFFSET, properties or {})):
        for semantic_id, texts in group.items():
            rank = _best_rank(search, texts)

            if rank is not None:
                ranked.append((rank + offset, semantic_id))

    return sorted(ranked)


def rank_matches(query: str, candidates: Mapping[str, Iterable[str]]) -> list[str]:
    """Return the semantic identifiers matching the query, in the order of rank_scored."""

    return [semantic_id for _, semantic_id in rank_scored(query, candidates)]


def _normalize(text: str) -> str:
    return SEPARATORS.sub("", text.lower())


def _best_rank(search: str, texts: Iterable[str]) -> int | None:
    best = None

    for text in texts:
        value = _normalize(text)

        if value == search:
            rank = EXACT
        elif value.startswith(search):
            rank = PREFIX
        elif search in value:
            rank = SUBSTRING
        else:
            continue

        if best is None or rank < best:
            best = rank

    return best
