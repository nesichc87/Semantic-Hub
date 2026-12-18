# ADR 0016: Unsupported data types are not guessed

- **Status:** Accepted
- **Date:** project principle since `v0.1.0`

## Context

The `iec61360` output maps the data types of a source to IEC 61360 data types. Many source types have no clear counterpart (e.g. complex types, or numeric XSD types whose IEC 61360 type depends on use), and some properties have no type at all.

## Decision

- In the `iec61360` format, only data types with a clear mapping are mapped (currently `xs:string` to `STRING` and `xs:boolean` to `BOOLEAN`). All other types are returned as `data_type: null`; the property itself is kept.
- In the `original` format, the type is kept as the source states it, as a type reference.
- The demo page shows `null` with a reason, so it is not mistaken for missing data.

## Alternatives considered

- **Mapping to the most likely type (e.g. `xs:decimal` to `REAL_MEASURE`):** looks complete, but can be wrong without anyone noticing. Rejected.
- **Dropping properties with unsupported types:** loses information that is in the source. Rejected.

## Consequences

- The `iec61360` output is correct where it is filled, but incomplete.
- Further mappings are added one by one, only where the meaning is clear.
