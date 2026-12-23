# ADR 0002: PostgreSQL in the container, SQLite without Docker

- **Status:** Accepted
- **Date:** 2026-11-13

## Context

With Docker Compose, the catalog should live in its own database container. During development, the hub runs without Docker.

## Decision

Both databases are supported through SQLAlchemy. `SEMANTIC_HUB_DATABASE_URL` selects the database; without it, a SQLite file (`semantic-hub.db` in the working directory) is used. Docker Compose adds a `db` service (`postgres:18-alpine`) whose port is not published.

The PostgreSQL driver is `pg8000` (BSD 3-Clause).

## Alternatives considered

- **PostgreSQL only:** development without Docker would need a local PostgreSQL installation. Rejected.
- **SQLite everywhere:** no database container, weaker with concurrent access. Rejected.
- **`psycopg` as driver:** licensed under LGPL-3.0, which brings obligations when an image is passed on. Rejected in favour of `pg8000`.

## Consequences

- The core uses no PostgreSQL-only features.
- CI runs all tests on SQLite and the catalog, account and CLI tests also on PostgreSQL (job `test-postgres`).
- `docker compose up` needs a `.env` with `POSTGRES_PASSWORD`.
- If the database starts later than the application, `SEMANTIC_HUB_DATABASE_START_TIMEOUT` lets the application retry opening it (`60` seconds in the Docker image).
