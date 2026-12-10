import logging

import pytest

from app.registry.overlaps import namespace_of, overlap_report
from app.sources.base import SemanticSource


class FakeSource(SemanticSource):
    """Source with names, IRIs and equivalences given per semantic ID."""

    def __init__(self, names, equivalents=None, iris=None, fail=False):
        self._names = names
        self._equivalents = equivalents or {}
        self._iris = iris or {}
        self.fail = fail

    def can_resolve(self, semantic_id: str) -> bool:
        return semantic_id in self._names

    def resolve(self, semantic_id: str):
        raise NotImplementedError

    def suggest(self, query: str) -> list[str]:
        return []

    def names(self) -> dict[str, list[str]]:
        if self.fail:
            raise RuntimeError("source unavailable")
        return self._names

    def equivalents(self) -> dict[str, set[str]]:
        return self._equivalents

    def find(self, reference: str) -> str | None:
        if reference in self._names:
            return reference
        return self._iris.get(reference)


class BuiltinLikeSource(SemanticSource):
    """Source without names and find, like the built-in sources."""

    def can_resolve(self, semantic_id: str) -> bool:
        return False

    def resolve(self, semantic_id: str):
        raise NotImplementedError

    def suggest(self, query: str) -> list[str]:
        return []


def make_qudt():
    return FakeSource(
        names={"qudt:M": ["Metre"], "qudt:KiloGM": ["Kilogram"], "qudt:SEC": ["Second"]},
        equivalents={
            "qudt:M": {"http://si.example/metre", "ucum:m"},
            "qudt:KiloGM": {"http://si.example/kilogram", "ucum:kg", "https://unece.example/codes#KGM"},
        },
        iris={"http://qudt.example/M": "qudt:M"},
    )


def make_si():
    return FakeSource(
        names={"si:metre": ["metre"], "si:kilogram": ["kilogram"], "si:second": ["second"]},
        equivalents={"si:metre": {"http://qudt.example/M", "si:second"}},
        iris={"http://si.example/metre": "si:metre", "http://si.example/kilogram": "si:kilogram"},
    )


def test_confirmed_pairs_are_reported_once_in_source_order():
    report = overlap_report([("si", make_si()), ("qudt", make_qudt())])

    assert report["confirmed"] == [
        {"source_a": "qudt", "a": "qudt:KiloGM", "source_b": "si", "b": "si:kilogram"},
        {"source_a": "qudt", "a": "qudt:M", "source_b": "si", "b": "si:metre"},
    ]


def test_targets_in_no_compared_source_are_counted_per_namespace():
    report = overlap_report([("qudt", make_qudt()), ("si", make_si())])

    assert report["external"] == [
        {"namespace": "ucum:", "references": 2},
        {"namespace": "https://unece.example/codes#", "references": 1},
    ]


def test_candidates_have_the_same_normalized_name_and_no_confirmed_link():
    qudt = FakeSource({"qudt:SEC": ["Second"], "qudt:M2": ["Square_Metre"], "qudt:X": ["second"]})
    si = FakeSource({"si:second": ["second"], "si:squareMetre": ["square metre"]})

    report = overlap_report([("qudt", qudt), ("si", si)])

    assert report["candidates"] == [
        {"name": "squaremetre", "source_a": "qudt", "a": "qudt:M2", "source_b": "si", "b": "si:squareMetre"},
        {"name": "second", "source_a": "qudt", "a": "qudt:SEC", "source_b": "si", "b": "si:second"},
        {"name": "second", "source_a": "qudt", "a": "qudt:X", "source_b": "si", "b": "si:second"},
    ]
    assert report["confirmed"] == []


def test_confirmed_pairs_are_not_candidates():
    report = overlap_report([("qudt", make_qudt()), ("si", make_si())])

    assert [(hit["a"], hit["b"]) for hit in report["candidates"]] == [("qudt:SEC", "si:second")]


def test_unsupported_and_failing_sources_are_skipped(caplog):
    caplog.set_level(logging.WARNING)
    sources = [
        ("kbl", BuiltinLikeSource()),
        ("broken", FakeSource({}, fail=True)),
        ("qudt", make_qudt()),
        ("si", make_si()),
    ]

    report = overlap_report(sources)

    assert report["skipped"] == [
        {"source": "kbl", "reason": "unsupported"},
        {"source": "broken", "reason": "failed"},
    ]
    assert len(report["confirmed"]) == 2
    assert "broken" in caplog.text


def test_with_candidate_only_pairs_with_the_candidate_are_reported():
    ucum = FakeSource({"ucum:m": ["metre"]}, equivalents={"ucum:m": {"http://other.example/units/m"}})

    report = overlap_report([("qudt", make_qudt()), ("si", make_si())], candidate=("ucum", ucum))

    assert report["confirmed"] == [
        {"source_a": "qudt", "a": "qudt:M", "source_b": "ucum", "b": "ucum:m"},
    ]
    assert report["external"] == [{"namespace": "http://other.example/units/", "references": 1}]
    assert report["candidates"] == [
        {"name": "metre", "source_a": "si", "a": "si:metre", "source_b": "ucum", "b": "ucum:m"},
    ]
    assert report["skipped"] == []


def test_without_sources_the_report_is_empty():
    assert overlap_report([]) == {"confirmed": [], "external": [], "candidates": [], "skipped": []}


@pytest.mark.parametrize(
    ("reference", "expected"),
    [
        ("http://qudt.org/vocab/unit/M", "http://qudt.org/vocab/unit/"),
        ("https://example.org/codes#KGM", "https://example.org/codes#"),
        ("https://example.org", "https://example.org"),
        ("ucum:mg/dL", "ucum:"),
        ("plain", "plain"),
    ],
)
def test_namespace_of_target(reference, expected):
    assert namespace_of(reference) == expected