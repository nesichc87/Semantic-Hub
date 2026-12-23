[← Back to README](../../README.md)

# Architecture decision records

This folder records the main design decisions of the Semantic Hub: the context, the decision, the alternatives considered and the consequences. The structure of the application is described in [Architecture](../architecture.md).

| ADR | Decision | Status | Date |
|---|---|---|---|
| [0001](0001-source-catalog-in-database.md) | Source catalog in a relational database | Accepted | 2026-11-13 |
| [0002](0002-postgresql-in-container-sqlite-without-docker.md) | PostgreSQL in the container, SQLite without Docker | Accepted | 2026-11-13 |
| [0003](0003-raw-data-in-file-cache-index-in-memory.md) | Raw data in a file cache, index in memory | Accepted | 2026-11-13 |
| [0004](0004-safe-fetching.md) | All external data through a central SafeFetcher | Accepted | 2026-11-13 |
| [0005](0005-background-loading-in-api-process.md) | Background loading in the API process, without a broker | Accepted | 2026-11-13 |
| [0006](0006-own-accounts-with-two-roles.md) | Own accounts with two roles, session tokens instead of JWT | Accepted | 2026-11-13 |
| [0007](0007-migrate-built-in-sources-after-comparison.md) | Replace built-in sources only after a comparison test | Accepted (implemented for QUDT, DPPO, VEC and KBL) | 2026-11-13 |
| [0008](0008-generic-source-types-as-configuration.md) | Generic source types, sources as configuration | Accepted | 2026-11-13 (amended 2026-12-15) |
| [0009](0009-seed-list-as-offer.md) | Seed list as an offer | Accepted | 2026-11-17 |
| [0010](0010-switch-for-user-proposals.md) | User proposals behind a switch | Accepted | 2026-11-17 |
| [0011](0011-react-frontend-in-own-container.md) | React frontend in its own container | Accepted | 2026-11-17 (build and tooling 2026-12-11) |
| [0012](0012-overlaps-when-adding-sources.md) | Overlaps are checked when adding sources | Accepted | 2026-11-17 |
| [0013](0013-download-table-in-repository.md) | Download table as a file in the repository | Accepted | 2026-12-07 |
| [0014](0014-unified-ranking-of-suggestions.md) | Unified ranking of suggestions across sources | Accepted | 2026-12-09 |
| [0015](0015-exact-resolve-fuzzy-suggest.md) | Exact resolution, fuzzy matching only in suggestions | Accepted | project principle since `v0.1.0` |
| [0016](0016-unsupported-types-as-null.md) | Unsupported data types are not guessed | Accepted | project principle since `v0.1.0` |
| [0017](0017-demo-page-stays-simple.md) | The demo page stays simple | Accepted | 2026-12-15 |
| [0018](0018-offline-use-through-file-cache.md) | Offline use through the file cache | Accepted | 2026-12-15 |
| [0019](0019-own-module-for-two-languages.md) | Own module for German and English in the frontend | Accepted | 2026-12-17 |
| [0020](0020-confirm-sources-with-the-same-location.md) | Confirmation for sources with the same location | Accepted | 2026-12-19 |
| [0021](0021-equivalents-and-unit-values.md) | Equivalents and unit values in the internal model | Accepted | 2026-12-21 |
| [0022](0022-properties-as-resolvable-terms.md) | Properties as resolvable terms | Accepted | 2026-12-22 |
| [0023](0023-deleting-sources.md) | Deleting sources from the catalog | Accepted | 2026-12-23 |

A changed decision gets a new record or an amendment with its date; the earlier text stays readable.
