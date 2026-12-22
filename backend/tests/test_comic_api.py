from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi.testclient import TestClient

from archive_manager.main import app

client = TestClient(app)


def make_cbz() -> bytes:
    stream = BytesIO()
    with ZipFile(stream, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page")
        archive.writestr("ComicInfo.xml", b"<ComicInfo><Series>Batman</Series><Number>1</Number></ComicInfo>")
    return stream.getvalue()


def test_inspect_comic_upload() -> None:
    response = client.post(
        "/api/comics/inspect",
        files={"file": ("Batman 001.cbz", make_cbz(), "application/zip")},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["archive_type"] == "cbz"
    assert payload["page_count"] == 1
    assert payload["metadata"]["series"] == "Batman"


def test_inspect_rejects_unsupported_extension() -> None:
    response = client.post(
        "/api/comics/inspect",
        files={"file": ("comic.zip", b"not used", "application/zip")},
    )
    assert response.status_code == 415


def test_inspect_rejects_invalid_cbr() -> None:
    response = client.post(
        "/api/comics/inspect",
        files={"file": ("broken.cbr", b"not a RAR archive", "application/octet-stream")},
    )
    assert response.status_code == 422


def test_inspect_rejects_invalid_cbz() -> None:
    response = client.post(
        "/api/comics/inspect",
        files={"file": ("broken.cbz", b"not a zip", "application/zip")},
    )
    assert response.status_code == 422
