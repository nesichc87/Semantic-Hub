import pytest

from app.sources.generic.formats import (
    format_from_content_type,
    format_from_location,
    raw_github_url,
)


@pytest.mark.parametrize(
    "location, expected",
    [
        ("https://example.org/vocab.ttl", "turtle"),
        ("https://example.org/context.jsonld", "json-ld"),
        ("https://example.org/data.json", "json-ld"),
        ("https://example.org/onto.rdf", "xml"),
        ("https://example.org/onto.owl", "xml"),
        ("https://example.org/kbl.xsd", "xsd"),
        ("https://example.org/units.xlsx", "xlsx"),
        ("https://example.org/units.csv", "csv"),
        ("https://example.org/VOCAB.TTL?version=2#top", "turtle"),
    ],
)
def test_format_from_location(location, expected):
    assert format_from_location(location) == expected


@pytest.mark.parametrize(
    "location",
    [
        "https://qudt.org/vocab/unit/",
        "https://example.org/data.xml",
        "https://example.org/ttl/readme",
        "https://example.org/vocab.nt",
    ],
)
def test_format_from_location_is_none_if_unknown_or_ambiguous(location):
    assert format_from_location(location) is None


@pytest.mark.parametrize(
    "content_type, expected",
    [
        ("text/turtle", "turtle"),
        ("application/x-turtle", "turtle"),
        ("application/ld+json", "json-ld"),
        ("application/json", "json-ld"),
        ("application/rdf+xml", "xml"),
        ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
        ("text/csv", "csv"),
    ],
)
def test_format_from_content_type(content_type, expected):
    assert format_from_content_type(content_type) == expected


@pytest.mark.parametrize(
    "content_type",
    ["", "application/xml", "text/xml", "text/plain", "application/octet-stream"],
)
def test_format_from_content_type_is_none_if_unknown_or_ambiguous(content_type):
    assert format_from_content_type(content_type) is None


def test_raw_github_url_rewrites_view_links():
    url = "https://github.com/LiUSemWeb/DPPO/blob/dev/ontology/dpp-core.ttl"

    assert raw_github_url(url) == (
        "https://raw.githubusercontent.com/LiUSemWeb/DPPO/dev/ontology/dpp-core.ttl"
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/LiUSemWeb/DPPO",
        "https://raw.githubusercontent.com/a/b/main/x.ttl",
        "https://example.org/a/blob/b/c.ttl",
    ],
)
def test_raw_github_url_keeps_other_urls(url):
    assert raw_github_url(url) == url