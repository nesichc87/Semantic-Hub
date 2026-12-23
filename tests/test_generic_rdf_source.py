import pytest

from app.models.semantic import SemanticUnit
from app.registry.overlaps import overlap_report
from app.sources.generic.config_schema import RDFSourceConfig
from app.sources.generic.rdf import GenericRDFSource
from app.sources.ranking import EXACT, SUBSTRING


TTL = b"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix ex: <https://example.org/vocab/> .
@prefix t: <https://example.org/types/> .

ex:Metre a t:Unit ;
    rdfs:label "metre"@en, "Meter"@de ;
    rdfs:comment "Length   unit\\n  of the SI."@en .

ex:Thing a t:Other ;
    rdfs:label "thing"@en .
"""

LOCATION = "https://example.org/vocab.ttl"


class FakeFetch:
    def __init__(self, data: bytes, failures: int = 0):
        self.data = data
        self.failures = failures
        self.calls = []

    def __call__(self, location: str, fmt: str) -> bytes:
        self.calls.append((location, fmt))
        if self.failures:
            self.failures -= 1
            raise RuntimeError("source unavailable")
        return self.data


def make_source(fetch, **overrides):
    raw = {
        "id": "example",
        "prefix": "ex:",
        "namespace": "https://example.org/vocab/",
        "locations": [LOCATION],
        "format": "turtle",
        "prefixes": {
            "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
            "t": "https://example.org/types/",
        },
        "types": ["t:Unit"],
        "label": ["rdfs:label"],
        "description": ["rdfs:comment"],
    }
    raw.update(overrides)
    return GenericRDFSource(RDFSourceConfig.model_validate(raw), fetch)


def test_resolves_concept_with_english_label_and_normalized_description():
    concept = make_source(FakeFetch(TTL)).resolve("ex:Metre")

    assert concept.semantic_id == "ex:Metre"
    assert concept.source == "example"
    assert concept.name == "metre"
    assert concept.description == "Length unit of the SI."
    assert concept.properties == []
    assert concept.data_type is None
    assert concept.provenance == {"source": "example", "source_reference": "ex:Metre"}


def test_resolve_is_case_sensitive():
    with pytest.raises(ValueError):
        make_source(FakeFetch(TTL)).resolve("ex:metre")


def test_resolve_ignores_subjects_of_other_types():
    with pytest.raises(ValueError):
        make_source(FakeFetch(TTL)).resolve("ex:Thing")


def test_can_resolve_checks_prefix_only():
    source = make_source(FakeFetch(TTL))

    assert source.can_resolve("ex:Anything")
    assert not source.can_resolve("other:Metre")


def test_loads_once_and_passes_format_to_fetch():
    fetch = FakeFetch(TTL)
    source = make_source(fetch)

    source.resolve("ex:Metre")
    source.resolve("ex:Metre")

    assert fetch.calls == [(LOCATION, "turtle")]


def test_failed_load_is_not_cached():
    fetch = FakeFetch(TTL, failures=1)
    source = make_source(fetch)

    with pytest.raises(RuntimeError):
        source.resolve("ex:Metre")

    assert source.resolve("ex:Metre").name == "metre"
    assert len(fetch.calls) == 2

SUGGEST_TTL = b"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix ex: <https://example.org/vocab/> .
@prefix t: <https://example.org/types/> .

ex:Kilogram a t:Unit ; rdfs:label "kilogram"@en .
ex:Gram a t:Unit ; rdfs:label "gram"@en .
ex:Metre a t:Unit ; rdfs:label "metre"@en, "Meter"@de .
ex:Thing a t:Other ; rdfs:label "thing"@en .
"""


def test_suggest_ranks_exact_before_substring():
    source = make_source(FakeFetch(SUGGEST_TTL))

    assert source.suggest("gram") == ["ex:Gram", "ex:Kilogram"]


def test_suggest_ignores_labels_in_other_languages():
    source = make_source(FakeFetch(SUGGEST_TTL))

    assert source.suggest("meter") == []


def test_suggest_ignores_subjects_of_other_types():
    source = make_source(FakeFetch(SUGGEST_TTL))

    assert source.suggest("thing") == []


def test_suggest_with_empty_query_does_not_load():
    fetch = FakeFetch(SUGGEST_TTL)

    assert make_source(fetch).suggest("") == []
    assert fetch.calls == []

NAMES_TTL = b"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix ex: <https://example.org/vocab/> .
@prefix t: <https://example.org/types/> .

ex:Metre a t:Unit ; rdfs:label "meter"@en .
ex:Gram a t:Unit ; rdfs:label "Gramm"@de .
ex:Second a t:Unit .
"""


def test_name_from_label_falls_back_to_local_name():
    source = make_source(FakeFetch(NAMES_TTL))

    assert source.resolve("ex:Gram").name == "Gram"
    with pytest.raises(ValueError):
        source.resolve("ex:Second")


def test_name_from_label_or_local_keeps_concepts_without_label():
    source = make_source(FakeFetch(NAMES_TTL), name_from="label_or_local")

    assert source.resolve("ex:Second").name == "Second"
    assert source.resolve("ex:Metre").name == "meter"


def test_name_from_local_name_ignores_labels():
    source = make_source(FakeFetch(NAMES_TTL), name_from="local_name")

    assert source.resolve("ex:Metre").name == "Metre"
    assert source.suggest("meter") == []


DPPO_LIKE_TTL = b"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix core: <https://example.org/onto/core/> .

core:ComponentDPP a owl:Class ; rdfs:label "Component DPP"@en .
"""


def test_id_separators_map_iri_path_to_semantic_id():
    source = make_source(
        FakeFetch(DPPO_LIKE_TTL),
        prefix="dppo:",
        namespace="https://example.org/onto/",
        prefixes={
            "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
            "owl": "http://www.w3.org/2002/07/owl#",
        },
        types=["owl:Class"],
        id_separators={"/": ":"},
    )

    assert source.resolve("dppo:core:ComponentDPP").name == "Component DPP"
    assert source.suggest("component") == ["dppo:core:ComponentDPP"]


VERSIONED_TTL = b"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix core: <https://example.org/onto/core/> .

core:ComponentDPP a owl:Class .
<https://example.org/onto/core/0.1/ComponentDPP> a owl:Class .

core:hasPart rdfs:domain core:ComponentDPP ;
    rdfs:range <https://example.org/onto/core/0.1/ComponentDPP> .
"""


def versioned_source(**overrides):
    return make_source(
        FakeFetch(VERSIONED_TTL),
        prefix="dppo:",
        namespace="https://example.org/onto/",
        prefixes={
            "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
            "owl": "http://www.w3.org/2002/07/owl#",
        },
        types=["owl:Class"],
        label=[],
        description=[],
        name_from="local_name",
        id_separators={"/": ":"},
        max_path_segments=2,
        **overrides,
    )


def test_max_path_segments_skips_deeper_iris():
    source = versioned_source()

    assert source.semantic_ids() == ["dppo:core:ComponentDPP"]
    assert source.suggest("component") == ["dppo:core:ComponentDPP"]
    with pytest.raises(ValueError):
        source.resolve("dppo:core:0.1:ComponentDPP")


def test_max_path_segments_keeps_deeper_iris_unshortened_in_properties():
    source = versioned_source(
        properties={
            "domain": "rdfs:domain",
            "superclass": "rdfs:subClassOf",
            "range": "rdfs:range",
            "description": "rdfs:comment",
        },
    )

    [prop] = source.resolve("dppo:core:ComponentDPP").properties
    assert prop.semantic_id == "dppo:core:hasPart"
    assert prop.data_type == "https://example.org/onto/core/0.1/ComponentDPP"


EQUIVALENCE_TTL = b"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix ex: <https://example.org/vocab/> .
@prefix t: <https://example.org/types/> .
@prefix q: <https://example.org/schema/> .

ex:Metre a t:Unit ; rdfs:label "metre"@en ;
    owl:sameAs <https://other.example/m> ;
    q:ucumCode "m" .
ex:Gram a t:Unit ; rdfs:label "gram"@en ;
    q:ucumCode "  g  " , "" .
ex:Second a t:Unit ; rdfs:label "second"@en .
<https://other.example/s> skos:exactMatch ex:Second .
ex:Thing a t:Other ; rdfs:label "thing"@en ;
    owl:sameAs <https://other.example/thing> .
"""


def equivalence_source():
    return make_source(
        FakeFetch(EQUIVALENCE_TTL),
        prefixes={
            "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
            "owl": "http://www.w3.org/2002/07/owl#",
            "skos": "http://www.w3.org/2004/02/skos/core#",
            "t": "https://example.org/types/",
            "q": "https://example.org/schema/",
        },
        equivalence=["owl:sameAs", "skos:exactMatch"],
        code_links={"q:ucumCode": "ucum:"},
    )


def test_equivalents_from_predicates_in_both_directions_and_codes():
    assert equivalence_source().equivalents() == {
        "ex:Metre": {"https://other.example/m", "ucum:m"},
        "ex:Gram": {"ucum:g"},
        "ex:Second": {"https://other.example/s"},
    }


def test_equivalents_empty_without_configuration():
    assert make_source(FakeFetch(EQUIVALENCE_TTL)).equivalents() == {}


def test_resolve_returns_equivalents_sorted():
    concept = equivalence_source().resolve("ex:Metre")
    assert concept.equivalents == ["https://other.example/m", "ucum:m"]


def test_resolve_returns_no_equivalents_without_configuration():
    assert make_source(FakeFetch(EQUIVALENCE_TTL)).resolve("ex:Metre").equivalents == []

PROPERTIES_TTL = b"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix ex: <https://example.org/vocab/> .

ex:Item a owl:Class ; rdfs:label "Item"@en ;
    rdfs:subClassOf ex:Part .
ex:Part a owl:Class ; rdfs:label "Part"@en ;
    rdfs:subClassOf ex:Item , [ a owl:Restriction ] .
ex:Mass a owl:Class ; rdfs:label "Mass"@en .

ex:number rdfs:domain ex:Item ; rdfs:range xsd:string ;
    rdfs:comment "Number."@en .
ex:mass rdfs:domain ex:Part ; rdfs:range ex:Mass .
ex:alias rdfs:domain ex:Part ; rdfs:range <https://elsewhere.example/Alias> .
"""


def test_properties_inherited_first_with_compacted_ids_and_types():
    source = make_source(
        FakeFetch(PROPERTIES_TTL),
        prefixes={
            "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
            "owl": "http://www.w3.org/2002/07/owl#",
        },
        types=["owl:Class"],
        compact={"http://www.w3.org/2001/XMLSchema#": "xs:"},
        properties={
            "domain": "rdfs:domain",
            "superclass": "rdfs:subClassOf",
            "range": "rdfs:range",
            "description": "rdfs:comment",
        },
    )

    properties = source.resolve("ex:Part").properties

    assert [
        (p.semantic_id, p.name, p.description, p.data_type) for p in properties
    ] == [
        ("ex:number", "number", "Number.", "xs:string"),
        ("ex:alias", "alias", None, "https://elsewhere.example/Alias"),
        ("ex:mass", "mass", None, "ex:Mass"),
    ]
    assert properties[0].unit is None
    assert properties[0].provenance == {"source": "example", "source_reference": "ex:number"}


PROPERTY_CONCEPTS_TTL = b"""
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix ex: <https://example.org/vocab/> .

ex:Item a owl:Class ; rdfs:label "Item"@en .

ex:number rdfs:domain ex:Item ; rdfs:range xsd:string ;
    rdfs:comment "Number."@en .
ex:plain a rdf:Property .
ex:object a owl:ObjectProperty ; rdfs:range ex:Item .
ex:datatype a owl:DatatypeProperty ; rdfs:range xsd:string .
ex:annotation a owl:AnnotationProperty .
ex:individual a ex:Item .
"""

PROPERTY_PREDICATES = {
    "domain": "rdfs:domain",
    "superclass": "rdfs:subClassOf",
    "range": "rdfs:range",
    "description": "rdfs:comment",
}


def property_source(data=PROPERTY_CONCEPTS_TTL, **overrides):
    return make_source(
        FakeFetch(data),
        **{
            "prefixes": {
                "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
                "owl": "http://www.w3.org/2002/07/owl#",
            },
            "types": ["owl:Class"],
            "compact": {"http://www.w3.org/2001/XMLSchema#": "xs:"},
            "properties": PROPERTY_PREDICATES,
            **overrides,
        },
    )


def test_resolves_a_property_of_a_class_as_a_concept():
    source = property_source()
    [shown] = source.resolve("ex:Item").properties

    concept = source.resolve(shown.semantic_id)

    assert concept.semantic_id == "ex:number"
    assert concept.source == "example"
    assert concept.name == "number"
    assert concept.description == "Number."
    assert concept.data_type == "xs:string"
    assert concept.properties == []
    assert concept.unit is None
    assert concept.provenance == {"source": "example", "source_reference": "ex:number"}


@pytest.mark.parametrize(
    ("semantic_id", "data_type"),
    [
        ("ex:plain", None),
        ("ex:object", "ex:Item"),
        ("ex:datatype", "xs:string"),
        ("ex:annotation", None),
    ],
)
def test_resolves_typed_properties_without_a_domain(semantic_id, data_type):
    assert property_source().resolve(semantic_id).data_type == data_type


def test_individuals_are_not_resolved_as_properties():
    with pytest.raises(ValueError):
        property_source().resolve("ex:individual")


def test_properties_are_resolved_only_if_configured():
    with pytest.raises(ValueError):
        property_source(properties=None).resolve("ex:number")


def test_properties_do_not_count_as_loaded_concepts():
    source = property_source()

    assert source.load() == 1
    assert source.semantic_ids() == ["ex:Item"]


SUGGEST_PROPERTIES_TTL = b"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix ex: <https://example.org/vocab/> .

ex:SerialNumber a owl:Class ; rdfs:label "serial number"@en .
ex:number a owl:DatatypeProperty .
ex:numberOfParts a owl:DatatypeProperty .
"""


def test_suggest_lists_properties_after_the_concepts():
    source = property_source(SUGGEST_PROPERTIES_TTL)

    assert source.suggest("number") == ["ex:SerialNumber", "ex:number", "ex:numberOfParts"]


def test_suggest_lists_properties_only_if_configured():
    source = property_source(SUGGEST_PROPERTIES_TTL, properties=None)

    assert source.suggest("number") == ["ex:SerialNumber"]


LANGUAGE_TTL = b"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix ex: <https://example.org/vocab/> .
@prefix t: <https://example.org/types/> .

ex:Metre a t:Unit ; rdfs:label "metre"@en, "Metre", "Meter"@de .
"""


def test_language_order_strict_prefers_first_language():
    source = make_source(FakeFetch(LANGUAGE_TTL))

    assert source.resolve("ex:Metre").name == "metre"


def test_language_order_merged_treats_languages_equally():
    source = make_source(FakeFetch(LANGUAGE_TTL), language_order="merged")

    assert source.resolve("ex:Metre").name == "Metre"

def test_load_fetches_immediately_and_returns_concept_count():
    fetch = FakeFetch(SUGGEST_TTL)
    source = make_source(fetch)

    assert source.load() == 3  # Kilogram, Gram, Metre; Thing has another type
    assert fetch.calls == [(LOCATION, "turtle")]

    source.load()
    assert len(fetch.calls) == 1


def test_semantic_ids_lists_concepts_sorted():
    source = make_source(FakeFetch(TTL), types=[])

    assert source.semantic_ids() == ["ex:Metre", "ex:Thing"]


def test_semantic_ids_respects_type_filter():
    assert make_source(FakeFetch(TTL)).semantic_ids() == ["ex:Metre"]


def test_suggest_ranked_reports_the_rank_of_each_suggestion():
    source = make_source(FakeFetch(SUGGEST_TTL))

    assert source.suggest_ranked("gram") == [(EXACT, "ex:Gram"), (SUBSTRING, "ex:Kilogram")]


@pytest.mark.parametrize(
    ("reference", "expected"),
    [
        ("https://example.org/vocab/Metre", "ex:Metre"),
        ("ex:Metre", "ex:Metre"),
        ("https://example.org/vocab/Thing", None),
        ("ex:Thing", None),
        ("ex:metre", None),
        ("https://example.org/vocab/metre", None),
        ("https://other.org/vocab/Metre", None),
        ("other:Metre", None),
    ],
)
def test_find_maps_iri_or_semantic_id_of_a_concept_to_its_semantic_id(reference, expected):
    assert make_source(FakeFetch(TTL)).find(reference) == expected


@pytest.mark.parametrize(
    ("reference", "expected"),
    [
        ("https://example.org/vocab/number", "ex:number"),
        ("ex:number", "ex:number"),
        ("ex:Number", None),
        ("ex:individual", None),
    ],
)
def test_find_maps_iri_or_semantic_id_of_a_property_to_its_semantic_id(reference, expected):
    assert property_source().find(reference) == expected


def test_names_do_not_contain_properties():
    assert property_source().names() == {"ex:Item": ["Item"]}


OTHER_TTL = b"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix ex: <https://example.org/vocab/> .
@prefix o: <https://other.example/> .

o:Count a owl:Class ; rdfs:label "count"@en ; owl:sameAs ex:number .
o:Plain a owl:Class ; rdfs:label "plain"@en .
"""


def test_overlap_report_confirms_links_to_properties_but_lists_no_candidates_for_them():
    other = property_source(
        OTHER_TTL,
        id="other",
        prefix="o:",
        namespace="https://other.example/",
        equivalence=["owl:sameAs"],
    )

    report = overlap_report([("example", property_source()), ("other", other)])

    assert report["confirmed"] == [
        {"source_a": "example", "a": "ex:number", "source_b": "other", "b": "o:Count"}
    ]
    assert report["external"] == []
    assert report["candidates"] == []  # "plain" is also the name of the property ex:plain


def test_names_are_labels_in_configured_languages_else_short_name():
    source = make_source(FakeFetch(NAMES_TTL))

    assert source.names() == {"ex:Metre": ["meter"], "ex:Gram": ["Gram"]}


def test_names_are_all_matching_labels_sorted():
    source = make_source(FakeFetch(SUGGEST_TTL), languages=["en", "de"])

    assert source.names()["ex:Metre"] == ["Meter", "metre"]


def test_names_with_name_from_local_name_ignore_labels():
    source = make_source(FakeFetch(NAMES_TTL), name_from="local_name")

    assert source.names() == {"ex:Metre": ["Metre"], "ex:Gram": ["Gram"], "ex:Second": ["Second"]}



UNIT_TTL = b"""
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix ex: <https://example.org/vocab/> .
@prefix t: <https://example.org/types/> .
@prefix q: <https://example.org/schema/> .
@prefix k: <https://example.org/kinds/> .

ex:Metre a t:Unit ; rdfs:label "metre"@en ;
    q:symbol "m" ; q:quantityKind k:Length ; q:code " EX-0001 " .
ex:Ampere a t:Unit ; rdfs:label "ampere"@en ;
    q:symbol "A" ; q:quantityKind k:ElectricCurrent, k:MagneticTension .
"""


def unit_source(**unit_overrides):
    unit = {
        "symbol": ["q:symbol"],
        "quantity_kind": ["q:quantityKind"],
        "specific_unit_id": ["q:code"],
        "classification_system": "Example system",
    }
    unit.update(unit_overrides)
    return make_source(
        FakeFetch(UNIT_TTL),
        prefixes={
            "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
            "t": "https://example.org/types/",
            "q": "https://example.org/schema/",
        },
        unit=unit,
    )


def test_resolve_returns_unit_values():
    assert unit_source().resolve("ex:Metre").unit == SemanticUnit(
        symbol="m",
        quantity_kind="https://example.org/kinds/Length",
        specific_unit_id="EX-0001",
        classification_system="Example system",
    )


def test_unit_values_are_none_unless_exactly_one_value_is_found():
    assert unit_source().resolve("ex:Ampere").unit == SemanticUnit(symbol="A")


def test_resolve_returns_no_unit_without_configuration():
    assert make_source(FakeFetch(UNIT_TTL)).resolve("ex:Metre").unit is None


def test_unit_predicates_must_be_resolvable():
    with pytest.raises(ValueError, match="Cannot resolve"):
        unit_source(symbol=["nope:symbol"])
