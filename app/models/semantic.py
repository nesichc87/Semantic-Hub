from dataclasses import dataclass, field


@dataclass
class SemanticProperty:
    """
    A normalized semantic property independent of the source system.
    """

    semantic_id: str
    name: str
    description: str | None = None
    data_type: str | None = None
    unit: str | None = None

    provenance: dict[str, str | list[str]] = field(default_factory=dict)


@dataclass
class SemanticUnit:
    """
    Values of a concept that is a unit of measurement, as the source states them.

    A value the source does not state clearly (e.g. several quantity kinds)
    is None.
    """

    symbol: str | None = None
    quantity_kind: str | None = None
    specific_unit_id: str | None = None
    classification_system: str | None = None


@dataclass
class SemanticConcept:
    """
    A normalized semantic concept independent of the source system.
    """

    semantic_id: str
    source: str
    name: str
    description: str | None = None

    properties: list[SemanticProperty] = field(default_factory=list)

    provenance: dict[str, str | list[str]] = field(default_factory=dict)

    data_type: str | None = None

    equivalents: list[str] = field(default_factory=list)
    unit: SemanticUnit | None = None


@dataclass
class IEC61360Property:
    """
    IEC 61360-oriented representation of a semantic property.

    This is an output model and is separate from the internal
    source-independent SemanticProperty model.
    """

    semantic_id: str
    preferred_name: str
    definition: str | None = None
    data_type: str | None = None
    unit: str | None = None
    source_of_definition: str | None = None


@dataclass
class IEC61360Unit:
    """
    Unit values of a concept, oriented towards the data specification for
    units of measurement of the Asset Administration Shell (IDTA-01003-b).

    This is an output model; it does not claim conformance.
    """

    symbol: str | None = None
    quantity_id: str | None = None
    specific_unit_id: str | None = None
    classification_system: str | None = None


@dataclass
class IEC61360Concept:
    """
    IEC 61360-oriented representation of a semantic concept.

    The model is intentionally minimal and can be extended as
    additional IEC 61360 fields and source metadata become available.
    """

    semantic_id: str
    preferred_name: str
    definition: str | None = None
    source_of_definition: str | None = None

    properties: list[IEC61360Property] = field(default_factory=list)
    data_type: str | None = None

    is_case_of: list[str] = field(default_factory=list)
    unit: IEC61360Unit | None = None
