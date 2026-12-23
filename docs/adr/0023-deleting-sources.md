# ADR 0023: Deleting sources from the catalog

- **Status:** Accepted
- **Date:** 2026-12-23

## Context

A source could be disabled, but neither deleted nor changed, and its ID and prefix stayed taken. A source added with a wrong ID or configuration could therefore not be corrected. An active seed source also keeps the configuration it was activated with (see [ADR 0009](0009-seed-list-as-offer.md)), so a changed seed entry of a new release never reached it; the only way out was to empty the database.

## Decision

- Admins can delete a source with `DELETE /api/sources/{id}` and on the page of the source, after a question.
- Only a `disabled` or `rejected` source can be deleted. A source in use has to be disabled first, and no load job can be running for it.
- The catalog entry, its load attempts and its cached files are removed; ID and prefix can be used again. The files are removed first: if that fails, the source is kept, so that a new source with the same ID never gets old data.

## Alternatives considered

- **Changing the configuration of a source:** most flexible, but a changed ID, prefix or namespace would change the identifiers of all its terms, and every change needs the checks of a new source. Not chosen for now.
- **Updating seed sources in one step:** more convenient, but does not help with sources added by hand. Planned in addition.
- **Deleting in any status:** one step less, but an active source could be removed by mistake, and a running load job would have to be stopped. Not chosen.

## Consequences

- An outdated seed source is updated by disabling, deleting and activating it again; until it is loaded, its terms are not available, and the data is fetched from the network again.
- Deleting cannot be undone, and the hub does not record who deleted a source.
- If all sources are deleted and `SEMANTIC_HUB_SEED_SOURCES` is set, the listed seed sources are activated again at the next start, because the catalog is empty.
