# ADR 0020: Confirmation for sources with the same location

- **Status:** Accepted
- **Date:** 2026-12-19 (warn and confirm decided 2026-12-15)

## Context

Two catalog sources were active at the same time with the same data: the same QUDT file under two source IDs and prefixes. The checks for source IDs and prefixes could not notice this, and the overlap report (see [ADR 0012](0012-overlaps-when-adding-sources.md)) runs only on request and blocks nothing. Approving a source and activating a seed source did not check anything of the kind.

## Decision

- A source counts as a possible duplicate if one of its locations is already used by another catalog source that is not `rejected`. For tables, location and sheet must both be the same, since the sheets of one file can be separate sources. Locations are compared as written.
- Approving a source, adding it with `"approve": true` and activating a seed source answer `409` with the matching sources (`detail.duplicates`), unless the request contains `"confirm_duplicate": true`. The API enforces this, so clients of the API cannot miss it.
- Proposing a source without approving it is not blocked; the preview lists the matches as warnings.
- The web application shows the matches where the action was started and asks for the confirmation with a checkbox.

## Alternatives considered

- **The same content (SHA-256 from the file cache):** also finds mirrors, but the content is only known after loading; approving would have to fetch the source first. Rejected.
- **A threshold of matching names in the overlap report:** needs the network as well, the threshold would be arbitrary, and sources that overlap on purpose (e.g. QUDT and UCUM units) would be warned about. Rejected.
- **Only a warning in the web application:** clients of the API would never see it. Rejected.
- **A confirmation dialog of the browser:** blocks the page and shows the matches only as running text. Rejected.

## Consequences

- The same data under a different location (a mirror, another version) is not recognized.
- Disabled sources count as well, since they can be approved again.
- A hard block as an admin setting, instead of the confirmation, is possible later.
