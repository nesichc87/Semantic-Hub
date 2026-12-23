# ADR 0012: Overlaps are checked when adding sources

- **Status:** Accepted
- **Date:** 2026-11-17

## Context

Sources often describe the same concepts, e.g. units in QUDT and UCUM. Whoever adds a source should see how it relates to the sources already registered, before it becomes active.

## Decision

- The overlap report (`app/registry/overlaps.py`) is a pure function over the registered sources. It lists confirmed pairs (an equivalence of one source points to a concept of another), external references counted per namespace, and candidates (concepts of different sources with the same normalized name).
- A source that is not active yet, from the preview or from the catalog, can be compared with the registered sources (`POST /api/overlaps`).
- The report is shown where sources are added. Admins also get a report of all registered sources (`GET /api/overlaps`).
- It is not shown on the demo page, which is for searching and resolving single identifiers.

## Alternatives considered

- **Overlaps on the demo page:** mixes administration with lookup. Rejected.
- **Comparing only after a source is active:** the information would come too late for the decision to add it. Rejected.

## Consequences

- The report informs; it does not block adding a source.
- Sources must offer `names()` and `find()` to be compared; sources without them are listed as not compared.
- Possible duplicates by location are checked separately when approving and activating (see [ADR 0020](0020-confirm-sources-with-the-same-location.md)).
