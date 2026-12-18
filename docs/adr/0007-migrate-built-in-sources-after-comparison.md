# ADR 0007: Replace built-in sources only after a comparison test

- **Status:** Accepted (implemented for QUDT, DPPO, VEC and KBL)
- **Date:** 2026-11-13

## Context

KBL, VEC, QUDT and DPPO were first integrated with source-specific code. With the generic source types (see [ADR 0008](0008-generic-source-types-as-configuration.md)), each of them can be described by configuration alone. Users of the existing identifiers should not notice the change.

## Decision

- Each built-in source is replaced separately by a seed entry of a generic source type.
- Before the built-in source is removed, a comparison test checks for every concept of a local copy of the real data that both give the same identifiers, names, descriptions, data types and properties, and the same suggestions for sample queries.
- Comparison tests read the real data from a local folder named by an environment variable and are skipped without it. Source data is not added to the repository; CI does not run these tests.
- Deliberate differences are documented. For VEC, empty comments now give no description instead of an empty text.

## Alternatives considered

- **Replace all sources at once:** too risky; a difference would be hard to trace. Rejected.
- **Add licensed source files to the repository for the tests:** only possible for some sources and adds licensing duties. Rejected.

## Consequences

- During the migration, built-in and generic sources existed side by side, with their identifiers and prefixes reserved.
- After the migration, the comparison tests were removed together with the built-in sources; tests with real data remain for the seed entries and are also skipped without the local folder.
