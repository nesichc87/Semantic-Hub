import pytest

from app.sources.ranking import EXACT, PREFIX, SUBSTRING, UNRANKED, rank_matches, rank_scored


def test_rank_matches_orders_exact_before_prefix_before_substring():
    candidates = {
        "x:a": ["Millimetre"],
        "x:b": ["Metre per Second"],
        "x:c": ["Metre"],
    }

    assert rank_matches("metre", candidates) == ["x:c", "x:b", "x:a"]


def test_rank_matches_excludes_candidates_without_match():
    candidates = {
        "x:a": ["Metre"],
        "x:b": ["Foot"],
    }

    assert rank_matches("metre", candidates) == ["x:a"]


def test_rank_matches_uses_best_matching_text_of_a_candidate():
    candidates = {
        "x:a": ["Metre per Second"],
        "x:b": ["MilliM", "Metre"],
    }

    assert rank_matches("metre", candidates) == ["x:b", "x:a"]


def test_rank_matches_sorts_alphabetically_within_the_same_rank():
    candidates = {
        "x:b": ["Millimetre"],
        "x:a": ["Centimetre"],
    }

    assert rank_matches("metre", candidates) == ["x:a", "x:b"]


def test_rank_matches_is_case_insensitive_and_ignores_surrounding_whitespace():
    candidates = {"x:a": ["Metre"]}

    assert rank_matches("  METRE  ", candidates) == ["x:a"]


def test_rank_matches_returns_empty_list_for_blank_query():
    candidates = {"x:a": ["Metre"]}

    assert rank_matches("   ", candidates) == []

@pytest.mark.parametrize("query", ["part version", "part_version", "Part-Version", "partversion"])
def test_rank_matches_ignores_case_spaces_underscores_and_hyphens(query):
    candidates = {"x:a": ["PartVersion"]}

    assert rank_matches(query, candidates) == ["x:a"]


def test_rank_matches_ranks_after_ignoring_separators():
    candidates = {
        "x:a": ["Metre"],
        "x:b": ["MetrePerSecond"],
    }

    assert rank_matches("metre per", candidates) == ["x:b"]


def test_rank_matches_returns_empty_list_for_query_of_separators_only():
    candidates = {"x:a": ["a_-b"]}

    assert rank_matches(" _- ", candidates) == []


def test_rank_scored_returns_each_identifier_with_its_rank():
    candidates = {
        "x:a": ["Millimetre"],
        "x:b": ["Metre per Second"],
        "x:c": ["Metre"],
    }

    assert rank_scored("metre", candidates) == [
        (EXACT, "x:c"),
        (PREFIX, "x:b"),
        (SUBSTRING, "x:a"),
    ]


def test_rank_scored_returns_empty_list_for_blank_query():
    candidates = {"x:a": ["Metre"]}

    assert rank_scored("   ", candidates) == []


def test_rank_scored_puts_properties_after_all_concepts_and_before_unranked():
    concepts = {"x:Millimetre": ["Millimetre"], "x:Metre": ["Metre"]}
    properties = {"x:perMetre": ["perMetre"], "x:metreSymbol": ["metreSymbol"], "x:metre": ["metre"]}

    ranked = rank_scored("metre", concepts, properties)

    assert [semantic_id for _, semantic_id in ranked] == [
        "x:Metre",
        "x:Millimetre",
        "x:metre",
        "x:metreSymbol",
        "x:perMetre",
    ]
    assert ranked[:2] == [(EXACT, "x:Metre"), (SUBSTRING, "x:Millimetre")]
    ranks = [rank for rank, _ in ranked]
    assert len(set(ranks)) == 5
    assert max(ranks) < UNRANKED
