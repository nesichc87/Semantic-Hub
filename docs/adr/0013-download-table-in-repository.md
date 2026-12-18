# ADR 0013: Download table as a file in the repository

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

A JSON-LD context names the namespaces it uses. For some namespaces, the namespace URL does not deliver a machine-readable file, so the context analysis needs to know where the file can be fetched.

## Decision

- The download table is a file in the repository (`app/catalog/downloads.json`): namespace, name, location and optionally a format and a license note. It is only read; changes come with a release.
- Catalog entries and seed entries also serve as signposts when a namespace is looked up. The table only adds namespaces for which there is no source yet.
- Entries are added only with a checked location and a documented license note. The license note is shown, never taken over.

## Alternatives considered

- **Table in the database, maintained by admins:** another page to maintain, for what is only a signpost; admins can add sources through the preview anyway. Rejected.
- **File plus database:** two places for the same information. Rejected.
- **Only catalog and seed entries:** namespaces without a source could not be found. Rejected.

## Consequences

- The table is shipped empty; entries follow in their own commits.
- Only RDF configurations carry a namespace, so XSD and table sources are found only through the table.
