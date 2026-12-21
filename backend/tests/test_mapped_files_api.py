from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi.testclient import TestClient

from comicsmith.main import app

client = TestClient(app)


def make_cbz(path: Path) -> None:
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page")
        archive.writestr("ComicInfo.xml", b"<ComicInfo><Series>Batman</Series><Number>1</Number></ComicInfo>")


def test_browse_mapped_root_and_subdirectory(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "Batman").mkdir()
    make_cbz(tmp_path / "Batman" / "Batman 001.cbz")
    (tmp_path / "ignore.txt").write_text("not a comic")
    monkeypatch.setenv("COMICSMITH_COMICS_DIR", str(tmp_path))

    root = client.get("/api/files")
    assert root.status_code == 200
    assert [(entry["name"], entry["kind"]) for entry in root.json()["entries"]] == [("Batman", "directory")]

    folder = client.get("/api/files", params={"path": "Batman"})
    assert folder.status_code == 200
    assert folder.json()["entries"][0]["name"] == "Batman 001.cbz"


def test_inspect_selected_mapped_file_without_upload(tmp_path: Path, monkeypatch) -> None:
    make_cbz(tmp_path / "Batman 001.cbz")
    original = (tmp_path / "Batman 001.cbz").read_bytes()
    monkeypatch.setenv("COMICSMITH_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/inspect-mapped", json={"paths": ["Batman 001.cbz"]})
    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["ok"] is True
    assert result["inspection"]["metadata"]["series"] == "Batman"
    evidence = result["inspection"]["identification_evidence"]
    assert evidence["series"] == "Batman"
    assert evidence["filename"] == "Batman 001.cbz"
    assert evidence["directory_names"] == []
    assert evidence["publication_type"] == "single_issue"
    assert (tmp_path / "Batman 001.cbz").read_bytes() == original


def test_rejects_parent_traversal(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("COMICSMITH_COMICS_DIR", str(tmp_path))
    response = client.get("/api/files", params={"path": "../"})
    assert response.status_code == 400


def test_does_not_follow_symlink_directories(tmp_path: Path, monkeypatch) -> None:
    outside = tmp_path.parent / (tmp_path.name + "-outside")
    outside.mkdir()
    (outside / "secret.cbz").write_bytes(b"not a real archive")
    (tmp_path / "escape").symlink_to(outside, target_is_directory=True)
    monkeypatch.setenv("COMICSMITH_COMICS_DIR", str(tmp_path))

    response = client.get("/api/files")
    assert response.status_code == 200
    assert response.json()["entries"] == []


def test_inspect_selected_folder_recursively(tmp_path: Path, monkeypatch) -> None:
    nested = tmp_path / "Publisher" / "Series"
    nested.mkdir(parents=True)
    make_cbz(nested / "Issue 001.cbz")
    monkeypatch.setenv("COMICSMITH_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/inspect-folder", json={"path": "Publisher"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_found"] == 1
    assert payload["truncated"] is False
    assert payload["results"][0]["path"] == "Publisher/Series/Issue 001.cbz"
    assert payload["results"][0]["ok"] is True



def test_mapped_inspection_keeps_collected_issue_range_and_prior_provider_id(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "Publisher" / "Example"
    folder.mkdir(parents=True)
    archive_path = folder / "Example Vol 2 TPB.cbz"
    with ZipFile(archive_path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page")
        archive.writestr(
            "ComicInfo.xml",
            b"<ComicInfo><Series>Example</Series><Number>2-7</Number><Volume>2</Volume>"
            b"<Format>Trade Paperback</Format><Notes>ComicVine ID: 12345</Notes></ComicInfo>",
        )
    monkeypatch.setenv("COMICSMITH_COMICS_DIR", str(tmp_path))

    response = client.post(
        "/api/comics/inspect-mapped",
        json={"paths": ["Publisher/Example/Example Vol 2 TPB.cbz"]},
    )
    assert response.status_code == 200
    inspection = response.json()["results"][0]["inspection"]
    evidence = inspection["identification_evidence"]
    assert inspection["metadata"]["issue_number"] == "2-7"
    assert inspection["metadata"]["volume"] == "2"
    assert evidence["issue_number"] == "2-7"
    assert evidence["issue_range"] == {"raw": "2-7", "start": "2", "end": "7"}
    assert evidence["volume"] == "2"
    assert evidence["publication_type"] == "trade_paperback"
    assert evidence["directory_names"] == ["Publisher", "Example"]
    assert evidence["comicvine_ids"] == ["12345"]
