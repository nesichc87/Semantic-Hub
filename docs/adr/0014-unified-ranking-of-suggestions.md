# ADR 0014: Unified ranking of suggestions across sources

- **Status:** Accepted
- **Date:** 2026-12-09

## Context

Suggestions come from all registered sources. They should be found regardless of spelling (`part version`, `part_version`, `PartVersion`) and listed in one order, not source by source.

## Decision

- Query and search texts are compared after lowercasing and removing spaces, `_` and `-` (decided 2026-12-08).
- Matches are ranked in three levels: exact, prefix, substring.
- Each source reports the level of its matches (`suggest_ranked`), because only the source knows which of its texts matched, e.g. a label. Within a level, results are sorted alphabetically by identifier across all sources. Matches without a level come last.
- Amended 2026-12-23: properties come after all matching concepts, in the same three levels among themselves (see [ADR 0022](0022-properties-as-resolvable-terms.md)).

## Alternatives considered

- **The registry derives the level from the identifier:** wrong for matches on labels, e.g. `qudt:unit:M` for "metre". Rejected.
- **Splitting texts into words:** more complex. Rejected.
- **Registration order within a level:** the order would depend on the order of activation. Rejected.

## Consequences

- Substring matches can span word boundaries.
- Fuzzy matching stays limited to suggestions; resolution stays exact (see [ADR 0015](0015-exact-resolve-fuzzy-suggest.md)).
