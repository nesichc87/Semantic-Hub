"""Analysis of new sources for the preview: suggest a configuration.

The suggestion is a starting point that the user can change before
proposing the source. Hints are only taken where they are clear; the
analysis does not load or register anything itself.
"""

import io
import re
from collections import Counter
from collections.abc import Mapping
from urllib.parse import unquote, urlsplit
from xml.etree.ElementTree import Element, ParseError

from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException
from rdflib import Graph, URIRef
from rdflib.namespace import RDF

from app.sources.generic.factory import create_source
from app.sources.generic.formats import EXTENSIONS
from app.sources.generic.rdf import Fetch
from app.sources.generic.table import TableData
from app.sources.generic.xsd import XS_NAMESPACE


RDFS = "http://www.w3.org/2000/01/rdf-schema#"
OWL = "http://www.w3.org/2002/07/owl#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
DCTERMS = "http://purl.org/dc/terms/"
SCHEMA = "https://schema.org/"
QUDT = "http://qudt.org/schema/qudt/"

# Fixed prefix names, used before the bindings of the analysed file.
KNOWN_PREFIXES = {
    "rdf": str(RDF),
    "rdfs": RDFS,
    "owl": OWL,
    "skos": SKOS,
    "dcterms": DCTERMS,
    "schema": SCHEMA,
    "xsd": "http://www.w3.org/2001/XMLSchema#",
}

CLASS_TYPES = (OWL + "Class", RDFS + "Class")
LABELS = (RDFS + "label", SKOS + "prefLabel", SCHEMA + "name", DCTERMS + "title")
# Order = priority; plain text descriptions come before ones that may contain markup.
DESCRIPTIONS = (
    SKOS + "definition",
    QUDT + "plainTextDescription",
    RDFS + "comment",
    DCTERMS + "description",
    SCHEMA + "description",
)

EQUIVALENCE = re.compile(r"[#/](sameAs|exactMatch|equivalentClass|equivalentProperty)$")
# Domain and range predicates, in this order of preference.
DOMAINS = (
    (RDFS + "domain", RDFS + "range"),
    (SCHEMA + "domainIncludes", SCHEMA + "rangeIncludes"),
)
XSD_NAMESPACE = "http://www.w3.org/2001/XMLSchema#"

# Licence hints in a file; only shown in the preview, never taken over.
LICENSES = (
    DCTERMS + "license",
    "http://creativecommons.org/ns#license",
    SCHEMA + "license",
    DCTERMS + "rights",
)
TOP_ENTRIES = 8
# Licence hints of an XML schema are expected in its first lines.
XSD_HEAD_CHARS = 3000
# The header of a table is searched in its first rows.
HEADER_SCAN_ROWS = 30
HEADER_MIN_SHARE = 0.6
# Words in column headers that hint at the meaning of a column.
ID_WORDS = ("code", "id", "kennung", "key", "identifier", "symbol", "kürzel")
NAME_WORDS = ("name", "label", "bezeichnung", "title", "titel")
DESCRIPTION_WORDS = (
    "definition",
    "beschreibung",
    "comment",
    "kommentar",
    "description",
    "erläuterung",
)
EQUIVALENCE_WORDS = ("iri", "uri", "sameas", "exactmatch", "equivalent", "gleich")
NOT_AN_IDENTIFIER = ("not a code", "row #", "zeile")
TABLE_EXAMPLES = 3
# Sentences with licence hints in the notes above a table header.
LICENSE_SENTENCE = re.compile(r"[^.]*(?:copyright|©|licen[sc]e|lizenz)[^.]*\.?", re.I)

# Examples shown in a preview, and the length of their descriptions.
SAMPLE_SIZE = 8
DESCRIPTION_PREVIEW = 160

DEFAULT_SOURCE_ID = "source"


def source_id_from_location(location: str) -> str:
    """Source ID from the last path segment, without a known file extension.

    Lower case; characters other than a-z, 0-9, ".", "_" and "-" become "-".
    """
    path = unquote(urlsplit(location).path).rstrip("/")
    name = path.rsplit("/", 1)[-1].lower()
    base, dot, extension = name.rpartition(".")
    if dot and extension in EXTENSIONS:
        name = base
    name = re.sub(r"[^a-z0-9._-]+", "-", name).strip("-._")
    return name or DEFAULT_SOURCE_ID


def suggest_rdf_config(
    graph: Graph,
    location: str,
    fmt: str,
    source_id: str | None = None,
    prefix: str | None = None,
) -> dict:
    """Suggest a configuration for a generic RDF source from a parsed graph.

    Namespace: most frequent namespace of typed subjects. Types: owl:Class
    or rdfs:Class if used there, else the most frequent type. Labels and
    descriptions: the known predicates that the concepts actually use.
    """
    typed = {s for s in graph.subjects(RDF.type, None) if isinstance(s, URIRef)}
    namespace_counts = Counter(_namespace_of(str(s)) for s in typed)
    if not namespace_counts:
        raise ValueError("No typed concepts found")
    namespace = _most_frequent(namespace_counts)

    in_namespace = [s for s in typed if str(s).startswith(namespace)]
    type_counts = Counter(
        str(o)
        for s in in_namespace
        for o in graph.objects(s, RDF.type)
        if isinstance(o, URIRef)
    )
    if not type_counts:
        raise ValueError("No typed concepts found")
    types = [t for t in CLASS_TYPES if t in type_counts] or [_most_frequent(type_counts)]

    type_refs = {URIRef(t) for t in types}
    concepts = [
        s for s in in_namespace if any(o in type_refs for o in graph.objects(s, RDF.type))
    ]
    used = {str(p) for s in concepts for p in graph.predicates(s, None)}
    labels = [p for p in LABELS if p in used]
    descriptions = [p for p in DESCRIPTIONS if p in used]
    equivalence = sorted(p for p in used if EQUIVALENCE.search(p))
    properties = _suggest_properties(graph)

    bindings = {str(ns): name for name, ns in graph.namespaces() if name}
    source_id = source_id or source_id_from_location(location)
    if prefix is None:
        bound = bindings.get(namespace)
        prefix = f"{bound}:" if bound else f"{source_id}:"

    names = _PrefixedNames(bindings)
    config = {
        "id": source_id,
        "prefix": prefix,
        "namespace": namespace,
        "locations": [location],
        "format": fmt,
        "types": [names.short(t) for t in types],
        "label": [names.short(p) for p in labels],
        "description": [names.short(p) for p in descriptions],
        "name_from": "label_or_local" if labels else "local_name",
    }
    if equivalence:
        config["equivalence"] = [names.short(p) for p in equivalence]
    if properties is not None:
        config["properties"] = {key: names.short(p) for key, p in properties.items()}
        config["compact"] = {XSD_NAMESPACE: "xs:"}
    # Last, because only now it is known which prefixes are used.
    config["prefixes"] = names.used()
    return config

def describe_rdf(graph: Graph, namespace: str) -> dict:
    """Facts for the preview that are not part of the configuration."""
    typed = {s for s in graph.subjects(RDF.type, None) if isinstance(s, URIRef)}
    type_counts = Counter(
        str(o)
        for s in typed
        if str(s).startswith(namespace)
        for o in graph.objects(s, RDF.type)
        if isinstance(o, URIRef)
    )
    namespace_counts = Counter(_namespace_of(str(s)) for s in typed)
    del namespace_counts[namespace]
    licenses = sorted(
        {" ".join(str(o).split()) for p in LICENSES for o in graph.objects(None, URIRef(p))}
    )

    names = _PrefixedNames({str(ns): name for name, ns in graph.namespaces() if name})
    return {
        "triples": len(graph),
        "top_types": [
            {"type": names.short(t), "count": count} for t, count in _top(type_counts)
        ],
        "other_namespaces": [
            {"namespace": ns, "count": count} for ns, count in _top(namespace_counts)
        ],
        "licenses_in_file": licenses,
    }

def suggest_xsd_config(
    raw: bytes,
    location: str,
    source_id: str | None = None,
    prefix: str | None = None,
) -> dict:
    """Suggest a configuration for a generic XSD source from the main schema file.

    ``follow`` is suggested if the schema includes or imports files.
    ``import_prefixes`` lists imported namespaces with a file and a bound prefix.
    """
    root, nsmap = _parse_xsd(raw)
    target = root.get("targetNamespace")
    prefixes_by_uri: dict[str, str] = {}
    for name, uri in nsmap.items():
        if name:
            prefixes_by_uri.setdefault(uri, name)

    source_id = source_id or source_id_from_location(location)
    if prefix is None:
        bound = prefixes_by_uri.get(target)
        prefix = f"{bound}:" if bound else f"{source_id}:"

    references = _xsd_references(root)
    config = {
        "id": source_id,
        "prefix": prefix,
        "location": location,
        "follow": any(r["schema_location"] for r in references),
    }
    import_prefixes = {
        r["namespace"]: f"{prefixes_by_uri[r['namespace']]}:"
        for r in references
        if r["kind"] == "import"
        and r["schema_location"]
        and r["namespace"] in prefixes_by_uri
        and r["namespace"] != target
    }
    if import_prefixes:
        config["import_prefixes"] = import_prefixes
    return config


def describe_xsd(raw: bytes) -> dict:
    """Facts for the preview of an XML schema that are not part of the configuration."""
    root, _ = _parse_xsd(raw)
    head = raw[:XSD_HEAD_CHARS].decode("utf-8", "ignore")
    licenses = [
        line.strip() for line in head.splitlines() if re.search(r"licen[sc]e", line, re.I)
    ]
    return {
        "target_namespace": root.get("targetNamespace"),
        "references": _xsd_references(root),
        "licenses_in_file": licenses[:TOP_ENTRIES],
    }


def _parse_xsd(raw: bytes) -> tuple[Element, dict[str, str]]:
    """Root element and namespace bindings (prefix -> URI); DTDs are forbidden."""
    nsmap: dict[str, str] = {}
    root: Element | None = None
    try:
        for event, item in SafeET.iterparse(
            io.BytesIO(raw), events=("start-ns", "start"), forbid_dtd=True
        ):
            if event == "start-ns":
                name, uri = item
                nsmap.setdefault(name, uri)
            elif root is None:
                root = item
    except (ParseError, DefusedXmlException) as exc:
        raise ValueError("Invalid or forbidden XML schema document") from exc
    if root is None or root.tag != f"{{{XS_NAMESPACE}}}schema":
        raise ValueError("Not an XML schema")
    return root, nsmap


def _xsd_references(root: Element) -> list[dict[str, str | None]]:
    """Includes, then imports, in document order."""
    return [
        {
            "kind": kind,
            "namespace": element.get("namespace"),
            "schema_location": element.get("schemaLocation"),
        }
        for kind in ("include", "import")
        for element in root.findall(f"{{{XS_NAMESPACE}}}{kind}")
    ]

def find_header_row(rows: list[list[str]]) -> int:
    """1-based number of the header row: the first row that is nearly as wide as the widest.

    Notes above the header usually fill a single cell and are skipped. If no
    row is wide enough (e.g. a single column), the first row is suggested.
    """
    widths = [sum(1 for cell in row if cell.strip()) for row in rows[:HEADER_SCAN_ROWS]]
    if not widths or max(widths) == 0:
        raise ValueError("Table is empty")
    need = max(2, int(max(widths) * HEADER_MIN_SHARE))
    return next((number for number, width in enumerate(widths, start=1) if width >= need), 1)

def suggest_columns(header: list[str], body: list[list[str]]) -> dict[str, str]:
    """Suggest the column mapping from header texts and values.

    The identifier column must be nearly complete and unique; running numbers
    are not taken. Without such a column, "id" is missing instead of guessed.
    """
    columns = [(index, text.strip()) for index, text in enumerate(header) if text.strip()]

    def values(index: int) -> list[str]:
        return [row[index].strip() for row in body if index < len(row) and row[index].strip()]

    def identifier_score(index: int, title: str) -> int:
        found = values(index)
        if len(found) < max(1, 0.8 * len(body)) or len(set(found)) < 0.95 * len(found):
            return -1
        low = title.lower()
        score = 2 if any(re.search(rf"\b{w}\b|_{w}\b|{w}_", low) for w in ID_WORDS) else 0
        if score == 0 and any(w in low for w in NAME_WORDS + DESCRIPTION_WORDS):
            return -1
        score += -2 if all(value.isdigit() for value in found) else 1
        if any(w in low for w in NOT_AN_IDENTIFIER):
            score -= 3
        return score

    ranked = sorted(((identifier_score(i, t), -i, t) for i, t in columns), reverse=True)
    identifier = ranked[0][2] if ranked and ranked[0][0] >= 0 else None

    def pick(words: tuple[str, ...], taken: set[str | None]) -> str | None:
        for word in words:
            for _, title in columns:
                if title not in taken and word in title.lower():
                    return title
        return None

    name = pick(NAME_WORDS, {identifier}) or pick(("description",), {identifier})
    description = pick(DESCRIPTION_WORDS, {identifier, name})
    equivalence = pick(EQUIVALENCE_WORDS, {identifier, name, description})
    found = {
        "id": identifier,
        "name": name,
        "description": description,
        "equivalence": equivalence,
    }
    return {key: value for key, value in found.items() if value is not None}

def suggest_table_config(
    data: TableData,
    location: str,
    fmt: str,
    source_id: str | None = None,
    prefix: str | None = None,
    sheet: str | None = None,
    header_row: int | None = None,
    delimiter: str | None = None,
    columns: dict[str, str] | None = None,
) -> dict:
    """Suggest a configuration for a generic table source; given settings are kept.

    Without a unique identifier column, "columns" has no "id" and the user
    has to assign it before the source can be proposed.
    """
    header_row = header_row or find_header_row(data.rows)
    header, body = _split_table(data, header_row)
    source_id = source_id or source_id_from_location(location)
    config = {
        "id": source_id,
        "prefix": prefix or f"{source_id}:",
        "location": location,
        "format": fmt,
        "header_row": header_row,
        "columns": columns if columns is not None else suggest_columns(header, body),
    }
    if fmt == "xlsx" and (sheet or data.sheets):
        config["sheet"] = sheet or data.sheets[0]
    if delimiter:
        config["delimiter"] = delimiter
    return config


def describe_table(data: TableData, header_row: int) -> dict:
    """Facts for the preview of a table that are not part of the configuration."""
    header, body = _split_table(data, header_row)
    columns = [
        {
            "name": title.strip(),
            "examples": [
                row[index].strip() for row in body if index < len(row) and row[index].strip()
            ][:TABLE_EXAMPLES],
        }
        for index, title in enumerate(header)
        if title.strip()
    ]
    above = " ".join(
        cell.strip() for row in data.rows[: header_row - 1] for cell in row if cell.strip()
    )
    licenses = [" ".join(match.group(0).split()) for match in LICENSE_SENTENCE.finditer(above)]
    return {
        "sheets": data.sheets,
        "header_row": header_row,
        "columns": columns,
        "row_count": len(body),
        "licenses_in_file": [text for text in licenses if text][:TOP_ENTRIES],
    }


def _split_table(data: TableData, header_row: int) -> tuple[list[str], list[list[str]]]:
    """Header row and the rows below it that have content."""
    if not 1 <= header_row <= len(data.rows):
        raise ValueError(f"Header row {header_row} is outside the table ({len(data.rows)} rows)")
    header = data.rows[header_row - 1]
    body = [row for row in data.rows[header_row:] if any(cell.strip() for cell in row)]
    return header, body

def sample_entry(entry: Mapping, fetch: Fetch) -> dict:
    """Load a catalog entry without registering it; count its concepts and show the first ones.

    An invalid entry raises ValueError, unusable data RuntimeError.
    """
    source = create_source(entry, fetch)
    semantic_ids = source.semantic_ids()
    examples = []
    for semantic_id in semantic_ids[:SAMPLE_SIZE]:
        concept = source.resolve(semantic_id)
        examples.append(
            {
                "semantic_id": concept.semantic_id,
                "name": concept.name,
                "description": _shorten(concept.description),
                "properties": len(concept.properties),
            }
        )
    return {"concepts": len(semantic_ids), "examples": examples}


def _suggest_properties(graph: Graph) -> dict[str, str] | None:
    """Property predicates if the graph uses domain declarations, else None."""
    for domain, range_ in DOMAINS:
        holders = set(graph.subjects(URIRef(domain), None))
        if not holders:
            continue
        used = {str(p) for s in holders for p in graph.predicates(s, None)}
        description = next((p for p in DESCRIPTIONS if p in used), RDFS + "comment")
        return {
            "domain": domain,
            "superclass": RDFS + "subClassOf",
            "range": range_,
            "description": description,
        }
    return None


class _PrefixedNames:
    """Writes IRIs as prefixed names and remembers which prefixes were used."""

    def __init__(self, bindings: dict[str, str]):
        file_prefixes = sorted(
            (name, ns) for ns, name in bindings.items() if name not in KNOWN_PREFIXES
        )
        self._candidates = [*KNOWN_PREFIXES.items(), *file_prefixes]
        self._used: dict[str, str] = {}

    def short(self, iri: str) -> str:
        for name, ns in self._candidates:
            local = iri[len(ns):]
            if iri.startswith(ns) and local and not re.search(r"[/#]", local):
                self._used[name] = ns
                return f"{name}:{local}"
        return iri

    def used(self) -> dict[str, str]:
        return dict(sorted(self._used.items()))


def _namespace_of(iri: str) -> str:
    cut = max(iri.rfind("#"), iri.rfind("/"))
    return iri[: cut + 1]


def _most_frequent(counts: Counter) -> str:
    """Most frequent key; ties are broken alphabetically, so the result is stable."""
    return min(counts, key=lambda key: (-counts[key], key))


def _top(counts: Counter) -> list[tuple[str, int]]:
    """The most frequent entries, ties broken alphabetically."""
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:TOP_ENTRIES]


def _shorten(text: str | None) -> str | None:
    """Text up to DESCRIPTION_PREVIEW characters; a shortened text ends with "…"."""
    if text is None or len(text) <= DESCRIPTION_PREVIEW:
        return text
    return text[:DESCRIPTION_PREVIEW] + "…"
