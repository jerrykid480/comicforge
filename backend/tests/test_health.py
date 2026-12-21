from fastapi.testclient import TestClient

from comicsmith import __version__
from comicsmith.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "application": "comicsmith"}


def test_status_endpoint() -> None:
    response = client.get("/api/status")

    assert response.status_code == 200
    assert response.json()["name"] == "ComicSmith"
    assert response.json()["version"] == __version__
    assert response.json()["phase"] == "mapped-folder-selection"
