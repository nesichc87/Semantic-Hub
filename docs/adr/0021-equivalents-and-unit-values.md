# ADR 0021: Equivalents and unit values in the internal model

- **Status:** Accepted
- **Date:** 2026-12-21

## Context

Sources such as QUDT state equivalences to other sources (e.g. `qudt:siExactMatch` to the SI Reference Point) and values of units of measurement (symbol, quantity kind, IEC 61360 code). Until now, equivalences were only used in the overlap report, and unit values were not read at all. The resolved concept and both output formats contained neither.

The AAS specifications describe both: a concept description has the attribute `isCaseOf`, a reference to an external definition the concept is compatible with (IDTA-01001), and units of measurement are described with the data specification `DataSpecificationUoM` (IDTA-01003-b), with `symbol`, `quantityId` (0..1), `specificUnitID` and `classificationSystem` among its attributes.

## Decision

- The internal model gets two fields at the end of `SemanticConcept`: `equivalents` (list, empty by default) and `unit` (a new model `SemanticUnit` with `symbol`, `quantity_kind`, `specific_unit_id` and `classification_system`, or `None`).
- The `iec61360` format gets `is_case_of` and `unit` (a new output model `IEC61360Unit` with `symbol`, `quantity_id`, `specific_unit_id` and `classification_system`), named after the AAS specifications. The `original` format returns `equivalents` and `unit` as the source states them. There is no new format and no source-specific code.
- The generic RDF source type fills `equivalents` from `equivalence` and `code_links`, the table type from its equivalence column. Unit values come from a new general option `unit` of the RDF type.
- A unit value is used only if the source gives exactly one value for it; otherwise it is `null`. This follows [ADR 0016](0016-unsupported-types-as-null.md) and the cardinality 0..1 of `quantityId`.
- The IEC 61360 code of QUDT (`qudt:iec61360Code`) becomes `specific_unit_id`. Its classification system ("IEC CDD") is not stated in the data and is configured as a fixed text; it is set only together with an ID.

## Alternatives considered

- **Flat fields on the concept** (e.g. `symbol` and `quantity_kind` directly on `SemanticConcept` and `IEC61360Concept`): simpler, but every concept, including classes without units, would carry unit fields, and values of the two data specifications would be mixed. Not chosen.
- **A new output format `aas`** with a concept description and embedded data specifications: closest to the specifications, but it would add a formatter for a special case and leave the concept of one internal model and one formatter per format. Not chosen.
- **The IEC 61360 code as an entry of `is_case_of`:** needs no new fields, but a code in a classification system is not an equivalence to an external definition. Not chosen.
- **Leaving the IEC 61360 code out:** smallest change, but the IEC identifier of the unit would be missing in an IEC 61360-oriented output. Not chosen.

## Consequences

- `GET /api/resolve` returns the equivalents and unit values in both formats; the search page of the frontend and the demo page show them.
- The output follows the names of the specifications but is not a concept description of the AAS and does not claim conformance.
- For many QUDT units the quantity kind is `null`, because QUDT states several quantity kinds for them (e.g. four for `qudt:unit:A`). The SI Reference Point states one quantity kind for `si:ampere`.
- An equivalence is shown only on the side of the source that states it: `qudt:unit:A` points to the SI unit, `si:ampere` has no equivalents. The overlap report shows the link for both sources.
