"""Overlap report: how the concepts of different sources relate.

Three levels:

- confirmed: an equivalence of one source points to a concept of another
  compared source
- external: an equivalence points to no compared source; counted per
  namespace of the target
- candidates: concepts of different sources with the same normalized name
  and no confirmed link

Only sources that can list the names of their concepts and find a
reference (``names``, ``find``) are compared; ``equivalents`` is optional.
Other sources, and sources that fail to load, are listed as skipped.
"""

import logging
from collections import Counter

from app.sources.base import SemanticSource
from app.sources.ranking import _normalize


logger = logging.getLogger(__name__)

REQUIRED_METHODS = ("names", "find")
UNSUPPORTED = "unsupported"
FAILED = "failed"


def overlap_report(
    sources: list[tuple[str, SemanticSource]],
    candidate: tuple[str, SemanticSource] | None = None,
) -> dict:
    """Overlaps between the given sources, or between a candidate and them.

    Without a candidate, all pairs of sources are reported. With a
    candidate (a source that is not registered), only pairs with the
    candidate are reported, and only its own equivalences count as external.
    """
    entries = [*sources, candidate] if candidate is not None else list(sources)
    compared, names, skipped = _load(entries)
    candidate_id = candidate[0] if candidate is not None else None

    def relevant(source_id: str, other_id: str) -> bool:
        return candidate_id is None or candidate_id in (source_id, other_id)

    confirmed = {}
    external = Counter()
    for source_id, source in compared:
        if not hasattr(source, "equivalents"):
            continue
        own_side = candidate_id in (None, source_id)
        others = [
            (other_id, other)
            for other_id, other in compared
            if other_id != source_id and (own_side or other_id == candidate_id)
        ]
        for semantic_id, targets in sorted(source.equivalents().items()):
            for target in sorted(targets):
                owner = _owner(target, others)
                if owner is not None:
                    confirmed.setdefault(_pair((source_id, semantic_id), owner), None)
                elif own_side and source.find(target) is None:
                    external[namespace_of(target)] += 1

    candidates = {}
    by_name = {}
    for source_id, _ in compared:
        for semantic_id, texts in names[source_id].items():
            for text in texts:
                key = _normalize(text)
                if key:
                    by_name.setdefault(key, set()).add((source_id, semantic_id))
    for key in sorted(by_name):
        hits = sorted(by_name[key])
        for index, first in enumerate(hits):
            for second in hits[index + 1:]:
                if first[0] == second[0] or not relevant(first[0], second[0]):
                    continue
                pair = _pair(first, second)
                if pair not in confirmed:
                    candidates.setdefault(pair, key)

    return {
        "confirmed": [_pair_dict(pair) for pair in sorted(confirmed, key=_pair_order)],
        "external": [
            {"namespace": namespace, "references": count}
            for namespace, count in sorted(external.items(), key=lambda item: (-item[1], item[0]))
        ],
        "candidates": [
            {"name": candidates[pair], **_pair_dict(pair)}
            for pair in sorted(candidates, key=_pair_order)
        ],
        "skipped": skipped,
    }


def namespace_of(reference: str) -> str:
    """Namespace of a target: an IRI up to its last "/" or "#", else the prefix with ":"."""
    if "://" in reference:
        start = reference.index("://") + len("://")
        cut = max(reference.rfind("/"), reference.rfind("#"))
        return reference[: cut + 1] if cut >= start else reference
    head, separator, _ = reference.partition(":")
    return head + separator if separator else reference


def _load(entries):
    """Compared sources and their names; skipped sources with the reason."""
    compared, names, skipped = [], {}, []
    for source_id, source in entries:
        if not all(hasattr(source, method) for method in REQUIRED_METHODS):
            skipped.append({"source": source_id, "reason": UNSUPPORTED})
            continue
        try:
            names[source_id] = source.names()
        except Exception:
            logger.warning("Overlaps of source '%s' failed and were skipped", source_id, exc_info=True)
            skipped.append({"source": source_id, "reason": FAILED})
            continue
        compared.append((source_id, source))
    return compared, names, skipped


def _owner(target: str, others):
    for other_id, other in others:
        found = other.find(target)
        if found is not None:
            return other_id, found
    return None


def _pair(first: tuple[str, str], second: tuple[str, str]):
    return tuple(sorted((first, second)))


def _pair_order(pair):
    (source_a, a), (source_b, b) = pair
    return source_a, source_b, a, b


def _pair_dict(pair) -> dict:
    (source_a, a), (source_b, b) = pair
    return {"source_a": source_a, "a": a, "source_b": source_b, "b": b}