from fastapi.testclient import TestClient

from archive_manager import __version__
from archive_manager.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "application": "archive-manager"}


def test_status_endpoint() -> None:
    response = client.get("/api/status")

    assert response.status_code == 200
    assert response.json()["name"] == "ComicForge"
    assert response.json()["version"] == __version__
    assert response.json()["phase"] == "mapped-folder-selection"
    assert response.json()["application_id"] == "archive-manager"
