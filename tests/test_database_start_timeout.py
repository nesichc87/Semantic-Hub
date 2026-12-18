import pytest

from app.config import DEFAULT_DATABASE_START_TIMEOUT, database_start_timeout


VARIABLE = "SEMANTIC_HUB_DATABASE_START_TIMEOUT"


def test_default_is_a_single_attempt():
    assert DEFAULT_DATABASE_START_TIMEOUT == 0
    assert database_start_timeout({}) == 0
    assert database_start_timeout({VARIABLE: ""}) == 0


@pytest.mark.parametrize(("value", "seconds"), [("60", 60), ("0", 0), (" 2.5 ", 2.5)])
def test_timeout_from_variable(value, seconds):
    assert database_start_timeout({VARIABLE: value}) == seconds


@pytest.mark.parametrize("value", ["sixty", "-1", "nan", "inf"])
def test_invalid_timeout_is_rejected(value):
    with pytest.raises(ValueError, match=VARIABLE):
        database_start_timeout({VARIABLE: value})
