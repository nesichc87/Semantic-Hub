"""Format detection for the preview of new sources.

Formats are those of the generic source types: turtle, json-ld and xml
(RDF), xsd, xlsx and csv. Unknown or ambiguous hints (for example .xml,
which may be RDF/XML or an XML schema) give None instead of a guess.
"""

import re
from urllib.parse import urlsplit


EXTENSIONS = {
    "ttl": "turtle",
    "jsonld": "json-ld",
    "json": "json-ld",
    "rdf": "xml",
    "owl": "xml",
    "xsd": "xsd",
    "xlsx": "xlsx",
    "csv": "csv",
}

CONTENT_TYPES = {
    "text/turtle": "turtle",
    "application/x-turtle": "turtle",
    "application/ld+json": "json-ld",
    "application/json": "json-ld",
    "application/rdf+xml": "xml",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "text/csv": "csv",
}

GITHUB_VIEW = re.compile(r"https://github\.com/([^/]+)/([^/]+)/blob/(.+)")


def format_from_location(location: str) -> str | None:
    """Format from the file extension of the last path segment, else None."""
    name = urlsplit(location).path.rsplit("/", 1)[-1].lower()
    _, dot, extension = name.rpartition(".")
    if not dot:
        return None
    return EXTENSIONS.get(extension)


def format_from_content_type(content_type: str) -> str | None:
    """Format from a content type (lower case, without parameters), else None."""
    return CONTENT_TYPES.get(content_type)


def raw_github_url(url: str) -> str:
    """Rewrite a GitHub view link (.../blob/...) to the raw file; other URLs stay unchanged."""
    match = GITHUB_VIEW.fullmatch(url)
    if match is None:
        return url
    owner, repo, path = match.groups()
    return f"https://raw.githubusercontent.com/{owner}/{repo}/{path}"