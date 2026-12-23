import pytest

from app.sources.generic.config_schema import XSDSourceConfig
from app.sources.generic.xsd import GenericXSDSource
from app.sources.ranking import EXACT, SUBSTRING


MAIN = b"""<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:m="urn:main" targetNamespace="urn:main">
  <xs:complexType name="Base">
    <xs:annotation><xs:documentation>Base of  all
      things</xs:documentation></xs:annotation>
    <xs:sequence><xs:element name="Id" type="xs:ID"/></xs:sequence>
  </xs:complexType>
  <xs:complexType name="Wire">
    <xs:complexContent><xs:extension base="m:Base"><xs:sequence>
      <xs:element name="Length" type="m:LengthValue">
        <xs:annotation><xs:documentation>Length of the wire</xs:documentation></xs:annotation>
      </xs:element>
      <xs:element ref="m:Other"/>
    </xs:sequence></xs:extension></xs:complexContent>
  </xs:complexType>
  <xs:simpleType name="LengthValue"><xs:restriction base="m:Positive"/></xs:simpleType>
  <xs:simpleType name="Positive"><xs:restriction base="xs:double"/></xs:simpleType>
</xs:schema>"""

LOCATION = "https://example.org/main.xsd"


class FakeFetch:
    def __init__(self, files: dict[str, bytes], failures: int = 0):
        self.files = files
        self.failures = failures
        self.calls = []

    def __call__(self, location: str, fmt: str) -> bytes:
        self.calls.append((location, fmt))
        if self.failures:
            self.failures -= 1
            raise RuntimeError("source unavailable")
        if location not in self.files:
            raise RuntimeError(f"not found: {location}")
        return self.files[location]


def make_source(fetch, **overrides):
    raw = {"id": "main", "prefix": "m:", "location": LOCATION}
    raw.update(overrides)
    return GenericXSDSource(XSDSourceConfig.model_validate(raw), fetch)


def test_complex_type_with_inherited_properties_base_first():
    concept = make_source(FakeFetch({LOCATION: MAIN}), documentation=True).resolve("m:Wire")

    assert concept.semantic_id == "m:Wire"
    assert concept.source == "main"
    assert concept.name == "Wire"
    assert concept.description is None
    assert concept.data_type is None
    assert concept.provenance == {"source": "main", "source_reference": "m:Wire"}
    assert [
        (p.semantic_id, p.name, p.description, p.data_type) for p in concept.properties
    ] == [
        ("m:Wire:Id", "Id", None, "xs:ID"),
        ("m:Wire:Length", "Length", "Length of the wire", "m:LengthValue"),
    ]
    assert concept.properties[0].provenance == {"source": "main", "source_reference": "m:Wire"}


def test_documentation_only_when_configured():
    with_docs = make_source(FakeFetch({LOCATION: MAIN}), documentation=True)
    without_docs = make_source(FakeFetch({LOCATION: MAIN}))

    assert with_docs.resolve("m:Base").description == "Base of all things"
    assert without_docs.resolve("m:Base").description is None
    assert without_docs.resolve("m:Wire").properties[1].description is None


def test_simple_type_has_raw_restriction_base():
    concept = make_source(FakeFetch({LOCATION: MAIN})).resolve("m:LengthValue")

    assert concept.data_type == "m:Positive"
    assert concept.properties == []


@pytest.mark.parametrize(
    ("semantic_id", "name", "description", "data_type"),
    [
        ("m:Base:Id", "Id", None, "xs:ID"),
        ("m:Wire:Id", "Id", None, "xs:ID"),  # inherited from Base
        ("m:Wire:Length", "Length", "Length of the wire", "m:LengthValue"),
    ],
)
def test_resolves_properties_of_a_type_as_concepts(semantic_id, name, description, data_type):
    source = make_source(FakeFetch({LOCATION: MAIN}), documentation=True)

    concept = source.resolve(semantic_id)

    assert concept.semantic_id == semantic_id
    assert concept.source == "main"
    assert concept.name == name
    assert concept.description == description
    assert concept.data_type == data_type
    assert concept.properties == []
    # As at the type: the reference names the type that shows the property.
    type_id = semantic_id.rpartition(":")[0]
    assert concept.provenance == {"source": "main", "source_reference": type_id}


@pytest.mark.parametrize(
    "semantic_id",
    [
        "m:Wire:length",
        "m:Wire:Missing",
        "m:Wire:",
        "m:Wire:Id:Id",
        "m:Missing:Id",
        "m:LengthValue:Id",  # simple types have no properties
        "m::Id",
    ],
)
def test_unknown_properties_are_not_resolved(semantic_id):
    with pytest.raises(ValueError):
        make_source(FakeFetch({LOCATION: MAIN})).resolve(semantic_id)


def test_resolve_is_exact_and_can_resolve_checks_prefix():
    source = make_source(FakeFetch({LOCATION: MAIN}))

    with pytest.raises(ValueError):
        source.resolve("m:wire")
    assert source.can_resolve("m:Anything")
    assert not source.can_resolve("x:Wire")


def test_suggest_ranks_and_empty_query_does_not_load():
    fetch = FakeFetch({LOCATION: MAIN})
    source = make_source(fetch)

    assert source.suggest("") == []
    assert fetch.calls == []
    assert source.suggest("value") == ["m:LengthValue"]


def test_loads_once_with_xsd_format():
    fetch = FakeFetch({LOCATION: MAIN})
    source = make_source(fetch)

    source.resolve("m:Wire")
    source.resolve("m:Base")

    assert fetch.calls == [(LOCATION, "xsd")]


def test_failed_load_is_not_cached():
    fetch = FakeFetch({LOCATION: MAIN}, failures=1)
    source = make_source(fetch)

    with pytest.raises(RuntimeError):
        source.resolve("m:Wire")

    assert source.resolve("m:Wire").name == "Wire"


@pytest.mark.parametrize(
    "data",
    [
        b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "a">]><x>&a;</x>',
        b"<xs:schema",
    ],
)
def test_invalid_or_forbidden_xml_raises_runtime_error(data):
    with pytest.raises(RuntimeError):
        make_source(FakeFetch({LOCATION: data})).resolve("m:Wire")

import logging

BASE = "https://example.org/schemas/"

FOLLOW_MAIN = b"""<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" targetNamespace="urn:main">
  <xs:include schemaLocation="part.xsd"/>
  <xs:import namespace="urn:units" schemaLocation="sub/units.xsd"/>
  <xs:import namespace="urn:missing" schemaLocation="missing.xsd"/>
  <xs:import namespace="urn:nolocation"/>
  <xs:complexType name="Wire">
    <xs:sequence><xs:element name="Id" type="xs:ID"/></xs:sequence>
  </xs:complexType>
</xs:schema>"""

PART = b"""<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" targetNamespace="urn:main">
  <xs:include schemaLocation="main.xsd"/>
  <xs:simpleType name="Colour"><xs:restriction base="xs:string"/></xs:simpleType>
</xs:schema>"""

UNITS = b"""<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" targetNamespace="urn:units">
  <xs:simpleType name="LengthValue"><xs:restriction base="xs:double"/></xs:simpleType>
</xs:schema>"""

FOLLOW_FILES = {
    BASE + "main.xsd": FOLLOW_MAIN,
    BASE + "part.xsd": PART,
    BASE + "sub/units.xsd": UNITS,
}


def follow_source(fetch, **overrides):
    raw = {
        "location": BASE + "main.xsd",
        "follow": True,
        "import_prefixes": {"urn:units": "u:"},
    }
    raw.update(overrides)
    return make_source(fetch, **raw)


def test_follow_loads_includes_and_imports_once():
    fetch = FakeFetch(FOLLOW_FILES)
    source = follow_source(fetch)

    assert source.resolve("m:Colour").data_type == "xs:string"
    assert source.resolve("u:LengthValue").data_type == "xs:double"
    assert [location for location, _ in fetch.calls] == [
        BASE + "main.xsd",
        BASE + "part.xsd",
        BASE + "sub/units.xsd",
        BASE + "missing.xsd",
    ]


def test_without_follow_only_main_schema_is_loaded():
    fetch = FakeFetch(FOLLOW_FILES)
    source = follow_source(fetch, follow=False)

    with pytest.raises(ValueError):
        source.resolve("m:Colour")
    assert fetch.calls == [(BASE + "main.xsd", "xsd")]


def test_imported_namespace_without_prefix_is_loaded_but_not_resolvable():
    fetch = FakeFetch(FOLLOW_FILES)
    source = follow_source(fetch, import_prefixes={})

    assert source.suggest("length") == []
    assert (BASE + "sub/units.xsd", "xsd") in fetch.calls
    assert not source.can_resolve("u:LengthValue")


def test_failed_or_unlocated_import_is_skipped_and_logged(caplog):
    with caplog.at_level(logging.WARNING):
        concept = follow_source(FakeFetch(FOLLOW_FILES)).resolve("m:Wire")

    assert concept.name == "Wire"
    assert "missing.xsd" in caplog.text
    assert "urn:nolocation" in caplog.text

def test_load_fetches_immediately_and_returns_type_count():
    fetch = FakeFetch({LOCATION: MAIN})

    assert make_source(fetch).load() == 4  # Base, Wire, LengthValue, Positive
    assert fetch.calls == [(LOCATION, "xsd")]


def test_semantic_ids_lists_named_types_sorted():
    source = make_source(FakeFetch({LOCATION: MAIN}))

    assert source.semantic_ids() == ["m:Base", "m:LengthValue", "m:Positive", "m:Wire"]


def test_suggest_ranked_reports_the_rank_of_each_suggestion():
    source = make_source(FakeFetch({LOCATION: MAIN}))

    assert source.suggest_ranked("wire") == [(EXACT, "m:Wire")]
    assert source.suggest_ranked("value") == [(SUBSTRING, "m:LengthValue")]


def test_suggest_lists_properties_after_the_types():
    source = make_source(FakeFetch({LOCATION: MAIN}))

    assert source.suggest("length") == ["m:LengthValue", "m:Wire:Length"]
    assert source.suggest("id") == ["m:Base:Id", "m:Wire:Id"]


CIRCULAR = b"""<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:m="urn:main" targetNamespace="urn:main">
  <xs:complexType name="Loop">
    <xs:complexContent><xs:extension base="m:Loop"><xs:sequence>
      <xs:element name="Id" type="xs:ID"/>
    </xs:sequence></xs:extension></xs:complexContent>
  </xs:complexType>
  <xs:complexType name="Wire">
    <xs:sequence><xs:element name="Id" type="xs:ID"/></xs:sequence>
  </xs:complexType>
</xs:schema>"""


def test_suggest_skips_properties_of_types_with_circular_inheritance():
    source = make_source(FakeFetch({LOCATION: CIRCULAR}))

    assert source.suggest("loop") == ["m:Loop"]
    assert source.suggest("id") == ["m:Wire:Id"]


@pytest.mark.parametrize(
    ("reference", "expected"),
    [
        ("m:Wire", "m:Wire"),
        ("m:Positive", "m:Positive"),
        ("m:wire", None),
        ("m:Other", None),
        ("x:Wire", None),
        ("urn:main#Wire", None),
    ],
)
def test_find_maps_semantic_id_of_a_named_type_to_itself(reference, expected):
    assert make_source(FakeFetch({LOCATION: MAIN})).find(reference) == expected


@pytest.mark.parametrize(
    ("reference", "expected"),
    [
        ("m:Wire:Length", "m:Wire:Length"),
        ("m:Wire:Id", "m:Wire:Id"),  # inherited from Base
        ("m:Wire:length", None),
        ("m:Missing:Id", None),
    ],
)
def test_find_maps_semantic_id_of_a_property_to_itself(reference, expected):
    assert make_source(FakeFetch({LOCATION: MAIN})).find(reference) == expected


def test_find_does_not_fail_for_types_with_circular_inheritance():
    assert make_source(FakeFetch({LOCATION: CIRCULAR})).find("m:Loop:Id") is None


def test_names_are_the_type_names():
    source = make_source(FakeFetch({LOCATION: MAIN}))

    assert source.names() == {
        "m:Base": ["Base"],
        "m:LengthValue": ["LengthValue"],
        "m:Positive": ["Positive"],
        "m:Wire": ["Wire"],
    }
