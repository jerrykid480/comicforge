from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi.testclient import TestClient

from archive_manager.main import app

client = TestClient(app)


def make_cbz(path: Path) -> None:
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page")
        archive.writestr("ComicInfo.xml", b"<ComicInfo><Series>Batman</Series><Volume>1</Volume><Number>1</Number></ComicInfo>")


def test_browse_mapped_root_and_subdirectory(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "Batman").mkdir()
    make_cbz(tmp_path / "Batman" / "Batman 001.cbz")
    (tmp_path / "ignore.txt").write_text("not a comic")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    root = client.get("/api/files")
    assert root.status_code == 200
    assert [(entry["name"], entry["kind"]) for entry in root.json()["entries"]] == [("Batman", "directory")]

    folder = client.get("/api/files", params={"path": "Batman"})
    assert folder.status_code == 200
    assert folder.json()["entries"][0]["name"] == "Batman 001.cbz"


def test_inspect_selected_mapped_file_without_upload(tmp_path: Path, monkeypatch) -> None:
    make_cbz(tmp_path / "Batman 001.cbz")
    original = (tmp_path / "Batman 001.cbz").read_bytes()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/inspect-mapped", json={"paths": ["Batman 001.cbz"]})
    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["ok"] is True
    assert result["inspection"]["metadata"]["series"] == "Batman"
    assert (tmp_path / "Batman 001.cbz").read_bytes() == original


def test_rejects_parent_traversal(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    response = client.get("/api/files", params={"path": "../"})
    assert response.status_code == 400


def test_does_not_follow_symlink_directories(tmp_path: Path, monkeypatch) -> None:
    outside = tmp_path.parent / (tmp_path.name + "-outside")
    outside.mkdir()
    (outside / "secret.cbz").write_bytes(b"not a real archive")
    (tmp_path / "escape").symlink_to(outside, target_is_directory=True)
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.get("/api/files")
    assert response.status_code == 200
    assert response.json()["entries"] == []


def test_inspect_selected_folder_is_non_recursive_by_default(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "Publisher"
    nested = folder / "Series"
    nested.mkdir(parents=True)
    make_cbz(folder / "Direct Issue.cbz")
    make_cbz(nested / "Nested Issue.cbz")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/inspect-folder", json={"path": "Publisher"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_found"] == 1
    assert payload["truncated"] is False
    assert [item["path"] for item in payload["results"]] == ["Publisher/Direct Issue.cbz"]
    assert payload["results"][0]["ok"] is True


def test_inspect_selected_folder_recursively_when_requested(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "Publisher"
    nested = folder / "Series"
    nested.mkdir(parents=True)
    make_cbz(folder / "Direct Issue.cbz")
    make_cbz(nested / "Nested Issue.cbz")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/inspect-folder", json={"path": "Publisher", "recursive": True})
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_found"] == 2
    assert payload["truncated"] is False
    assert {item["path"] for item in payload["results"]} == {
        "Publisher/Direct Issue.cbz",
        "Publisher/Series/Nested Issue.cbz",
    }
    assert all(item["ok"] for item in payload["results"])


def test_save_metadata_replaces_cbz_without_backup(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Batman 001.cbz"
    make_cbz(source)
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/save-metadata", json={
        "path": "Batman 001.cbz",
        "updates": {"series": "Detective Comics", "issue_number": "2", "writer": "Writer Name"},
    })

    assert response.status_code == 200
    assert response.json()["inspection"]["metadata"]["series"] == "Detective Comics"
    assert response.json()["inspection"]["metadata"]["issue_number"] == "2"
    assert response.json()["inspection"]["metadata"]["writer"] == "Writer Name"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["Batman 001.cbz"]
    with ZipFile(source, "r") as archive:
        assert archive.read("001.jpg") == b"page"


def test_invalid_metadata_does_not_modify_original_cbz(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Batman 001.cbz"
    make_cbz(source)
    original = source.read_bytes()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/save-metadata", json={
        "path": "Batman 001.cbz",
        "updates": {"month": "13"},
    })

    assert response.status_code == 422
    assert source.read_bytes() == original
    assert sorted(path.name for path in tmp_path.iterdir()) == ["Batman 001.cbz"]


def test_save_metadata_rejects_invalid_cbr_and_parent_traversal(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "comic.cbr").write_bytes(b"not a cbz")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    cbr = client.post("/api/comics/save-metadata", json={"path": "comic.cbr", "updates": {"title": "x"}})
    traversal = client.post("/api/comics/save-metadata", json={"path": "../comic.cbz", "updates": {"title": "x"}})

    assert cbr.status_code == 422
    assert traversal.status_code == 400


def test_save_metadata_converts_cbr_to_cbz_and_deletes_original(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Batman 001.cbr"
    source.write_bytes(b"original CBR bytes")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    def stage_conversion(_source: Path, staged: Path, _updates: dict) -> Path:
        with ZipFile(staged, "w", ZIP_DEFLATED) as archive:
            archive.writestr("001.jpg", b"unchanged page bytes")
            archive.writestr(
                "ComicInfo.xml",
                b"<ComicInfo><Series>Batman</Series><Number>2</Number></ComicInfo>",
            )
        return staged

    monkeypatch.setattr(
        "archive_manager.services.metadata_save.stage_cbr_as_cbz_metadata_update",
        stage_conversion,
    )
    response = client.post("/api/comics/save-metadata", json={
        "path": "Batman 001.cbr",
        "updates": {"issue_number": "2"},
    })

    assert response.status_code == 200
    payload = response.json()
    assert payload["path"] == "Batman 001.cbz"
    assert payload["converted_from_cbr"] is True
    assert payload["original_cbr_deleted"] is True
    assert payload["inspection"]["archive_type"] == "cbz"
    assert payload["inspection"]["metadata"]["series"] == "Batman"
    assert not source.exists()
    with ZipFile(tmp_path / "Batman 001.cbz", "r") as archive:
        assert archive.read("001.jpg") == b"unchanged page bytes"


def test_cbr_conversion_does_not_overwrite_existing_cbz(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Batman 001.cbr"
    source.write_bytes(b"original CBR bytes")
    destination = tmp_path / "Batman 001.cbz"
    destination.write_bytes(b"existing CBZ bytes")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/save-metadata", json={
        "path": "Batman 001.cbr",
        "updates": {"title": "Updated"},
    })

    assert response.status_code == 409
    assert source.read_bytes() == b"original CBR bytes"
    assert destination.read_bytes() == b"existing CBZ bytes"


def test_rename_preview_uses_comic_metadata_without_modifying_files(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "old-name.cbz"
    make_cbz(source)
    original = source.read_bytes()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/rename-preview", json={
        "paths": ["old-name.cbz"],
        "format": "{series} #{issue}",
    })

    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["ok"] is True
    assert result["new_name"] == "Batman #001.cbz"
    assert source.read_bytes() == original
    assert not (tmp_path / "Batman #001.cbz").exists()


def test_rename_preview_marks_identical_filename_as_unchanged(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Batman #001.cbz"
    make_cbz(source)
    original = source.read_bytes()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/rename-preview", json={
        "paths": ["Batman #001.cbz"],
        "format": "{series} #{issue}",
    })

    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["ok"] is True
    assert result["unchanged"] is True
    assert result["old_name"] == result["new_name"] == "Batman #001.cbz"
    assert source.read_bytes() == original


def test_rename_applies_after_preview_and_preserves_archive_contents(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "old-name.cbz"
    make_cbz(source)
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/rename", json={
        "paths": ["old-name.cbz"],
        "format": "{series} #{issue}",
    })

    destination = tmp_path / "Batman #001.cbz"
    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["renamed"] == [{"old_path": "old-name.cbz", "path": "Batman #001.cbz"}]
    assert not source.exists()
    with ZipFile(destination, "r") as archive:
        assert archive.read("001.jpg") == b"page"


def test_rename_preview_blocks_existing_destination_and_unknown_fields(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "old-name.cbz"
    make_cbz(source)
    (tmp_path / "Batman #001.cbz").write_bytes(b"do not overwrite")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    collision = client.post("/api/comics/rename-preview", json={
        "paths": ["old-name.cbz"], "format": "{series} #{issue}",
    })
    invalid = client.post("/api/comics/rename-preview", json={
        "paths": ["old-name.cbz"], "format": "{series} {unknown}",
    })

    assert collision.status_code == 200
    assert collision.json()["results"][0]["ok"] is False
    assert invalid.status_code == 400
    assert source.exists()
    assert (tmp_path / "Batman #001.cbz").read_bytes() == b"do not overwrite"



def test_issue_and_volume_padding_are_independent(tmp_path: Path, monkeypatch) -> None:
    make_cbz(tmp_path / "old-name.cbz")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/rename-preview", json={
        "paths": ["old-name.cbz"],
        "format": "{series} Vol. {volume} #{issue}",
        "issue_padding": 3,
        "volume_padding": 2,
    })

    assert response.status_code == 200
    assert response.json()["results"][0]["new_name"] == "Batman Vol. 01 #001.cbz"


def test_number_padding_can_be_disabled_independently(tmp_path: Path, monkeypatch) -> None:
    make_cbz(tmp_path / "old-name.cbz")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/rename-preview", json={
        "paths": ["old-name.cbz"],
        "format": "{series} Vol. {volume} #{issue}",
        "issue_padding": 0,
        "volume_padding": 3,
    })

    assert response.status_code == 200
    assert response.json()["results"][0]["new_name"] == "Batman Vol. 001 #1.cbz"
