# ADR 0009: Seed list as an offer

- **Status:** Accepted
- **Date:** 2026-11-17

## Context

With the built-in sources replaced by configuration (see [ADR 0008](0008-generic-source-types-as-configuration.md)), a new installation needs a way to get the known sources without entering their configurations by hand. Each of them has its own license.

## Decision

- The hub ships a seed list (`app/catalog/seed.json`) with complete, checked catalog entries, a description and the license of each source.
- Nothing is activated automatically. An admin activates a seed source on the page "Seed sources" or with `POST /api/seed-sources/{id}/activate`, which requires confirming its license; the entry is copied into the catalog as `approved`.
- For installations without the frontend, `SEMANTIC_HUB_SEED_SOURCES` activates the listed seed sources at the first start (only if the catalog is empty). Setting it confirms their licenses.
- The seed file is only read. What an admin changes or removes in the catalog stays that way.

## Alternatives considered

- **A database migration per shipped source:** sources would be active without a license confirmation, and a removed source could come back with an update. Not chosen.

## Consequences

- A new installation has no active sources until an admin activates them.
- A new shipped source needs a checked license, a configuration found with the preview, tests and documentation, and comes with a release.
- Notifying admins about changed or new seed entries is not part of this decision.
