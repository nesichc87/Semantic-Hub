import pytest
from rdflib import Graph

from app.sources.generic.analyzer import (
    describe_rdf,
    describe_table,
    describe_xsd,
    find_header_row,
    sample_entry,
    source_id_from_location,
    suggest_columns,
    suggest_rdf_config,
    suggest_table_config,
    suggest_xsd_config,
)
from app.sources.generic.config_schema import (
    RDFSourceConfig,
    TableSourceConfig,
    XSDSourceConfig,
)
from app.sources.generic.rdf import GenericRDFSource
from app.sources.generic.table import TableData


RDFS = "http://www.w3.org/2000/01/rdf-schema#"
OWL = "http://www.w3.org/2002/07/owl#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
DCTERMS = "http://purl.org/dc/terms/"
QUDT = "http://qudt.org/schema/qudt/"

LOCATION = "https://example.org/files/vocab.ttl"

ONTOLOGY = """
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix ex: <https://example.org/vocab#> .
@prefix other: <https://other.example/> .

ex:Wire a owl:Class ;
    rdfs:label "Wire"@en ;
    skos:definition "A conductor."@en ;
    rdfs:comment "Used in harnesses."@en .
ex:Cable a owl:Class ;
    rdfs:label "Cable"@en .
ex:Plain a owl:Class .
ex:hasLength a owl:DatatypeProperty ;
    rdfs:label "has length" .
ex:hasPart a owl:ObjectProperty ;
    rdfs:label "has part" .
ex:hasColor a owl:ObjectProperty .
other:Thing a owl:Class ;
    rdfs:label "Thing" .
"""

UNITS = """
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix qudt: <http://qudt.org/schema/qudt/> .
@prefix unit: <http://qudt.org/vocab/unit/> .

unit:M a qudt:Unit, qudt:DerivedUnit ;
    rdfs:label "Metre"@en ;
    qudt:plainTextDescription "Base unit of length."@en ;
    dcterms:description "$m$"@en .
unit:KiloGM a qudt:Unit ;
    rdfs:label "Kilogram"@en ;
    dcterms:description "Base unit of mass."@en .
"""

UNBOUND = """
<https://example.org/plain#A> a <http://www.w3.org/2002/07/owl#Class> .
<https://example.org/plain#B> a <http://www.w3.org/2002/07/owl#Class> .
"""

WITH_PROPERTIES = """
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix ex: <https://example.org/vocab#> .

ex:Wire a owl:Class ;
    rdfs:label "Wire"@en ;
    owl:equivalentClass ex:Conductor ;
    skos:exactMatch <https://other.example/Wire> .
ex:Conductor a owl:Class .
ex:length a owl:DatatypeProperty ;
    rdfs:domain ex:Wire ;
    rdfs:range xsd:double ;
    skos:definition "Length of the wire."@en .
"""

SCHEMA_STYLE = """
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix schema: <https://schema.org/> .

schema:Thing a rdfs:Class ;
    rdfs:label "Thing" .
schema:name a rdf:Property ;
    schema:domainIncludes schema:Thing ;
    schema:rangeIncludes schema:Text ;
    rdfs:comment "The name of the item." .
"""


def parse(text: str) -> Graph:
    graph = Graph()
    graph.parse(data=text, format="turtle")
    return graph


def test_suggests_classes_with_labels_and_descriptions():
    config = suggest_rdf_config(parse(ONTOLOGY), LOCATION, "turtle")

    assert config == {
        "id": "vocab",
        "prefix": "ex:",
        "namespace": "https://example.org/vocab#",
        "locations": [LOCATION],
        "format": "turtle",
        "prefixes": {"owl": OWL, "rdfs": RDFS, "skos": SKOS},
        "types": ["owl:Class"],
        "label": ["rdfs:label"],
        "description": ["skos:definition", "rdfs:comment"],
        "name_from": "label_or_local",
    }


def test_suggested_config_is_valid_and_finds_all_classes():
    config = suggest_rdf_config(parse(ONTOLOGY), LOCATION, "turtle")
    source = GenericRDFSource(
        RDFSourceConfig.model_validate(config), lambda location, fmt: ONTOLOGY.encode()
    )

    assert source.semantic_ids() == ["ex:Cable", "ex:Plain", "ex:Wire"]


def test_uses_most_frequent_type_and_prefers_plain_text_description():
    config = suggest_rdf_config(parse(UNITS), "https://qudt.org/vocab/unit/", "turtle")

    assert config["id"] == "unit"
    assert config["prefix"] == "unit:"
    assert config["namespace"] == "http://qudt.org/vocab/unit/"
    assert config["types"] == ["qudt:Unit"]
    assert config["description"] == ["qudt:plainTextDescription", "dcterms:description"]
    assert config["prefixes"] == {"dcterms": DCTERMS, "qudt": QUDT, "rdfs": RDFS}


def test_given_id_and_prefix_are_kept():
    config = suggest_rdf_config(
        parse(ONTOLOGY), LOCATION, "turtle", source_id="my-vocab", prefix="mv:"
    )

    assert config["id"] == "my-vocab"
    assert config["prefix"] == "mv:"


def test_without_bound_prefix_and_labels_uses_id_and_local_names():
    config = suggest_rdf_config(parse(UNBOUND), "https://example.org/plain.ttl", "turtle")

    assert config["prefix"] == "plain:"
    assert config["label"] == []
    assert config["name_from"] == "local_name"


def test_graph_without_typed_subjects_is_rejected():
    with pytest.raises(ValueError, match="No typed concepts"):
        suggest_rdf_config(Graph(), LOCATION, "turtle")


@pytest.mark.parametrize(
    "location, expected",
    [
        ("https://example.org/dpp-core.ttl", "dpp-core"),
        ("https://qudt.org/vocab/unit/", "unit"),
        ("https://example.org/kbl2.5-sr1.xsd", "kbl2.5-sr1"),
        ("https://example.org/My%20Vocab.TTL", "my-vocab"),
        ("https://example.org/_draft.ttl?v=1", "draft"),
        ("https://example.org/", "source"),
    ],
)
def test_source_id_from_location(location, expected):
    assert source_id_from_location(location) == expected


def test_suggests_equivalence_properties_and_compact_names():
    config = suggest_rdf_config(parse(WITH_PROPERTIES), LOCATION, "turtle")

    assert config["equivalence"] == ["owl:equivalentClass", "skos:exactMatch"]
    assert config["properties"] == {
        "domain": "rdfs:domain",
        "superclass": "rdfs:subClassOf",
        "range": "rdfs:range",
        "description": "skos:definition",
    }
    assert config["compact"] == {"http://www.w3.org/2001/XMLSchema#": "xs:"}


def test_suggested_properties_are_resolved_by_the_source():
    config = suggest_rdf_config(parse(WITH_PROPERTIES), LOCATION, "turtle")
    source = GenericRDFSource(
        RDFSourceConfig.model_validate(config), lambda location, fmt: WITH_PROPERTIES.encode()
    )

    concept = source.resolve("ex:Wire")

    assert [p.data_type for p in concept.properties] == ["xs:double"]
    assert [p.description for p in concept.properties] == ["Length of the wire."]


def test_suggests_schema_org_style_properties():
    config = suggest_rdf_config(parse(SCHEMA_STYLE), LOCATION, "turtle")

    assert config["types"] == ["rdfs:Class"]
    assert config["properties"] == {
        "domain": "schema:domainIncludes",
        "superclass": "rdfs:subClassOf",
        "range": "schema:rangeIncludes",
        "description": "rdfs:comment",
    }


DESCRIBED = """
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix ex: <https://example.org/vocab#> .
@prefix other: <https://other.example/> .

<https://example.org/vocab> a owl:Ontology ;
    dcterms:license <https://creativecommons.org/licenses/by/4.0/> ;
    dcterms:rights "CC BY 4.0, see website" .
ex:A a owl:Class .
ex:B a owl:Class .
ex:p a owl:ObjectProperty .
other:X a owl:Class .
"""


def test_describe_rdf_counts_types_namespaces_and_finds_licenses():
    info = describe_rdf(parse(DESCRIBED), "https://example.org/vocab#")

    assert info == {
        "triples": 7,
        "top_types": [
            {"type": "owl:Class", "count": 2},
            {"type": "owl:ObjectProperty", "count": 1},
        ],
        "other_namespaces": [
            {"namespace": "https://example.org/", "count": 1},
            {"namespace": "https://other.example/", "count": 1},
        ],
        "licenses_in_file": [
            "CC BY 4.0, see website",
            "https://creativecommons.org/licenses/by/4.0/",
        ],
    }


WIRES_XSD = b"""<?xml version="1.0"?>
<!-- Example schema. Licensed under the MIT License. -->
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:w="urn:wires" xmlns:u="urn:units"
           targetNamespace="urn:wires">
  <xs:include schemaLocation="parts.xsd"/>
  <xs:import namespace="urn:units" schemaLocation="https://example.org/units.xsd"/>
  <xs:import namespace="urn:other"/>
  <xs:complexType name="Wire"/>
</xs:schema>"""

PLAIN_XSD = b"""<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns="urn:plain" targetNamespace="urn:plain">
  <xs:complexType name="A"/>
</xs:schema>"""


def test_suggests_xsd_config_with_follow_and_import_prefixes():
    location = "https://example.org/wires.xsd"

    config = suggest_xsd_config(WIRES_XSD, location)

    assert config == {
        "id": "wires",
        "prefix": "w:",
        "location": location,
        "follow": True,
        "import_prefixes": {"urn:units": "u:"},
    }
    XSDSourceConfig.model_validate(config)


def test_suggests_plain_xsd_config_without_bound_prefix():
    location = "https://example.org/plain.xsd"

    assert suggest_xsd_config(PLAIN_XSD, location) == {
        "id": "plain",
        "prefix": "plain:",
        "location": location,
        "follow": False,
    }


def test_describe_xsd_lists_references_and_license_hints():
    assert describe_xsd(WIRES_XSD) == {
        "target_namespace": "urn:wires",
        "references": [
            {"kind": "include", "namespace": None, "schema_location": "parts.xsd"},
            {
                "kind": "import",
                "namespace": "urn:units",
                "schema_location": "https://example.org/units.xsd",
            },
            {"kind": "import", "namespace": "urn:other", "schema_location": None},
        ],
        "licenses_in_file": ["<!-- Example schema. Licensed under the MIT License. -->"],
    }


@pytest.mark.parametrize(
    "raw",
    [
        b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]>'
        b'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"/>',
        b"<root/>",
        b"not xml",
    ],
)
def test_invalid_or_forbidden_xsd_is_rejected(raw):
    with pytest.raises(ValueError, match="XML schema"):
        suggest_xsd_config(raw, "https://example.org/x.xsd")


def test_find_header_row_skips_notes_above_the_header():
    rows = [
        ["Note: example table", "", ""],
        ["Nr", "Code", "Name"],
        ["1", "m", "Metre"],
    ]

    assert find_header_row(rows) == 2


def test_find_header_row_takes_first_row_of_a_plain_table():
    assert find_header_row([["Code", "Name"], ["m", "Metre"]]) == 1


def test_find_header_row_of_single_column_table_is_first_row():
    assert find_header_row([["Code"], ["m"], ["kg"]]) == 1


def test_find_header_row_of_empty_table_is_rejected():
    with pytest.raises(ValueError, match="empty"):
        find_header_row([[], ["", ""]])


def test_suggest_columns_maps_german_headers():
    header = ["Nr", "Code", "Bezeichnung", "Definition", "Gleich wie"]
    body = [
        ["1", "m", "Meter", "Basiseinheit der Länge", "http://qudt.org/vocab/unit/M"],
        ["2", "kg", "Kilogramm", "Basiseinheit der Masse", ""],
        ["3", "s", "Sekunde", "", ""],
    ]

    assert suggest_columns(header, body) == {
        "id": "Code",
        "name": "Bezeichnung",
        "description": "Definition",
        "equivalence": "Gleich wie",
    }


def test_suggest_columns_uses_description_as_name_if_no_name_column():
    header = ["Row", "UCUM_CODE", "Description"]
    body = [["1", "m", "metre"], ["2", "g", "gram"]]

    assert suggest_columns(header, body) == {"id": "UCUM_CODE", "name": "Description"}


def test_suggest_columns_does_not_guess_an_identifier_from_duplicates():
    header = ["Group", "Value"]
    body = [["a", "1"], ["a", "1"]]

    assert suggest_columns(header, body) == {}


def test_suggest_columns_does_not_take_running_numbers_as_identifier():
    header = ["Number", "Label"]
    body = [["1", "x"], ["2", "y"]]

    assert suggest_columns(header, body) == {"name": "Label"}


UNITS_TABLE = TableData(
    rows=[
        ["Copyright 2024 Example Org. All rights reserved.", "", ""],
        ["Code", "Name", "Notes"],
        ["m", "Metre", ""],
        ["kg", "Kilogram", "base unit"],
        ["", "", ""],
    ],
    sheets=[],
)


def test_suggests_csv_table_config_with_header_and_columns():
    location = "https://example.org/units.csv"

    config = suggest_table_config(UNITS_TABLE, location, "csv")

    assert config == {
        "id": "units",
        "prefix": "units:",
        "location": location,
        "format": "csv",
        "header_row": 2,
        "columns": {"id": "Code", "name": "Name"},
    }
    TableSourceConfig.model_validate(config)


def test_xlsx_table_config_names_the_first_sheet():
    data = TableData(rows=[["Code", "Name"], ["m", "Metre"]], sheets=["Units", "Info"])

    config = suggest_table_config(data, "https://example.org/units.xlsx", "xlsx")

    assert config["sheet"] == "Units"
    assert config["header_row"] == 1


def test_given_table_settings_are_kept():
    config = suggest_table_config(
        UNITS_TABLE,
        "https://example.org/units.csv",
        "csv",
        header_row=2,
        delimiter=";",
        columns={"id": "Name"},
    )

    assert config["header_row"] == 2
    assert config["delimiter"] == ";"
    assert config["columns"] == {"id": "Name"}


def test_header_row_outside_the_table_is_rejected():
    with pytest.raises(ValueError, match="outside"):
        suggest_table_config(UNITS_TABLE, "https://example.org/units.csv", "csv", header_row=10)


def test_describe_table_lists_columns_with_examples_and_license_hints():
    assert describe_table(UNITS_TABLE, 2) == {
        "sheets": [],
        "header_row": 2,
        "columns": [
            {"name": "Code", "examples": ["m", "kg"]},
            {"name": "Name", "examples": ["Metre", "Kilogram"]},
            {"name": "Notes", "examples": ["base unit"]},
        ],
        "row_count": 2,
        "licenses_in_file": ["Copyright 2024 Example Org."],
    }


def test_sample_entry_counts_concepts_and_lists_examples():
    config = suggest_rdf_config(parse(ONTOLOGY), LOCATION, "turtle")

    sample = sample_entry({"type": "rdf", "config": config}, lambda location, fmt: ONTOLOGY.encode())

    assert sample == {
        "concepts": 3,
        "examples": [
            {"semantic_id": "ex:Cable", "name": "Cable", "description": None, "properties": 0},
            {"semantic_id": "ex:Plain", "name": "Plain", "description": None, "properties": 0},
            {
                "semantic_id": "ex:Wire",
                "name": "Wire",
                "description": "A conductor.",
                "properties": 0,
            },
        ],
    }


def test_sample_entry_counts_properties():
    config = suggest_rdf_config(parse(WITH_PROPERTIES), LOCATION, "turtle")

    sample = sample_entry(
        {"type": "rdf", "config": config}, lambda location, fmt: WITH_PROPERTIES.encode()
    )

    assert [example["properties"] for example in sample["examples"]] == [0, 1]


TABLE_ENTRY = {
    "type": "table",
    "config": {
        "id": "t",
        "prefix": "t:",
        "location": "https://example.org/t.csv",
        "format": "csv",
        "columns": {"id": "Code", "name": "Name", "description": "Definition"},
    },
}

TEN_ROWS = (
    "Code;Name;Definition\n"
    + "".join(f"c{i:02d};Name {i};{'x' * 200 if i == 0 else 'short'}\n" for i in range(10))
).encode("utf-8")


def test_sample_entry_shows_first_eight_and_shortens_descriptions():
    sample = sample_entry(TABLE_ENTRY, lambda location, fmt: TEN_ROWS)

    assert sample["concepts"] == 10
    assert len(sample["examples"]) == 8
    assert sample["examples"][-1]["semantic_id"] == "t:c07"
    assert sample["examples"][0]["description"] == "x" * 160 + "…"
    assert sample["examples"][1]["description"] == "short"


def test_sample_entry_rejects_invalid_entry():
    with pytest.raises(ValueError):
        sample_entry({"type": "unknown", "config": {}}, lambda location, fmt: b"")


def test_sample_entry_passes_on_unusable_data():
    entry = {
        "type": "table",
        "config": {**TABLE_ENTRY["config"], "columns": {"id": "Missing"}},
    }

    with pytest.raises(RuntimeError, match="Column"):
        sample_entry(entry, lambda location, fmt: TEN_ROWS)


NOISY_RIGHTS = '''
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix ex: <https://example.org/vocab#> .

<https://example.org/vocab> dcterms:rights """
  Licensed   under
  CC BY 4.0.
  """ .
ex:A a owl:Class .
'''


def test_describe_rdf_normalizes_whitespace_in_license_hints():
    info = describe_rdf(parse(NOISY_RIGHTS), "https://example.org/vocab#")

    assert info["licenses_in_file"] == ["Licensed under CC BY 4.0."]


def test_describe_table_normalizes_whitespace_in_license_hints():
    data = TableData(
        rows=[["Copyright  2024   Example Org.", ""], ["Code", "Name"], ["m", "Metre"]],
        sheets=[],
    )

    assert describe_table(data, 2)["licenses_in_file"] == ["Copyright 2024 Example Org."]
