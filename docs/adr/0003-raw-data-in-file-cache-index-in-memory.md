# ADR 0003: Raw data in a file cache, index in memory

- **Status:** Accepted
- **Date:** 2026-11-13

## Context

Sources are RDF files, XML schemas or tables of a few kilobytes to several megabytes. They are fetched from the network, parsed and searched. The database should not hold their content (see [ADR 0001](0001-source-catalog-in-database.md)).

## Decision

- The raw data of each source is kept in a file cache (`SEMANTIC_HUB_CACHE_DIR`, a volume in Docker): one data file per source and location, with a JSON file holding location, format, fetch time, SHA-256 and size.
- Only the latest state is kept. Reloading replaces it only after a successful fetch.
- When a source is loaded, the raw data is parsed into memory, as before the catalog existed. Resolution and suggestions work on this in-memory index.
- Sources are read from the cache when present, so after one start with network access the hub also works offline.

## Alternatives considered

- **Triple store (e.g. Fuseki, Oxigraph):** considerably more operation, not justified for the current scope.
- **Raw data as blobs in the database:** larger backups, no benefit.
- **Keeping all versions of a source (content-addressed):** not needed so far; the SHA-256 in the metadata shows changes. Rejected for now.

## Consequences

- Memory use grows with the number and size of active sources.
- Every start parses the active sources again (e.g. about 2.3 s for the QUDT units in a local test).
- A move to a triple store should be reconsidered if memory or start time no longer suffice.
