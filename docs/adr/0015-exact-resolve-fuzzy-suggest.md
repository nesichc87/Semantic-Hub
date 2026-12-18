# ADR 0015: Exact resolution, fuzzy matching only in suggestions

- **Status:** Accepted
- **Date:** project principle since `v0.1.0`

## Context

A semantic identifier is a reference in data such as an Asset Administration Shell. Resolving it to a different concept than the one meant is worse than not resolving it.

## Decision

- `GET /api/resolve/{semantic_id}` is exact and case-sensitive. It never guesses: an unknown identifier answers `404`.
- Fuzzy matching is limited to `GET /api/suggest`, which ignores case, spaces, underscores and hyphens (see [ADR 0014](0014-unified-ranking-of-suggestions.md)).
- The demo page and the frontend may offer an identifier that differs only in letter case, but the user has to choose it.

## Alternatives considered

- **Best-match resolution, as in earlier prototypes for VEC and QUDT:** a lookup could return a concept that was not meant, without anyone noticing. Rejected.

## Consequences

- Clients have to know the exact identifier or find it through suggestions first.
- A `404` is a reliable statement that the identifier is unknown to the registered sources.
