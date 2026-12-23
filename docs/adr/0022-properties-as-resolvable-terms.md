# ADR 0022: Properties as resolvable terms

- **Status:** Accepted
- **Date:** 2026-12-22 (order of suggestions 2026-12-23)

## Context

A resolved class lists its properties with their identifiers, but resolving such an identifier answered 404, because only classes, units and named types were indexed. In the AAS, a concept description defines the semantics of a property or of other elements (IDTA-01001), so looking up the `semanticId` of a property is a main use of the hub.

Counted in the shipped sources: 545 classes and 1,319 properties in VEC 2.2.0, 123 named types and 892 properties (including inherited ones) in KBL 2.5 SR-1, 26 classes and 26 properties in DPPO 0.1.

## Decision

- **Model:** a property is returned as a `SemanticConcept` with its name, description and data type and without properties. There are no new fields. The values are built by the same code as the entry at the class, so both always agree.
- **RDF:** with the option `properties`, every subject of the namespace that is typed as a property (`rdf:Property`, `owl:ObjectProperty`, `owl:DatatypeProperty`, `owl:AnnotationProperty`) or has a domain can be resolved. There is no new option.
- **XSD:** `<type id>:<element name>` can be resolved for own and inherited elements of complex types.
- **Precedence:** if a concept and a property have the same identifier, the concept is returned. Resolution stays exact (see [ADR 0015](0015-exact-resolve-fuzzy-suggest.md)).
- **Suggestions:** properties are suggested after all matching concepts of all sources, among themselves in the levels of [ADR 0014](0014-unified-ranking-of-suggestions.md).
- **Overlap report:** an equivalence that points to a property is confirmed; properties are not compared by name.

## Alternatives considered

- **Only the RDF properties that are listed at a class:** smallest change, but 13 of the 26 DPPO properties would be missing, e.g. those without a domain. Rejected.
- **Properties after concepts only within the same level:** for `part`, 36 KBL properties named `Part` would come before classes such as `vec:PartVersion`, and only the first ten suggestions are shown. Rejected.
- **No suggestions for properties:** their identifiers would have to be known. Rejected.
- **Properties as candidates in the overlap report:** between VEC, KBL and DPPO, the candidates would grow from 37 to 119; only 4 of the new ones are pairs of two properties, the others compare a class with a property. Rejected.

## Consequences

- Every property shown at a class of VEC, KBL or DPPO can be resolved, on the search page by clicking it.
- For general search terms, properties can be far down the list of suggestions.
- `unit` stays `null` for properties: the KBL and VEC schemas leave the unit to the instance document.
- The number of concepts reported for a source does not include properties.
