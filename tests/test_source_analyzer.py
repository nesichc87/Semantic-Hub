import pytest
from rdflib import Graph

from app.sources.generic.analyzer import (
    describe_rdf,
    source_id_from_location,
    suggest_rdf_config,
)
from app.sources.generic.config_schema import RDFSourceConfig
from app.sources.generic.rdf import GenericRDFSource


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
