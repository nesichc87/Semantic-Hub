# ADR 0001: Source catalog in a relational database

- **Status:** Accepted
- **Date:** 2026-11-13

## Context

Sources are added at runtime: users propose them, admins approve them. A source must survive restarts and carries a status, a license, the account that proposed it and the results of its load attempts.

## Decision

The source catalog is kept in a relational database, accessed through SQLAlchemy:

- `sources`: source ID, type, configuration (JSON, stored as given), prefixes, status, status reason, license, proposer, creation and update time
- `source_loads`: load attempts per source
- `users`, `sessions` and `settings` for accounts (see [ADR 0006](0006-own-accounts-with-two-roles.md))

The database holds metadata only, never the triples or rows of a source (see [ADR 0003](0003-raw-data-in-file-cache-index-in-memory.md)).

## Alternatives considered

- **Configuration file in the repository:** sources could not be added at runtime, and there is no place for a status. Rejected.
- **JSON file on a volume:** no transactions and no safe concurrent changes. Rejected.
- **Document database:** no benefit at this size, one more service. Rejected.

## Consequences

- Schema changes need migrations. They use Alembic, live in `app/catalog/migrations/` and run from code at start, so no `alembic.ini` is needed.
- Tests need a database: SQLite in a temporary folder, and PostgreSQL in a separate CI job (see [ADR 0002](0002-postgresql-in-container-sqlite-without-docker.md)).
- If the database is not reachable at start, the application still starts, but no catalog source is loaded; login and the catalog endpoints answer `503`, and `/health` reports `degraded`.
