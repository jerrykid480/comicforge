from archive_manager import main
from fastapi.testclient import TestClient


def test_root_route_serves_the_primary_frontend_entry(tmp_path, monkeypatch):
    index = tmp_path / "index.html"
    index.write_text("<!doctype html><title>ComicForge</title>", encoding="utf-8")
    monkeypatch.setattr(main, "frontend_dist", tmp_path)

    response = TestClient(main.app).get("/")

    assert response.status_code == 200
    assert response.text == "<!doctype html><title>ComicForge</title>"
    assert response.headers["content-type"].startswith("text/html")
