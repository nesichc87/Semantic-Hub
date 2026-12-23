"""Generic RDF source type: a source defined by configuration only.

Data is read through an injected fetch function, so that the source
does not access files or URLs itself. Predicates from the configuration
are evaluated as single predicates, never as SPARQL.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from rdflib import OWL, RDF, Graph, Literal, URIRef

from app.models.semantic import SemanticConcept, SemanticProperty, SemanticUnit
from app.sources.base import SemanticSource
from app.sources.generic.config_schema import RDFSourceConfig
from app.sources.ranking import rank_scored


Fetch = Callable[[str, str], bytes]
"""Returns the raw data for a location; arguments are location and format."""

PROPERTY_TYPES = (RDF.Property, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.AnnotationProperty)
"""Standard types that mark a subject as a property."""


@dataclass
class _Entry:
    labels: list[tuple[str, str | None]] = field(default_factory=list)
    descriptions: list[tuple[str, str | None]] = field(default_factory=list)
    equivalents: set[str] = field(default_factory=set)
    unit_values: dict[str, set[str]] = field(default_factory=dict)


class GenericRDFSource(SemanticSource):

    def __init__(self, config: RDFSourceConfig, fetch: Fetch):
        self.config = config
        self._fetch = fetch
        self._graph: Graph | None = None
        self._entries: dict[str, _Entry] | None = None
        self._property_iris: set[str] = set()

    # ---------- SemanticSource ----------

    def can_resolve(self, semantic_id: str) -> bool:
        return semantic_id.startswith(self.config.prefix)

    def resolve(self, semantic_id: str) -> SemanticConcept:
        if not self.can_resolve(semantic_id):
            raise ValueError(f"Unknown semantic ID: {semantic_id}")

        iri = self._to_iri(semantic_id)
        entry = self._get_entries().get(iri)
        if entry is None:
            if iri in self._property_iris:
                return self._property_concept(iri)
            raise ValueError(f"Unknown semantic ID: {semantic_id}")

        return SemanticConcept(
            semantic_id=semantic_id,
            source=self.config.id,
            name=self._name(iri, entry),
            description=self._pick(entry.descriptions),
            properties=self._properties(URIRef(iri)) if self.config.properties else [],
            provenance={
                "source": self.config.id,
                "source_reference": semantic_id,
            },
            equivalents=sorted(entry.equivalents),
            unit=self._unit(entry),
        )

    def suggest(self, query: str) -> list[str]:
        return [semantic_id for _, semantic_id in self.suggest_ranked(query)]

    def suggest_ranked(self, query: str) -> list[tuple[int, str]]:
        if not query.strip():
            return []

        use_labels = self.config.name_from != "local_name"
        candidates = {
            self._to_semantic_id(iri): [
                self._short_name(iri),
                *(
                    text
                    for text, lang in entry.labels
                    if use_labels and lang in self.config.languages
                ),
            ]
            for iri, entry in self._get_entries().items()
        }
        properties = {
            self._to_semantic_id(iri): [self._short_name(iri)]
            for iri in self._property_iris
            if iri not in self._entries
        }
        return rank_scored(query, candidates, properties)

    def load(self) -> int:
        """Load the source now (if not loaded yet); return the number of concepts."""
        return len(self._get_entries())

    def semantic_ids(self) -> list[str]:
        """All semantic IDs of the source, sorted; loads the source if needed."""
        return sorted(self._to_semantic_id(iri) for iri in self._get_entries())

    def equivalents(self) -> dict[str, set[str]]:
        """Equivalences per semantic ID.

        Targets from ``equivalence`` are full IRIs, targets from
        ``code_links`` are semantic IDs of another source.
        """
        return {
            self._to_semantic_id(iri): set(entry.equivalents)
            for iri, entry in self._get_entries().items()
            if entry.equivalents
        }

    def names(self) -> dict[str, list[str]]:
        """Names per semantic ID, for comparing concepts across sources.

        The labels in the configured languages, sorted and without
        duplicates; the short name if there is none or if ``name_from``
        is ``local_name``. Properties are left out: their names repeat a
        lot and would hide the overlaps of the concepts. Loads the source
        if needed.
        """
        use_labels = self.config.name_from != "local_name"
        names = {}
        for iri, entry in self._get_entries().items():
            labels = {
                text
                for text, lang in entry.labels
                if use_labels and lang in self.config.languages
            }
            names[self._to_semantic_id(iri)] = sorted(labels) or [self._short_name(iri)]
        return names

    def find(self, reference: str) -> str | None:
        """Semantic ID of the concept or property a full IRI or a semantic ID refers to, else None.

        The comparison is exact, like ``resolve``. Loads the source if needed.
        """
        if reference.startswith(self.config.namespace):
            iri = reference
        elif self.can_resolve(reference):
            iri = self._to_iri(reference)
        else:
            return None
        if iri not in self._get_entries() and iri not in self._property_iris:
            return None
        return self._to_semantic_id(iri)

    # ---------- Loading ----------

    def _get_entries(self) -> dict[str, _Entry]:
        if self._entries is None:
            graph = Graph()
            for location in self.config.locations:
                data = self._fetch(location, self.config.format)
                graph.parse(data=data, format=self.config.format)
            entries = self._index(graph)
            # Assigned only after a successful load, so errors are not cached.
            # The entries come last: they mark the source as loaded.
            self._graph = graph
            self._property_iris = self._index_properties(graph)
            self._entries = entries
        return self._entries

    def _index(self, graph: Graph) -> dict[str, _Entry]:
        entries: dict[str, _Entry] = {}

        allowed: set[str] | None = None
        if self.config.types:
            allowed = set()
            for type_name in self.config.types:
                type_iri = URIRef(self.config.expand(type_name))
                for subject in graph.subjects(RDF.type, type_iri):
                    if self._in_namespace(subject):
                        allowed.add(str(subject))

        if self.config.name_from != "label" and allowed is not None:
            for key in allowed:
                entries.setdefault(key, _Entry())

        for predicate in self.config.label:
            for subject, value in graph.subject_objects(URIRef(self.config.expand(predicate))):
                key = str(subject)
                if not self._in_namespace(subject) or not isinstance(value, Literal):
                    continue
                if allowed is not None and key not in allowed:
                    continue
                entries.setdefault(key, _Entry()).labels.append(
                    (self._text(value), value.language)
                )

        # Description predicates in order of priority: a later predicate only
        # fills entries for which an earlier one found nothing suitable.
        for predicate in self.config.description:
            found: dict[str, list[tuple[str, str | None]]] = {}
            for subject, value in graph.subject_objects(URIRef(self.config.expand(predicate))):
                key = str(subject)
                if key in entries and isinstance(value, Literal):
                    found.setdefault(key, []).append((self._text(value), value.language))
            for key, values in found.items():
                if self._pick(entries[key].descriptions) is None:
                    entries[key].descriptions.extend(values)

        # Equivalences are read in both directions; targets are kept as full IRIs.
        for predicate in self.config.equivalence:
            predicate_iri = URIRef(self.config.expand(predicate))
            for subject, target in graph.subject_objects(predicate_iri):
                for own, other in ((subject, target), (target, subject)):
                    entry = entries.get(str(own))
                    if entry is not None and isinstance(other, URIRef):
                        entry.equivalents.add(str(other))

        # Literal codes become semantic IDs of another source, e.g. "m" -> "ucum:m".
        for predicate, target_prefix in self.config.code_links.items():
            predicate_iri = URIRef(self.config.expand(predicate))
            for subject, value in graph.subject_objects(predicate_iri):
                entry = entries.get(str(subject))
                code = str(value).strip()
                if entry is not None and isinstance(value, Literal) and code:
                    entry.equivalents.add(target_prefix + code)

        # Unit values are collected per field; resolve uses a field only if it has exactly one value.
        if self.config.unit is not None:
            for name, predicates in self._unit_predicates().items():
                for predicate in predicates:
                    predicate_iri = URIRef(self.config.expand(predicate))
                    for subject, value in graph.subject_objects(predicate_iri):
                        entry = entries.get(str(subject))
                        text = str(value).strip()
                        if entry is not None and isinstance(value, (Literal, URIRef)) and text:
                            entry.unit_values.setdefault(name, set()).add(text)

        return entries

    def _index_properties(self, graph: Graph) -> set[str]:
        """IRIs of the own properties: typed as a property or with a domain.

        Empty without ``properties`` in the configuration.
        """
        if self.config.properties is None:
            return set()
        subjects = set(graph.subjects(URIRef(self.config.expand(self.config.properties.domain))))
        for property_type in PROPERTY_TYPES:
            subjects.update(graph.subjects(RDF.type, property_type))
        return {str(subject) for subject in subjects if self._in_namespace(subject)}

    # ---------- Identifiers ----------

    def _to_iri(self, semantic_id: str) -> str:
        local = semantic_id[len(self.config.prefix):]
        for original, replacement in self.config.id_separators.items():
            local = local.replace(replacement, original)
        return self.config.namespace + local

    def _to_semantic_id(self, iri: str) -> str:
        local = iri[len(self.config.namespace):]
        for original, replacement in self.config.id_separators.items():
            local = local.replace(original, replacement)
        return self.config.prefix + local

    def _short_name(self, iri: str) -> str:
        """Last segment of the IRI after the namespace, e.g. "ComponentDPP"."""
        local = iri[len(self.config.namespace):]
        return local.rsplit("#", 1)[-1].rsplit("/", 1)[-1]

    def _compact(self, iri: str) -> str:
        """Semantic ID for IRIs of this source, else a configured short form, else the IRI."""
        if self._is_own_iri(iri):
            return self._to_semantic_id(iri)
        for namespace, prefix in self.config.compact.items():
            if iri.startswith(namespace):
                return prefix + iri[len(namespace):]
        return iri

    def _in_namespace(self, subject) -> bool:
        return isinstance(subject, URIRef) and self._is_own_iri(str(subject))

    def _is_own_iri(self, iri: str) -> bool:
        """True for IRIs below the namespace, within ``max_path_segments`` if set."""
        if not iri.startswith(self.config.namespace) or iri == self.config.namespace:
            return False
        limit = self.config.max_path_segments
        return limit is None or len(iri[len(self.config.namespace):].split("/")) <= limit

    # ---------- Properties via domain and inheritance ----------

    def _properties(self, cls: URIRef) -> list[SemanticProperty]:
        cfg = self.config.properties
        graph = self._graph
        domain = URIRef(self.config.expand(cfg.domain))
        superclass = URIRef(self.config.expand(cfg.superclass))

        # Most general class first; blank nodes (e.g. owl:Restriction) are ignored.
        ordered: list[URIRef] = []
        visited: set[URIRef] = set()

        def visit(current: URIRef) -> None:
            if current in visited:
                return
            visited.add(current)
            parents = sorted(
                (p for p in graph.objects(current, superclass) if isinstance(p, URIRef)),
                key=str,
            )
            for parent in parents:
                visit(parent)
            ordered.append(current)

        visit(cls)

        result: list[SemanticProperty] = []
        seen: set[URIRef] = set()
        for current in ordered:
            for prop in sorted(graph.subjects(domain, current), key=str):
                if prop in seen or not isinstance(prop, URIRef):
                    continue
                seen.add(prop)
                result.append(self._property(prop))
        return result

    def _property(self, prop: URIRef) -> SemanticProperty:
        cfg = self.config.properties
        range_predicate = URIRef(self.config.expand(cfg.range))
        comment = URIRef(self.config.expand(cfg.description))

        ranges = sorted(
            str(r) for r in self._graph.objects(prop, range_predicate) if isinstance(r, URIRef)
        )
        comments = [
            (self._text(c), c.language)
            for c in self._graph.objects(prop, comment)
            if isinstance(c, Literal)
        ]
        semantic_id = self._compact(str(prop))
        return SemanticProperty(
            semantic_id=semantic_id,
            name=_last_segment(str(prop)),
            description=self._pick(comments),
            data_type=self._compact(ranges[0]) if ranges else None,
            unit=None,
            provenance={
                "source": self.config.id,
                "source_reference": semantic_id,
            },
        )

    def _property_concept(self, iri: str) -> SemanticConcept:
        """A property as a concept of its own, with the same values as shown at its class."""
        prop = self._property(URIRef(iri))
        return SemanticConcept(
            semantic_id=prop.semantic_id,
            source=self.config.id,
            name=prop.name,
            description=prop.description,
            provenance=prop.provenance,
            data_type=prop.data_type,
        )

    # ---------- Helpers ----------

    def _text(self, literal: Literal) -> str:
        if self.config.whitespace == "strip":
            return str(literal).strip()
        return " ".join(str(literal).split())

    def _pick(self, values: list[tuple[str, str | None]]) -> str | None:
        """Pick one text by language; empty texts never count."""
        values = [(text, lang) for text, lang in values if text]
        if self.config.language_order == "merged":
            matches = sorted(text for text, lang in values if lang in self.config.languages)
            return matches[0] if matches else None
        for language in self.config.languages:
            matches = sorted(text for text, lang in values if lang == language)
            if matches:
                return matches[0]
        return None

    def _name(self, iri: str, entry: _Entry) -> str:
        if self.config.name_from == "local_name":
            return self._short_name(iri)
        return self._pick(entry.labels) or self._short_name(iri)

    def _unit_predicates(self) -> dict[str, list[str]]:
        unit = self.config.unit
        return {
            "symbol": unit.symbol,
            "quantity_kind": unit.quantity_kind,
            "specific_unit_id": unit.specific_unit_id,
        }

    def _unit(self, entry: _Entry) -> SemanticUnit | None:
        """Unit values if ``unit`` is configured; a value counts only if it is the only one."""
        if self.config.unit is None:
            return None

        def single(name: str) -> str | None:
            values = entry.unit_values.get(name, set())
            return next(iter(values)) if len(values) == 1 else None

        specific_unit_id = single("specific_unit_id")
        return SemanticUnit(
            symbol=single("symbol"),
            quantity_kind=single("quantity_kind"),
            specific_unit_id=specific_unit_id,
            classification_system=self.config.unit.classification_system if specific_unit_id else None,
        )

def _last_segment(iri: str) -> str:
    return iri.rsplit("#", 1)[-1].rsplit("/", 1)[-1]
