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


def test_redesigned_compatibility_routes_redirect_to_root():
    client = TestClient(main.app)
    for path in ("/redesigned", "/redesigned/"):
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 308
        assert response.headers["location"] == "/"
