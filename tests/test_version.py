import re
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

DEVELOPMENT_DOC = Path(__file__).parent.parent / "docs" / "development.md"


def newest_documented_release() -> str:
    """Return the version in the last row of the tag table, without the leading "v"."""
    text = DEVELOPMENT_DOC.read_text(encoding="utf-8")
    return re.findall(r"^\| `v(\d+\.\d+\.\d+)` \|", text, flags=re.MULTILINE)[-1]


def test_application_reports_the_newest_documented_release():
    expected = newest_documented_release()

    assert app.version == expected
    assert TestClient(app).get("/").json()["version"] == expected
