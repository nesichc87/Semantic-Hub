"""Reads a JSON-LD context and lists the namespaces it refers to.

The context is read as plain JSON. Imported contexts are listed, never fetched.
"""

import json
from collections import Counter

ABSOLUTE = ("http://", "https://")
NAMESPACE_ENDINGS = ("/", "#")


def describe_context(raw: bytes) -> dict:
    """Lists the namespaces and imported contexts of a JSON-LD context.

    Each namespace carries the prefix bound to it (or None) and the number of
    places in the context that refer to it: term definitions and @vocab.
    Datatypes in @type are not counted. Prefixes from nested contexts are
    collected in one table; the first definition of a prefix wins.
    """
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise ValueError(f"Could not parse the data as JSON: {exc}") from exc
    if not isinstance(data, dict) or "@context" not in data:
        raise ValueError("The data contains no @context.")

    prefixes: dict[str, str] = {}
    vocabs: list[str] = []
    terms: list[str] = []
    imports: list[str] = []
    _walk(data["@context"], prefixes, vocabs, terms, imports)

    references = Counter()
    for iri in vocabs:
        namespace = _expand(iri, prefixes)
        if namespace is not None:
            references[namespace] += 1
    for iri in terms:
        namespace = _term_namespace(iri, prefixes)
        if namespace is not None:
            references[namespace] += 1

    bound = {}
    for prefix, namespace in sorted(prefixes.items()):
        bound.setdefault(namespace, prefix)
    namespaces = set(bound) | set(references)
    rows = [
        {"namespace": ns, "prefix": bound.get(ns), "references": references[ns]}
        for ns in namespaces
    ]
    rows.sort(key=lambda row: (-row["references"], row["namespace"]))
    return {"namespaces": rows, "imports": list(dict.fromkeys(imports))}


def _walk(context, prefixes, vocabs, terms, imports) -> None:
    if isinstance(context, list):
        for item in context:
            _walk(item, prefixes, vocabs, terms, imports)
        return
    if isinstance(context, str):
        imports.append(context)
        return
    if not isinstance(context, dict):
        return
    for key, value in context.items():
        if key == "@vocab":
            if isinstance(value, str):
                vocabs.append(value)
            continue
        if key.startswith("@"):
            continue
        iri = value.get("@id") if isinstance(value, dict) else value
        if isinstance(iri, str):
            if iri.startswith(ABSOLUTE) and iri.endswith(NAMESPACE_ENDINGS):
                prefixes.setdefault(key, iri)
            else:
                terms.append(iri)
        if isinstance(value, dict) and "@context" in value:
            _walk(value["@context"], prefixes, vocabs, terms, imports)


def _expand(iri: str, prefixes: dict[str, str]) -> str | None:
    if iri.startswith(ABSOLUTE):
        return iri
    prefix, colon, rest = iri.partition(":")
    if colon and prefix in prefixes:
        return prefixes[prefix] + rest
    return None


def _term_namespace(iri: str, prefixes: dict[str, str]) -> str | None:
    if iri.startswith(ABSOLUTE):
        cut = max(iri.rfind("#"), iri.rfind("/"))
        return iri[: cut + 1]
    prefix, colon, _ = iri.partition(":")
    if colon and prefix in prefixes:
        return prefixes[prefix]
    return None