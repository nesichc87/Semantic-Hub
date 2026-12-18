# ADR 0018: Offline use through the file cache

- **Status:** Accepted
- **Date:** 2026-12-15

## Context

The hub is shown at events, sometimes without network access. Before the built-in sources were replaced, local copies could be set per source with environment variables and `file://` URLs. The SafeFetcher no longer accepts `file://` (see [ADR 0004](0004-safe-fetching.md)).

## Decision

- Offline use relies on the file cache (see [ADR 0003](0003-raw-data-in-file-cache-index-in-memory.md)): after one start with network access, active sources are read from the cache.
- With Docker, the cache lives in the volume `cache-data`.
- The demo start script (`scripts/start-demo.ps1`) waits until the seed sources are loaded. If one is not active or not loaded in time (e.g. no network at the first start), it stops the server, explains what to do and ends with exit code 1.

## Alternatives considered

- **A local location per seed source through an environment variable:** would need `file://` or a second way of loading, past the SafeFetcher. Rejected.
- **Filling the cache with a script beforehand:** a second way to write the cache, with its own format to keep in step. Rejected.

## Consequences

- The first start needs network access.
- Removing the cache or the `cache-data` volume makes the next start need network access again.
- `docker-compose.local-sources.yml` and the `-SourceDir` option of the start script were removed.
