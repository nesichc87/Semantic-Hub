[← Back to README](../README.md)

# Semantic Sources

The Semantic Hub is intended to work with heterogeneous semantic resources.

## KBL (seed source, limited scope)

KBL is the first real semantic source. It is shipped as a seed source (`kbl` in `app/catalog/seed.json`) of the [generic XSD source type](#generic-xsd-source-type) and is available once an admin activates it on the page "Seed sources" or it is listed in `SEMANTIC_HUB_SEED_SOURCES` at the first start. Its configuration reproduces the former built-in KBL source: before that source was removed, both were compared for every named type of a local copy (104 complex and 19 simple types), with the same identifiers, names, descriptions, data types and properties, and with the same suggestions for sample queries; there was no difference. The source evaluates the KBL XSD v2.5 SR-1 schema (`https://ecad-wiki.prostep.org/specifications/kbl/v25-sr1/kbl2.5-sr1.xsd`), i.e. the type definitions, not KBL instance documents.

Semantic identifiers use the form `kbl:<TypeName>` for concepts and `kbl:<TypeName>:<ElementName>` for properties, e.g. `kbl:Component` and `kbl:Component:Part_number`.

**Supported:**

- named simple and complex XSD types
- complex type inheritance, including inherited elements; inherited elements come first
- simple types are returned as concepts without properties; the base of their restriction is kept as the concept's `data_type`, one level only (e.g. `kbl:SI_unit_name` → `xs:string`)
- exact, case-sensitive resolution of type names and of the properties of complex types, own and inherited (e.g. `kbl:Part:Part_number`)
- case-insensitive search of named types and properties for suggestions
- source provenance for concepts and properties

**Current limitations:**

- Only the XSD constructs listed above are supported. The goal is not to support every possible XSD structure.
- Types that cannot be resolved are not guessed. They are kept as a type reference (`original`) or returned with `data_type: null` (`iec61360`).
- Numeric XSD types are not mapped to an IEC 61360 data type, because the semantic context is missing.
- `definition` is `null` for KBL. The KBL XSD v2.5 SR-1 contains no descriptive documentation: its `xs:documentation` entries are exclusively reference hints on `IDREF`/`IDREFS` elements (e.g. "ref to External_reference"). These are not definitions; the seed entry therefore leaves `documentation` off.
- `unit` is `null` for KBL. The KBL schema does not define concrete units: types derived from `Value_with_unit` (e.g. `Numerical_value`) reference a `Unit` object via `xs:IDREF`, so the unit is only determined in a KBL instance document. Since the Semantic Hub evaluates the schema, not instance documents, no unit can be derived.
- The schema is loaded by the source worker when the source becomes active, through the file cache (see [Architecture](architecture.md#fetching-and-caching)), and then kept in memory.
- This is not a complete KBL implementation.

**License:** The header of the schema file states the MIT License, "Copyright © 2021 prostep ivip association". The seed entry states the license as "MIT (KBL, prostep ivip association)"; activating the source confirms it. No KBL data is included in this repository.

## VEC (seed source, limited scope)

VEC is the second real semantic source. It is shipped as a seed source (`vec` in `app/catalog/seed.json`) of the [generic RDF source type](#generic-rdf-source-type) and is available once an admin activates it on the page "Seed sources" or it is listed in `SEMANTIC_HUB_SEED_SOURCES` at the first start. Its configuration reproduces the former built-in VEC source: before that source was removed, both were compared for every class of a local copy, with the same identifiers, names, data types and properties, and with the same suggestions for sample queries; the only difference were empty descriptions (see below). It is integrated via the VEC 2.2.0 OWL ontology in Turtle (`https://ecad-wiki.prostep.org/specifications/vec/v220/vec-2.2.0-ontology.ttl`), not the VEC XSD. This keeps KBL (XSD-based) and the ontology-based sources (VEC, QUDT, DPPO) on their natural representation.

Semantic identifiers use the form `vec:<ClassName>` for concepts. Properties keep their ontology-native identifiers, e.g. `vec:PartVersion` and `vec:partVersionPartNumber`. Unlike KBL, property identifiers are therefore not composed from the concept name.

**Supported:**

- named OWL classes in the VEC namespace
- properties attached via `rdfs:domain`
- inherited properties via `rdfs:subClassOf`; inherited properties come first, starting with the most general base class
- definitions from `rdfs:comment` with the language tag `en` or without a tag, for classes and properties; leading and trailing whitespace is removed
- data types from `rdfs:range`; XSD ranges are normalized to the `xs:` prefix (e.g. `xs:string`)
- exact, case-sensitive class resolution
- case-insensitive search of class and property names for suggestions
- source provenance; for properties, `source_reference` points to the property resource itself

**Current limitations:**

- Only classes and properties can be resolved. Individuals and enumeration values are not resolvable as separate semantic identifiers.
- OWL restrictions (e.g. cardinalities) are not evaluated.
- Object properties have a class as range (e.g. `vec:AliasIdentification`); they are returned with `data_type: null` in the `iec61360` format.
- If a property has several ranges, the first one (sorted) is used.
- `unit` is not evaluated and currently `null`.
- Only English or untagged comments are used.
- Empty `rdfs:comment` literals are not used as definitions. The former built-in source returned them as an empty text; the seed source returns `null` instead (18 properties and 1 class in version 2.2.0) or, where a property also has a non-empty comment, that comment (1 property).
- The ontology is loaded by the source worker when the source becomes active, through the file cache (see [Architecture](architecture.md#fetching-and-caching)), and then kept in memory.
- This is not a complete VEC implementation.

**License:** The repository `prostep-ivip-e-V/vec` states that the VEC and the content of the ECAD wiki are published under the MIT License, unless stated otherwise for specific content; the ECAD wiki pages show a CC BY 4.0 notice, and the ontology file itself names no license. The seed entry states the license as "MIT (VEC, prostep ivip e.V.)"; activating the source confirms it. No VEC data is included in this repository.

An earlier student prototype mapping the VEC ontology to IEC 61360 served as a reference for the mapping of `rdfs:label`/`rdfs:comment`. Its fuzzy best-match resolution was intentionally not adopted: resolution remains exact, fuzzy matching is limited to suggestions.

## QUDT (seed source, limited scope)

QUDT is the third real semantic source. It is shipped as a seed source (`qudt` in `app/catalog/seed.json`) of the [generic RDF source type](#generic-rdf-source-type) and is available once an admin activates it on the page "Seed sources" or it is listed in `SEMANTIC_HUB_SEED_SOURCES` at the first start. Its configuration reproduces the former built-in QUDT source: before that source was removed, both were compared for every unit of a local copy, with the same names, descriptions, data types, properties and suggestions. The source reads the QUDT unit vocabulary in Turtle (`https://qudt.org/vocab/unit/`). The integration was checked against QUDT release 3.5.2 (2,932 units). QUDT publishes new releases regularly, so the content behind this URL can change.

Semantic identifiers use the form `qudt:unit:<LocalName>`, e.g. `qudt:unit:M` for `http://qudt.org/vocab/unit/M`.

```
GET /api/resolve/qudt%3Aunit%3AM?format=original
```

**Supported:**

- units (`qudt:Unit`) in the QUDT unit namespace; units are individuals, not classes
- name from `rdfs:label` with the language tag `en` or without a tag; regional variants such as `en-US` are ignored. If no such label exists (2 of 2,932 units in release 3.5.2), the local name is used (e.g. `M`).
- description from `qudt:plainTextDescription`, falling back to `dcterms:description`. In release 3.5.2, 823 units have a plain-text description and 2,438 a Dublin Core description; the fallback may contain LaTeX markup, which the web application shows as formulas (see [Development](development.md#frontend)).
- whitespace in names and descriptions is normalized, because line breaks and repeated spaces stem from the Turtle formatting
- exact, case-sensitive unit resolution
- case-insensitive search of local names and English or untagged labels for suggestions
- equivalences from `qudt:exactMatch` and `qudt:siExactMatch`, read in both directions. `qudt:siExactMatch` links units to the [SI Reference Point](#si-reference-point-seed-source-limited-scope): with both sources active, the overlap report shows 44 confirmed pairs for 43 SI units (`si:dalton` is matched by `qudt:unit:DA` and `qudt:unit:Da`). `qudt:unit:GM`/`si:gram` and `qudt:unit:ONE`/`si:one` remain candidates, because QUDT states no `qudt:siExactMatch` for them (checked in December 2026).
- unit values (option `unit`): symbol from `qudt:symbol`, quantity kind from `qudt:hasQuantityKind`, and the IEC 61360 code from `qudt:iec61360Code` as `specific_unit_id` with the classification system "IEC CDD". A value is used only if it is the only one. In the copy checked in December 2026 (2,932 units), 2,777 units have exactly one symbol, 1,889 exactly one IEC 61360 code and 2,030 exactly one quantity kind; `qudt:unit:A`, for example, has four quantity kinds, so its quantity kind is `null`.

**Current limitations:**

- Only units can be resolved. Quantity kinds are not supported yet.
- Further unit values such as the UCUM code or the conversion multiplier are not mapped. Units are returned as concepts without properties and with `data_type: null`.
- Only English or untagged literals are used for names and descriptions.
- Suggestions can return many results (e.g. 766 units for `metre`); the number of results is not limited yet. Results are ranked, so `qudt:unit:M` comes first for `metre` (exact match of its English label).
- The vocabulary (about 4 MB) is loaded by the source worker when the source becomes active, through the file cache (see [Architecture](architecture.md#fetching-and-caching)), and then kept in memory. Parsing took about 2.3 s in a local test.
- This is not a complete QUDT implementation.

**License:** According to the `dcterms:rights` statement in the vocabulary metadata, the QUDT ontologies are issued under CC BY 4.0. The metadata additionally states that UCUM tables, codes and definitions are subject to a separate license. The seed entry states the license as "CC BY 4.0 (QUDT); includes UCUM codes, © Regenstrief Institute, Inc. and The UCUM Organization"; activating the source confirms it. No QUDT data is included in this repository.

An earlier prototype accessed QUDT via a SPARQL endpoint. A file-based approach was chosen instead to keep the same source pattern as VEC and to resolve against a fixed release within a process. The prototype's fuzzy best-match resolution was not adopted.

## DPPO (seed source, limited scope)

DPPO (Digital Product Passport Ontology) is the fourth real semantic source. It is shipped as a seed source (`dppo` in `app/catalog/seed.json`) of the [generic RDF source type](#generic-rdf-source-type) and is available once an admin activates it on the page "Seed sources" or it is listed in `SEMANTIC_HUB_SEED_SOURCES` at the first start. Its configuration reproduces the former built-in DPPO source: before that source was removed, both were compared for every class of a local copy, with the same identifiers, names, descriptions, data types and properties, and with the same suggestions for sample queries. The ontology is published as five Turtle modules (`dpp-odp`, `dpp-core`, `dpp-info`, `dpp-comp`, `dpp-prov`) at `https://liusemweb.github.io/DPPO/ontology/<module>/0.1/<module>.ttl`; all modules are loaded into one RDF graph. The integration was checked against version 0.1 (26 classes). According to its authors, the ontology is under development and may still change considerably.

Semantic identifiers use the form `dppo:<module>:<LocalName>`, e.g. `dppo:dpp-core:ComponentDPP` for `http://w3id.org/dppo/ontology/dpp-core/ComponentDPP`. Properties use the same form, e.g. `dppo:dpp-odp:describes`.

**Supported:**

- named OWL classes in the five DPPO modules whose IRI has the form `<module>/<Name>` (`max_path_segments: 2`)
- properties attached via `rdfs:domain`, including inherited properties via `rdfs:subClassOf` across modules; inherited properties come first
- names from the local name of the class or property, as for VEC
- definitions from `rdfs:comment` with the language tag `en` or without a tag, for classes and properties; leading and trailing whitespace is removed
- data types from `rdfs:range`; XSD ranges are normalized to the `xs:` prefix
- exact, case-sensitive class resolution
- case-insensitive search of class and property names for suggestions
- source provenance; for properties, `source_reference` points to the property resource itself

**Current limitations:**

- Only classes and properties can be resolved.
- Properties whose domain is a blank node (e.g. `owl:unionOf`) are not listed at a class; they can be resolved on their own.
- IRIs with more path segments (version 0.1 contains an IRI with a version segment, `.../dpp-info/0.1/CompositionInformation`) are neither resolvable nor suggested; as a property range they are returned as the full IRI.
- Only English or untagged comments are used.
- In version 0.1, most properties have no `rdfs:range`, so they are returned with `data_type: null`.
- The modules are loaded by the source worker when the source becomes active, through the file cache (see [Architecture](architecture.md#fetching-and-caching)), and then kept in memory.
- This is not a complete DPPO implementation.

**License:** CC BY 4.0 since 30 June 2026 (repository `LiUSemWeb/DPPO`, branch `dev`, commit `9d32c91` "update license to CC by 4.0", which also updates `dcterms:license` in all five module files). The published copies under `liusemweb.github.io` still name the older license link (checked 15 December 2026). The seed entry states the license as "CC BY 4.0 (Digital Product Passport Ontology, LiUSemWeb/DPPO)"; activating the source confirms it. No DPPO data is included in this repository.

## SI Reference Point (seed source, limited scope)

The SI Reference Point of the BIPM is the fifth real semantic source. It is shipped as a seed source (`si` in `app/catalog/seed.json`) of the [generic RDF source type](#generic-rdf-source-type) and is available once an admin activates it on the page "Seed sources" or it is listed in `SEMANTIC_HUB_SEED_SOURCES` at the first start. The source reads the named units of the SI Reference Point in Turtle (`https://si-digital-framework.org/SI/units`). The integration was checked against version 1.0.0 of the knowledge model (last update 10 June 2026): 45 units, the 31 SI units and the 14 non-SI units accepted for use with the SI, as listed on the page of the SI Reference Point.

Semantic identifiers use the form `si:<LocalName>`, e.g. `si:metre` for `https://si-digital-framework.org/SI/units/metre` or `si:degreeCelsius`.

```
GET /api/resolve/si%3Ametre?format=original
```

**Supported:**

- units of the types `si:SIBaseUnit`, `si:SISpecialNamedUnit`, `si:nonSIUnit` and `si:MeasurementUnit` (e.g. `gram`) in the namespace `https://si-digital-framework.org/SI/units/`
- name from `skos:prefLabel` with the language tag `en` or without a tag (the vocabulary also has French labels)
- exact, case-sensitive unit resolution
- case-insensitive search of local names and English labels for suggestions
- unit values (option `unit`): symbol from `si:hasSymbol` and quantity kind from `si:isUnitOfQtyKind`, e.g. `A` and `https://si-digital-framework.org/quantities/ELCU` for `si:ampere`

**Current limitations:**

- Descriptions are `null`. The units carry no description themselves; the defining texts belong to separate definition resources (`si:hasDefinition`), often several per unit for historical definitions. The generic RDF source type only reads predicates of the concept itself.
- Prefixes and unit expressions are not mapped. Units are returned as concepts without properties and with `data_type: null`.
- The vocabulary itself states no equivalences to other sources. The link to QUDT comes from QUDT (`qudt:siExactMatch`, see [QUDT](#qudt-seed-source-limited-scope)); the overlap report shows it as confirmed pairs when both sources are active.
- This is not a complete implementation of the SI Reference Point.

**License:** The vocabulary states `https://creativecommons.org/licenses/by/3.0/igo/` as its license ("licensed under CC-BY-3.0-IGO") and asks users to credit the ontology IRI and to link to the license; the repository `TheBIPM/SI_Digital_Framework` names the same license. The seed entry states the license as "CC BY 3.0 IGO (BIPM, SI Reference Point)"; activating the source confirms it. No SI data is included in this repository.

## Generic RDF source type

A source can also be defined by configuration only, without source-specific code. The generic RDF source type (`app/sources/generic/`) reads Turtle, JSON-LD or RDF/XML. `create_source` builds it from a catalog entry of the form `{"type": "rdf", "config": {...}}`. The seed sources QUDT, DPPO, VEC and SI use it.

**Configuration (main options):**

- `id`, `prefix`, `namespace`, `locations`, `format` (`turtle`, `json-ld` or `xml`), `license`
- `prefixes`: prefixes for the predicates and types used in the configuration
- `types`: only subjects with one of these `rdf:type`s become concepts
- `label`, `description`: predicates for names and definitions, in order of priority
- `languages` (default: English, then language-neutral), `language_order` (`strict` or `merged`), `whitespace` (`normalize` or `strip`)
- `name_from`: `label`, `label_or_local` or `local_name`
- `id_separators`: e.g. `{"/": ":"}` to turn IRI path segments into identifier segments
- `max_path_segments`: e.g. `2` to accept only IRIs with at most that many path segments after the namespace; deeper IRIs are neither concepts nor shortened to identifiers (DPPO: `<module>/<Name>`, which skips IRIs with a version segment)
- `properties`: predicates for domain, superclass, range and description, used to collect inherited properties. With this option, the properties of the namespace can also be resolved and suggested: every subject typed as `rdf:Property`, `owl:ObjectProperty`, `owl:DatatypeProperty` or `owl:AnnotationProperty` or with a domain. If a concept has the same identifier, the concept is returned.
- `compact`: short forms for IRIs of other namespaces, e.g. XSD to `xs:`
- `equivalence`, `code_links`: equivalences to other sources, e.g. `owl:sameAs`, or literal codes such as `qudt:ucumCode "m"` to `ucum:m`
- `unit`: predicates for the values of units of measurement (`symbol`, `quantity_kind`, `specific_unit_id`) and a fixed `classification_system` that names the system of `specific_unit_id`. A value is used only if the predicates give exactly one value for a concept, the classification system only together with an ID. With `unit`, every concept of the source is a unit; without it, `unit` is `null`.

**Design notes:**

- Predicates are full IRIs or prefixed names. They are evaluated as single predicates, never as SPARQL, so a configuration cannot inject queries. Unknown options and unresolvable predicates are rejected.
- Data is read through an injected fetch function. Loading errors are not cached.
- `resolve` is exact and case-sensitive. Suggestions are ranked like those of the other sources.

**Current limitations:**

- Property paths and query-based descriptions are not supported.
- Full IRIs are not accepted as identifiers.

## Generic XSD source type

An XML Schema can also be added by configuration only. The generic XSD source type (`app/sources/generic/xsd.py`) is built by `create_source` from a catalog entry of the form `{"type": "xsd", "config": {...}}`. The seed source KBL uses it.

**Configuration:**

- `id`, `prefix` (for the target namespace of the main schema), `location` (the main schema), `license`
- `kinds`: which named global types become concepts (`complexType`, `simpleType`; default both)
- `documentation`: take descriptions from `xs:annotation/xs:documentation` (default off)
- `follow`: also load schemas referenced by `xs:include` and `xs:import` (default off)
- `import_prefixes`: prefixes for the target namespaces of imported schemas

**Behaviour:**

- Complex types list their elements as properties, including elements inherited via `complexContent/extension`; inherited properties come first. Property identifiers have the form `<type id>:<element name>`, as for KBL, and can be resolved and suggested; the provenance names the type. Elements without a name (`ref=...`) are skipped.
- Simple types report the base of their restriction as data type, one level only.
- Type names are kept as written in the schema (e.g. `xs:string`).
- XML is parsed with defusedxml; documents with a DTD are rejected. Invalid or forbidden documents are reported as an unavailable source.
- Relative `schemaLocation` values are resolved against the referencing schema. Each schema is loaded once. A failing include or import is skipped and logged.

**Current limitations:**

- Imported namespaces without an entry in `import_prefixes` are loaded but not resolvable.
- Restriction chains of simple types are not followed to the built-in base type.

## Generic table source type

A table with one row per concept (Excel `.xlsx` or CSV) can also be added by configuration only. The generic table source type (`app/sources/generic/table.py`) is built by `create_source` from a catalog entry of the form `{"type": "table", "config": {...}}`. No seed source uses it; table sources are added through the source catalog (see [REST API](api.md#source-catalog)).

**Configuration:**

- `id`, `prefix`, `location`, `format` (`xlsx` or `csv`), `license`
- `sheet`: worksheet name (xlsx only; default: first sheet)
- `header_row`: row with the column headers, counted from 1 (default 1)
- `delimiter`: one character (csv only; default: detected)
- `columns`: header texts of the columns for `id` (required), `name`, `description` and `equivalence`

**Behaviour:**

- The identifier is taken from the `id` column and only stripped, so codes stay exactly as in the source. Names and descriptions are whitespace-normalized; without a name, the identifier is used.
- Rows without an identifier are skipped. For duplicate identifiers the first row applies; the others are skipped and logged.
- The equivalence column may hold several entries separated by spaces or `;`.
- CSV must be UTF-8. Whole numbers in Excel cells are read without `.0`.
- An xlsx file is rejected if its declared unpacked size exceeds 100 MB. XML inside xlsx files is parsed by openpyxl using defusedxml.
- An unusable table (unknown column or sheet, header row outside the table, no rows, more than 200,000 rows, invalid file) is reported as an unavailable source.

**Current limitations:**

- Merged cells and multi-row headers are not supported.
- The unpacked size check relies on the sizes declared in the ZIP directory.

## ECLASS (under evaluation)

The use of the ECLASS 16.0 Asset is being evaluated. The integration approach and the licensing conditions are still to be clarified. ECLASS data will not be included in this repository unless the license permits it.

## Mock (development and testing)

A mock source (`mock:` prefix) is used for development and testing. It returns a minimal concept of the internal semantic model.
