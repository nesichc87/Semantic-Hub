import pytest
from fastapi.testclient import TestClient

from app.api.routes import semantic
from app.main import app
from app.sources.unavailable import UnavailableSource


def test_is_responsible_for_its_prefixes():
    source = UnavailableSource(["m:", "u:"], "Source 'main' is loading")

    assert source.can_resolve("m:Wire")
    assert source.can_resolve("u:Length")
    assert not source.can_resolve("x:Wire")


def test_resolve_reports_the_reason():
    with pytest.raises(RuntimeError, match="is loading"):
        UnavailableSource(["m:"], "Source 'main' is loading").resolve("m:Wire")


def test_suggest_returns_nothing():
    assert UnavailableSource(["m:"], "Source 'main' is loading").suggest("wire") == []


def test_route_answers_503_for_terms_of_unavailable_source():
    semantic.registry.register("unavailable-test", UnavailableSource(["zz:"], "Source is loading"))
    try:
        response = TestClient(app).get("/api/resolve/zz:Thing")
    finally:
        semantic.registry.unregister("unavailable-test")

    assert response.status_code == 503