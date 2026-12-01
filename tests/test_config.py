import pytest

from app.config import cookie_secure, source_url


DEFAULT_URL = "https://example.org/source.ttl"


def test_source_url_returns_default_when_variable_is_not_set():
    assert source_url({}, "SEMANTIC_HUB_TEST_URL", DEFAULT_URL) == DEFAULT_URL


def test_source_url_returns_value_from_environment():
    environ = {"SEMANTIC_HUB_TEST_URL": "file:///C:/sources/source.ttl"}

    assert (
        source_url(environ, "SEMANTIC_HUB_TEST_URL", DEFAULT_URL)
        == "file:///C:/sources/source.ttl"
    )


def test_source_url_returns_default_when_variable_is_empty():
    environ = {"SEMANTIC_HUB_TEST_URL": ""}

    assert source_url(environ, "SEMANTIC_HUB_TEST_URL", DEFAULT_URL) == DEFAULT_URL


def test_source_url_ignores_other_variables():
    environ = {"SEMANTIC_HUB_OTHER_URL": "file:///C:/sources/other.ttl"}

    assert source_url(environ, "SEMANTIC_HUB_TEST_URL", DEFAULT_URL) == DEFAULT_URL



COOKIE_SECURE = "SEMANTIC_HUB_COOKIE_SECURE"


def test_cookie_secure_is_off_by_default():
    assert cookie_secure({}) is False
    assert cookie_secure({COOKIE_SECURE: ""}) is False


@pytest.mark.parametrize("value", ["true", "TRUE", "1", "yes", " true "])
def test_cookie_secure_accepts_true_values(value):
    assert cookie_secure({COOKIE_SECURE: value}) is True


@pytest.mark.parametrize("value", ["false", "False", "0", "no"])
def test_cookie_secure_accepts_false_values(value):
    assert cookie_secure({COOKIE_SECURE: value}) is False


def test_cookie_secure_rejects_unknown_values():
    with pytest.raises(ValueError, match=COOKIE_SECURE):
        cookie_secure({COOKIE_SECURE: "ture"})