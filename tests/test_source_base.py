from app.sources.mock import MockSemanticSource
from app.sources.ranking import UNRANKED


def test_suggest_ranked_marks_suggestions_of_a_source_without_ranks_as_unranked():
    source = MockSemanticSource()

    assert source.suggest_ranked("example") == [(UNRANKED, "mock:Example")]