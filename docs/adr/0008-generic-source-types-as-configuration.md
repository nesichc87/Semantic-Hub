# ADR 0008: Generic source types, sources as configuration

- **Status:** Accepted
- **Date:** 2026-11-13 (amended 2026-12-15)

## Context

Each source used to need its own code (client, service, mapper). Sources added at runtime cannot bring code. The sources used so far are RDF vocabularies, an XML schema and tables.

## Decision

- There are three generic source types: `rdf`, `xsd` and `table` (`app/sources/generic/`). A source is a catalog entry `{"type": ..., "config": {...}}`; `create_source` builds it.
- Each type has a configuration schema. Unknown options are rejected.
- RDF predicates in a configuration are evaluated as single predicates, never as SPARQL, so a configuration cannot inject queries.
- A new source may at most lead to a new **general** option of a source type (e.g. `max_path_segments`), never to code or special cases for exactly this source (amended 2026-12-15).

## Alternatives considered

- **Source-specific code for every source:** no sources at runtime, every source needs a release. Replaced.
- **Loading new source types as plugins at runtime:** would run foreign code in the hub. Rejected.
- **Special cases for single sources (e.g. an exclusion list of identifiers):** contradicts the generic types. Rejected in favour of general options.

## Consequences

- A source that fits a type is added by configuration only, through the preview and approval.
- A source that fits no type needs a new source type in code and a release; afterwards, sources of that type are configuration again.
- KBL, VEC, QUDT and DPPO are seed entries of these types (see [ADR 0007](0007-migrate-built-in-sources-after-comparison.md)).
