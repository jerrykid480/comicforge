import json
from io import BytesIO
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from fastapi.testclient import TestClient
from pydantic import ValidationError
from PIL import Image
import pytest

from archive_manager.api.files import InspectMappedRequest, RenameFilesRequest
from archive_manager.api import files as files_api
from archive_manager.services import comic_inspection
from archive_manager.services import storage_paths
from archive_manager.api.settings import settings_store
from archive_manager.services.app_settings import AppSettingsStore
from archive_manager.services.metadata_contract import FIELD_TAGS

from archive_manager.main import app

client = TestClient(app)


def complete_metadata(**values: object) -> dict[str, object]:
    """Build the complete editor payload expected by the metadata-save boundary."""
    metadata: dict[str, object] = {field: None for field in FIELD_TAGS}
    metadata["pages"] = None
    metadata.update(values)
    return metadata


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


def test_browse_and_discover_folder_with_spaces_in_path(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "Y The Last Man"
    nested = folder / "Volume 1"
    nested.mkdir(parents=True)
    make_cbz(folder / "Issue 001.cbz")
    make_cbz(nested / "Issue 002.cbz")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    root = client.get("/api/files")
    assert root.status_code == 200
    assert any(entry["path"] == "Y The Last Man" for entry in root.json()["entries"])

    # Exercise the explicit %20 representation used by the frontend.
    browse = client.get("/api/files?path=Y%20The%20Last%20Man")
    assert browse.status_code == 200
    assert {entry["name"] for entry in browse.json()["entries"]} == {"Issue 001.cbz", "Volume 1"}

    discovery = client.get("/api/comics/discover-folder?path=Y%20The%20Last%20Man")
    assert discovery.status_code == 200
    assert discovery.json()["paths"] == ["Y The Last Man/Issue 001.cbz"]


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


def _use_test_settings(tmp_path: Path, monkeypatch, *, auto_repair: bool = False) -> None:
    monkeypatch.setattr(settings_store, "db_path", tmp_path / "settings.sqlite3")
    settings_store._initialize()
    if auto_repair:
        settings_store.write({"auto_repair": True})


def test_unexpected_inspection_error_does_not_abort_mapped_batch(tmp_path: Path, monkeypatch, caplog) -> None:
    from archive_manager.api import files as files_api

    broken = tmp_path / "Broken.cbz"
    good = tmp_path / "Good.cbz"
    make_cbz(broken)
    make_cbz(good)
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    _use_test_settings(tmp_path, monkeypatch)

    original_inspect_cbz = files_api.inspect_cbz

    def inspect_with_one_unexpected_failure(stream, source_name, **kwargs):
        if source_name == broken.name:
            raise RuntimeError("simulated unexpected archive inspection failure")
        return original_inspect_cbz(stream, source_name, **kwargs)

    monkeypatch.setattr(comic_inspection, "inspect_cbz", inspect_with_one_unexpected_failure)
    response = client.post(
        "/api/comics/inspect-mapped",
        json={"paths": [broken.name, good.name]},
    )

    assert response.status_code == 200
    results = {item["path"]: item for item in response.json()["results"]}
    assert results[broken.name]["ok"] is False
    assert results[broken.name]["error"] == "Unexpected inspection error. Check the server logs for details."
    assert results[good.name]["ok"] is True
    assert results[good.name]["inspection"]["metadata"]["series"] == "Batman"
    assert "Unexpected error inspecting mapped comic Broken.cbz" in caplog.text
    assert "simulated unexpected archive inspection failure" in caplog.text


def test_inspection_prompts_before_legacy_metadata_migration(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "legacy.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page")
        archive.writestr("CoMet.xml", b"<comet><series>Batman</series><title>Legacy title</title></comet>")
    original = source.read_bytes()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    _use_test_settings(tmp_path, monkeypatch)

    inspected = client.post("/api/comics/inspect-mapped", json={"paths": [source.name]})
    item = inspected.json()["results"][0]
    assert item["ok"] is True
    assert item["inspection"]["repair_required"] is True
    assert item["inspection"]["repair_types"] == ["legacy_metadata"]
    assert item["inspection"]["metadata"]["series"] == "Batman"
    assert item["inspection"]["metadata_source"] == "Legacy embedded metadata (not migrated)"
    assert source.read_bytes() == original

    repaired = client.post("/api/comics/repair-metadata", json={"path": source.name})
    assert repaired.status_code == 200
    assert repaired.json()["repairs_applied"] == ["legacy_metadata"]
    assert repaired.json()["inspection"]["legacy_metadata_migration"]["source_formats"] == ["CoMet"]
    assert repaired.json()["inspection"]["repair_methods"] == [
        {"type": "legacy_metadata", "method": "Streamed ZIP rebuild", "priority": "Preferred"},
    ]
    with ZipFile(source) as archive:
        assert "ComicInfo.xml" in archive.namelist()
        assert "CoMet.xml" not in archive.namelist()
        assert b"<Series>Batman</Series>" in archive.read("ComicInfo.xml")


def test_auto_repair_setting_migrates_legacy_metadata_during_inspection(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "auto-repair.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page")
        archive.writestr("CoMet.xml", b"<comet><series>Batman</series></comet>")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    _use_test_settings(tmp_path, monkeypatch, auto_repair=True)

    response = client.post("/api/comics/inspect-mapped", json={"paths": [source.name]})
    inspection = response.json()["results"][0]["inspection"]
    assert inspection["repairs_applied"] == ["legacy_metadata"]
    assert inspection["legacy_metadata_migration"]["source_formats"] == ["CoMet"]
    assert inspection["repair_methods"] == [
        {"type": "legacy_metadata", "method": "Streamed ZIP rebuild", "priority": "Preferred"},
    ]
    assert inspection["metadata_source"] == "ComicInfo.xml"
    assert inspection.get("repair_required") is not True
    with ZipFile(source) as archive:
        assert "ComicInfo.xml" in archive.namelist()
        assert "CoMet.xml" not in archive.namelist()


def test_duplicate_comicinfo_is_inspected_without_rewriting_until_repair(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "duplicates.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page")
        older_info = ZipInfo("ComicInfo.xml", date_time=(2020, 1, 1, 0, 0, 0))
        archive.writestr(older_info, b"<ComicInfo><Series>Older</Series></ComicInfo>")
        newest_info = ZipInfo("metadata/ComicInfo.xml", date_time=(2025, 1, 1, 0, 0, 0))
        archive.writestr(newest_info, b"<ComicInfo><Series>Newest</Series></ComicInfo>")
    original = source.read_bytes()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    _use_test_settings(tmp_path, monkeypatch)

    inspected = client.post("/api/comics/inspect-mapped", json={"paths": [source.name]})
    item = inspected.json()["results"][0]
    assert item["ok"] is True
    assert item["inspection"]["repair_required"] is True
    assert item["inspection"]["repair_types"] == ["duplicate_comicinfo"]
    assert item["inspection"]["metadata"]["series"] == "Newest"
    assert source.read_bytes() == original

    repaired = client.post("/api/comics/repair-metadata", json={"path": source.name})
    assert repaired.status_code == 200
    assert repaired.json()["repairs_applied"] == ["duplicate_comicinfo"]
    assert repaired.json()["inspection"]["repair_methods"] == [
        {"type": "duplicate_comicinfo", "method": "CBZ copy-and-patch", "priority": "Preferred"},
    ]
    with ZipFile(source) as archive:
        assert [name for name in archive.namelist() if name.lower().endswith("comicinfo.xml")] == ["ComicInfo.xml"]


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
        "updates": complete_metadata(series="Detective Comics", issue_number="2", volume="1", writer="Writer Name"),
    })

    assert response.status_code == 200
    assert response.json()["inspection"]["metadata"]["series"] == "Detective Comics"
    assert response.json()["inspection"]["metadata"]["issue_number"] == "2"
    assert response.json()["inspection"]["metadata"]["writer"] == "Writer Name"
    assert response.json()["xml_action"] == "updated"
    assert response.json()["write_method"] == "CBZ copy-and-patch"
    assert response.json()["write_priority"] == "Preferred"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["Batman 001.cbz"]
    with ZipFile(source, "r") as archive:
        assert archive.read("001.jpg") == b"page"


def test_save_rejects_partial_metadata_payloads(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "partial-update.cbz"
    make_cbz(source)
    original = source.read_bytes()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/save-metadata", json={
        "path": source.name,
        "updates": {"series": "New Series"},
    })

    assert response.status_code == 422
    assert "Complete editor metadata is required" in response.json()["detail"]
    assert source.read_bytes() == original


def test_save_uses_complete_editor_state_without_reading_source_xml(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "legacy-duplicate-writer.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page")
        archive.writestr(
            "ComicInfo.xml",
            b"<ComicInfo><Series>Old Series</Series><Writer>Frank Miller</Writer><writer>Frank Miller</writer></ComicInfo>",
        )
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    monkeypatch.setattr(
        "archive_manager.services.metadata_save.inspect_cbz",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("source XML must not be inspected during save")),
    )

    response = client.post("/api/comics/save-metadata", json={
        "path": source.name,
        "updates": complete_metadata(
            series="Current Series", writer="", title="New Issue", pages=[],
        ),
    })

    assert response.status_code == 200
    with ZipFile(source, "r") as archive:
        xml = archive.read("ComicInfo.xml")
    assert b"<Series>Current Series</Series>" in xml
    assert b"<Title>New Issue</Title>" in xml
    assert b"<Writer>" not in xml
    assert b"Frank Miller" not in xml
    assert b"Old Series" not in xml



def test_save_verifies_canonical_pages_with_blank_type_and_empty_optional_attributes(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "canonical-pages.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page one")
        archive.writestr("002.jpg", b"page two")
        archive.writestr(
            "ComicInfo.xml",
            b'<ComicInfo><Series>Batman</Series><Pages><Page Image="0"/>'
            b'<Page Image="1" Type="Story"/></Pages></ComicInfo>',
        )
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/save-metadata", json={
        "path": source.name,
        "updates": complete_metadata(
            series="Batman Revised",
            pages=[
                {"image": 0, "type": ""},
                {
                    "image": 1,
                    "type": "  Story   ",
                    "double_page": False,
                    "image_size": 0,
                    "key": "",
                    "bookmark": "  ",
                },
            ],
        ),
    })

    assert response.status_code == 200
    assert response.json()["inspection"]["metadata"]["pages"] == [
        {
            "image": 0, "type": "FrontCover", "double_page": False,
            "image_size": 0, "image_width": -1, "image_height": -1,
        },
        {
            "image": 1, "type": "Story", "double_page": False,
            "image_size": 0, "image_width": -1, "image_height": -1,
        },
    ]
    with ZipFile(source, "r") as archive:
        xml = archive.read("ComicInfo.xml")
    assert b'<Page Image="0"' in xml
    assert b'<Page Image="1"' in xml
    assert b'Type="Story"' not in xml
    assert b'DoublePage="false"' not in xml
    assert b'ImageSize="0"' not in xml
    assert b'Type=""' not in xml
    assert b'Key=""' not in xml
    assert b'Bookmark=""' not in xml


def test_save_metadata_writes_filename_fields_and_honors_manual_series_override(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Batman #001.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/save-metadata", json={
        "path": source.name,
        "updates": complete_metadata(series="Batman (2022)", issue_number="1"),
    })

    assert response.status_code == 200
    with ZipFile(source, "r") as archive:
        xml = archive.read("ComicInfo.xml")
    assert b"<Series>Batman (2022)</Series>" in xml
    assert b"<Number>1</Number>" in xml
    assert response.json()["inspection"]["metadata_source"] == "ComicInfo.xml"
    assert response.json()["xml_action"] == "created"
    assert response.json()["write_method"] == "CBZ copy-and-patch"


def test_invalid_metadata_does_not_modify_original_cbz(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Batman 001.cbz"
    make_cbz(source)
    original = source.read_bytes()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/save-metadata", json={
        "path": "Batman 001.cbz",
        "updates": complete_metadata(month="13"),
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

    def stage_conversion(
        _source: Path,
        staged: Path,
        _updates: dict,
        progress_callback=None,
        conversion_method_callback=None,
    ) -> Path:
        with ZipFile(staged, "w", ZIP_DEFLATED) as archive:
            archive.writestr("001.jpg", b"unchanged page bytes")
            archive.writestr(
                "ComicInfo.xml",
                b"<ComicInfo><Series>Batman</Series><Number>2</Number></ComicInfo>",
            )
        if conversion_method_callback:
            conversion_method_callback("CBR → CBZ (bsdtar)")
        return staged

    monkeypatch.setattr(
        "archive_manager.services.metadata_save._archive_has_comicinfo",
        lambda _path: True,
    )
    monkeypatch.setattr(
        "archive_manager.services.metadata_save.stage_cbr_as_cbz_metadata_update",
        stage_conversion,
    )
    response = client.post("/api/comics/save-metadata", json={
        "path": "Batman 001.cbr",
        "updates": complete_metadata(series="Batman", issue_number="2"),
    })

    assert response.status_code == 200
    payload = response.json()
    assert payload["path"] == "Batman 001.cbz"
    assert payload["converted_from_cbr"] is True
    assert payload["original_cbr_deleted"] is True
    assert payload["xml_action"] == "updated"
    assert payload["write_method"] == "CBR → CBZ (bsdtar)"
    assert payload["write_priority"] == "Preferred"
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


def test_rename_preview_supports_official_series_token(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "old-name.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page")
        archive.writestr(
            "ComicInfo.xml",
            b"<ComicInfo><Series>Batman</Series><OfficialSeries>Batman: The Dark Knight Returns</OfficialSeries><Volume>1</Volume><Number>1</Number></ComicInfo>",
        )
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/rename-preview", json={
        "paths": ["old-name.cbz"],
        "format": "{officialseries} #{issue}",
    })

    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["ok"] is True
    assert result["new_name"] == "Batman The Dark Knight Returns #001.cbz"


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


def test_manual_rename_override_preserves_archive_extension_and_contents(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "old-name.cbz"
    make_cbz(source)
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    request = {
        "paths": ["old-name.cbz"],
        "format": "{series} #{issue}",
        "filename_overrides": {"old-name.cbz": "My Custom Batman"},
    }

    preview = client.post("/api/comics/rename-preview", json=request)
    assert preview.status_code == 200
    result = preview.json()["results"][0]
    assert result["new_name"] == "My Custom Batman.cbz"
    assert result["ok"] is True

    response = client.post("/api/comics/rename", json=request)
    destination = tmp_path / "My Custom Batman.cbz"
    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["renamed"] == [{"old_path": "old-name.cbz", "path": "My Custom Batman.cbz"}]
    assert not source.exists()
    with ZipFile(destination, "r") as archive:
        assert archive.read("001.jpg") == b"page"


def test_manual_rename_override_does_not_require_reading_archive_contents(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "damaged.cbz"
    source.write_bytes(b"not a readable archive")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/rename", json={
        "paths": ["damaged.cbz"],
        "format": "{series}",
        "filename_overrides": {"damaged.cbz": "Manually Named"},
    })

    destination = tmp_path / "Manually Named.cbz"
    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["renamed"] == [{"old_path": "damaged.cbz", "path": "Manually Named.cbz"}]
    assert destination.read_bytes() == b"not a readable archive"
    assert not source.exists()


def test_manual_rename_override_blocks_existing_and_duplicate_destinations(tmp_path: Path, monkeypatch) -> None:
    first = tmp_path / "first.cbz"
    second = tmp_path / "second.cbz"
    make_cbz(first)
    make_cbz(second)
    (tmp_path / "Taken.cbz").write_bytes(b"do not overwrite")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    collision = client.post("/api/comics/rename-preview", json={
        "paths": ["first.cbz"],
        "format": "{series}",
        "filename_overrides": {"first.cbz": "Taken"},
    })
    duplicate = client.post("/api/comics/rename-preview", json={
        "paths": ["first.cbz", "second.cbz"],
        "format": "{series}",
        "filename_overrides": {"first.cbz": "Same name", "second.cbz": "Same name"},
    })

    assert collision.status_code == 200
    assert collision.json()["results"][0]["ok"] is False
    assert collision.json()["results"][0]["error"] == "A file with this name already exists."
    assert duplicate.status_code == 200
    duplicate_results = duplicate.json()["results"]
    assert sum(not item["ok"] for item in duplicate_results) == 1
    assert "Multiple selected files" in duplicate_results[1]["error"]
    assert (tmp_path / "Taken.cbz").read_bytes() == b"do not overwrite"
    assert first.exists() and second.exists()


def test_manual_rename_override_rejects_empty_and_unsafe_names(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "old-name.cbz"
    make_cbz(source)
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    for invalid_name in ("", "../outside", "nested/name", "trailing.", "\x01bad"):
        response = client.post("/api/comics/rename-preview", json={
            "paths": ["old-name.cbz"],
            "format": "{series}",
            "filename_overrides": {"old-name.cbz": invalid_name},
        })
        assert response.status_code == 200
        result = response.json()["results"][0]
        assert result["ok"] is False
        assert result.get("new_path") is None
        assert result["error"]
        assert source.exists()
    assert not (tmp_path.parent / "outside.cbz").exists()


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



def test_browse_mapped_files_paginates_more_than_one_thousand_entries(tmp_path: Path, monkeypatch) -> None:
    for index in range(1005):
        (tmp_path / f"Comic {index:04}.cbz").write_bytes(b"archive")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    first = client.get("/api/files", params={"offset": 0, "limit": 400})
    middle = client.get("/api/files", params={"offset": 400, "limit": 400})
    last = client.get("/api/files", params={"offset": 800, "limit": 400})

    assert first.status_code == middle.status_code == last.status_code == 200
    assert first.json()["total"] == 1005
    assert len(first.json()["entries"]) == 400
    assert len(middle.json()["entries"]) == 400
    assert len(last.json()["entries"]) == 205
    assert first.json()["has_more"] is True
    assert last.json()["has_more"] is False
    paths = [entry["path"] for payload in (first.json(), middle.json(), last.json()) for entry in payload["entries"]]
    assert len(paths) == len(set(paths)) == 1005



def test_browse_mapped_files_uses_stable_disk_backed_pages(tmp_path: Path, monkeypatch) -> None:
    for index in range(237):
        (tmp_path / f"Comic {index:04}.cbz").write_bytes(b"archive")
    (tmp_path / "Series").mkdir()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    first = client.get("/api/files", params={"offset": 0, "limit": 100})
    session_id = first.json()["session_id"]
    (tmp_path / "New Comic.cbz").write_bytes(b"archive")
    second = client.get("/api/files", params={"offset": 100, "limit": 100, "session_id": session_id})
    third = client.get("/api/files", params={"offset": 200, "limit": 100, "session_id": session_id})

    assert first.status_code == second.status_code == third.status_code == 200
    assert first.json()["total"] == second.json()["total"] == third.json()["total"] == 238
    assert len(first.json()["entries"]) == len(second.json()["entries"]) == 100
    assert len(third.json()["entries"]) == 38
    assert all(entry["kind"] == "directory" for entry in first.json()["entries"][:1])
    paths = [entry["path"] for payload in (first.json(), second.json(), third.json()) for entry in payload["entries"]]
    assert len(paths) == len(set(paths)) == 238
    assert "New Comic.cbz" not in paths
    from archive_manager.services.discovery_store import DiscoveryStore
    assert DiscoveryStore().db_path.is_file()


def test_browse_mapped_files_rejects_expired_session(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    first = client.get("/api/files")
    response = client.get("/api/files", params={"session_id": "unknown-browse-session"})
    assert first.status_code == 200
    assert response.status_code == 410

def test_discover_folder_paginates_more_than_one_hundred_comics(tmp_path: Path, monkeypatch) -> None:
    for index in range(237):
        (tmp_path / f"Comic {index:04}.cbz").write_bytes(b"archive")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    first = client.get("/api/comics/discover-folder", params={"offset": 0, "limit": 100})
    session_id = first.json()["session_id"]
    second = client.get("/api/comics/discover-folder", params={"offset": 100, "limit": 100, "session_id": session_id})
    third = client.get("/api/comics/discover-folder", params={"offset": 200, "limit": 100, "session_id": session_id})

    assert first.status_code == second.status_code == third.status_code == 200
    assert second.json()["session_id"] == third.json()["session_id"] == session_id
    assert first.json()["total"] == 237
    assert len(first.json()["paths"]) == 100
    assert len(second.json()["paths"]) == 100
    assert len(third.json()["paths"]) == 37
    paths = first.json()["paths"] + second.json()["paths"] + third.json()["paths"]
    assert len(paths) == len(set(paths)) == 237



def test_discover_folder_rejects_expired_or_unknown_snapshot(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    response = client.get("/api/comics/discover-folder", params={
        "session_id": "missing-discovery-session",
    })
    assert response.status_code == 410


def test_discover_folder_recursively_finds_all_comics_and_ignores_symlinks(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "Series"
    nested = folder / "Volumes"
    nested.mkdir(parents=True)
    for index in range(125):
        make_cbz(nested / f"Issue {index:03}.cbz")
    outside = tmp_path.parent / (tmp_path.name + "-outside-discovery")
    outside.mkdir()
    (outside / "outside.cbz").write_bytes(b"not a comic")
    (folder / "outside-link.cbz").symlink_to(outside / "outside.cbz")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.get("/api/comics/discover-folder", params={"path": "Series", "recursive": True, "limit": 200})

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 125
    assert len(payload["paths"]) == 125
    assert all(path.startswith("Series/Volumes/") for path in payload["paths"])


def test_discovery_store_pages_disk_backed_snapshot_across_instances(tmp_path: Path) -> None:
    from archive_manager.services.discovery_store import DiscoveryStore

    store = DiscoveryStore(tmp_path)
    session_id = store.create_snapshot("Library", True, (f"Library/Comic {index:05}.cbz" for index in range(2500)))
    restarted_store = DiscoveryStore(tmp_path)

    total, first = restarted_store.get_page(session_id, "Library", True, 0, 1000)
    _, middle = restarted_store.get_page(session_id, "Library", True, 1000, 1000)
    _, last = restarted_store.get_page(session_id, "Library", True, 2000, 1000)

    assert total == 2500
    assert len(first) == len(middle) == 1000
    assert len(last) == 500
    assert first[0] == "Library/Comic 00000.cbz"
    assert last[-1] == "Library/Comic 02499.cbz"
    assert (tmp_path / "cache" / "discovery.sqlite3").is_file()


def test_discovery_store_keeps_only_four_recent_sessions(tmp_path: Path) -> None:
    from archive_manager.services.discovery_store import DiscoveryStore

    store = DiscoveryStore(tmp_path)
    session_ids = [
        store.create_snapshot(".", False, [f"Comic {index}.cbz"])
        for index in range(5)
    ]

    try:
        store.get_page(session_ids[0], ".", False, 0, 10)
        assert False, "Oldest discovery session should have been evicted"
    except KeyError:
        pass
    assert store.get_page(session_ids[-1], ".", False, 0, 10) == (1, ["Comic 4.cbz"])



def test_cover_cache_identity_uses_shared_file_fingerprint(tmp_path: Path, monkeypatch) -> None:
    comic = tmp_path / "cover.cbz"
    comic.write_bytes(b"archive")
    observed = []

    def fingerprint(path):
        observed.append(path)
        return "shared-v2-fingerprint"

    monkeypatch.setattr(files_api, "file_fingerprint", fingerprint)

    cache_key, etag = files_api._cover_cache_identity(comic)

    expected = sha256(f"{comic}:shared-v2-fingerprint".encode("utf-8")).hexdigest()
    assert observed == [comic]
    assert cache_key == expected
    assert etag == f'"{expected}"'

def test_cover_endpoints_revalidate_and_detect_archive_replacement(tmp_path: Path, monkeypatch) -> None:
    from PIL import Image
    import os

    def write_cover_archive(destination: Path, color: tuple[int, int, int]) -> None:
        image_bytes = BytesIO()
        Image.new("RGB", (24, 32), color).save(image_bytes, format="JPEG")
        with ZipFile(destination, "w", ZIP_DEFLATED) as archive:
            archive.writestr("cover.jpg", image_bytes.getvalue())

    source = tmp_path / "cover.cbz"
    write_cover_archive(source, (255, 0, 0))
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    first = client.get("/api/comics/cover-preview", params={"path": source.name})
    assert first.status_code == 200
    first_etag = first.headers["etag"]
    assert first.headers["cache-control"] == "private, no-cache, must-revalidate"

    unchanged = client.get(
        "/api/comics/cover-preview",
        params={"path": source.name},
        headers={"If-None-Match": first_etag},
    )
    assert unchanged.status_code == 304
    assert unchanged.headers["etag"] == first_etag

    write_cover_archive(source, (0, 0, 255))
    os.utime(source, ns=(source.stat().st_atime_ns, source.stat().st_mtime_ns + 2_000_000_000))

    changed = client.get(
        "/api/comics/cover-preview",
        params={"path": source.name},
        headers={"If-None-Match": first_etag},
    )
    assert changed.status_code == 200
    assert changed.headers["etag"] != first_etag



def test_bulk_inspection_and_rename_requests_accept_500_and_reject_501() -> None:
    paths = [f"comic-{index}.cbz" for index in range(500)]
    assert len(InspectMappedRequest(paths=paths).paths) == 500
    assert len(RenameFilesRequest(paths=paths, format="{series}").paths) == 500

    with pytest.raises(ValidationError):
        InspectMappedRequest(paths=[*paths, "comic-500.cbz"])
    with pytest.raises(ValidationError):
        RenameFilesRequest(paths=[*paths, "comic-500.cbz"], format="{series}")


def test_inspect_folder_caps_results_at_500_and_reports_truncation(tmp_path: Path, monkeypatch) -> None:
    nested = tmp_path / "Series"
    nested.mkdir()
    for index in range(501):
        (nested / f"comic-{index:03}.cbz").touch()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    def fake_inspect(request):
        return {"results": [{"path": path, "ok": False, "error": "test fixture"} for path in request.paths]}

    monkeypatch.setattr("archive_manager.api.files.inspect_mapped_comics", fake_inspect)
    monkeypatch.setattr("archive_manager.api.files.group_inspected_comics", lambda _results: {})
    response = client.post("/api/comics/inspect-folder", json={"path": ".", "recursive": True})

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["results"]) == 500
    assert payload["total_found"] == 501
    assert payload["truncated"] is True



def _cover_jpeg(size: tuple[int, int]) -> bytes:
    output = BytesIO()
    Image.new("RGB", size, "white").save(output, format="JPEG")
    return output.getvalue()


def test_save_metadata_with_cover_replaces_cover_in_same_transaction(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Batman 001.cbz"
    old_cover = _cover_jpeg((50, 75))
    new_cover = _cover_jpeg((100, 150))
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", old_cover)
        archive.writestr("002.jpg", b"unchanged page")
        archive.writestr(
            "ComicInfo.xml",
            f'<ComicInfo><Series>Batman</Series><Pages><Page Image="0" Type="FrontCover" ImageSize="{len(old_cover)}" ImageWidth="50" ImageHeight="75"/></Pages></ComicInfo>'.encode(),
        )
    original = source.read_bytes()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post(
        "/api/comics/save-metadata-with-cover",
        data={"path": source.name, "cover_entry": "001.jpg", "updates": json.dumps(complete_metadata(
            series="Detective Comics", issue_number="1", volume="1",
            pages=[
                {"image": 0, "type": "FrontCover", "image_size": 1, "image_width": 50, "image_height": 75},
                {"image": 1, "type": "Story"},
            ],
        ))},
        files={"replacement_cover": ("replacement.jpg", new_cover, "image/jpeg")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["cover_replaced"] is True
    assert payload["inspection"]["cover_entry"] == "001.jpg"
    assert payload["inspection"]["pages"] == ["001.jpg", "002.jpg"]
    assert payload["inspection"]["metadata"]["series"] == "Detective Comics"
    page = payload["inspection"]["metadata"]["pages"][0]
    assert page["image_size"] == len(new_cover)
    assert page["image_width"] == 100
    assert page["image_height"] == 150
    with ZipFile(source, "r") as archive:
        assert archive.read("001.jpg") == new_cover
        assert archive.read("002.jpg") == b"unchanged page"
    assert source.read_bytes() != original


def test_invalid_cover_upload_leaves_original_cbz_unchanged(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Batman 001.cbz"
    make_cbz(source)
    original = source.read_bytes()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post(
        "/api/comics/save-metadata-with-cover",
        data={"path": source.name, "cover_entry": "001.jpg", "updates": json.dumps(complete_metadata(series="Detective Comics"))},
        files={"replacement_cover": ("not-an-image.jpg", b"not an image", "image/jpeg")},
    )

    assert response.status_code == 422
    assert source.read_bytes() == original


def _make_series_cbz(path: Path, series: str | None = "Batman") -> None:
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page")
        if series is not None:
            archive.writestr(
                "ComicInfo.xml",
                f"<ComicInfo><Series>{series}</Series></ComicInfo>".encode("utf-8"),
            )


def _use_move_history(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)


def test_move_uses_saved_comicinfo_series_and_remembers_destination(tmp_path: Path, monkeypatch) -> None:
    incoming = tmp_path / "Incoming"
    destination = tmp_path / "Library" / "Batman"
    incoming.mkdir()
    destination.mkdir(parents=True)
    first = incoming / "Superman #001.cbz"
    second = incoming / "Batman Issue 002.cbz"
    _make_series_cbz(first, "Batman")
    _make_series_cbz(second, "Batman")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    _use_move_history(tmp_path, monkeypatch)

    preview = client.post("/api/comics/move-preview", json={
        "paths": ["Incoming/Superman #001.cbz"],
    })
    row = preview.json()["results"][0]
    assert row["series"] == "Batman"
    assert row["destination"] is None
    assert row["ok"] is False

    moved = client.post("/api/comics/move", json={
        "paths": ["Incoming/Superman #001.cbz"],
        "destinations": {"Incoming/Superman #001.cbz": "Library/Batman"},
    })
    assert moved.status_code == 200
    assert moved.json()["ok"] is True
    assert (destination / first.name).exists()
    assert not first.exists()

    next_preview = client.post("/api/comics/move-preview", json={
        "paths": ["Incoming/Batman Issue 002.cbz"],
    })
    next_row = next_preview.json()["results"][0]
    assert next_row["series"] == "Batman"
    assert next_row["remembered_destination"] == "Library/Batman"
    assert next_row["destination"] == "Library/Batman"
    assert next_row["new_path"] == "Library/Batman/Batman Issue 002.cbz"
    assert next_row["ok"] is True


def test_move_does_not_use_filename_derived_series_when_xml_series_is_missing(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Batman 001.cbz"
    _make_series_cbz(source, None)
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    _use_move_history(tmp_path, monkeypatch)

    response = client.post("/api/comics/move-preview", json={"paths": [source.name]})
    row = response.json()["results"][0]
    assert row["series"] is None
    assert row["destination"] is None
    assert row["ok"] is False
    assert "Choose a destination folder" in row["error"]


def test_move_rejects_existing_destination_without_overwriting(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Incoming.cbz"
    destination = tmp_path / "Destination"
    destination.mkdir()
    _make_series_cbz(source)
    (destination / source.name).write_bytes(b"keep existing")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    _use_move_history(tmp_path, monkeypatch)

    response = client.post("/api/comics/move-preview", json={
        "paths": [source.name],
        "destinations": {source.name: "Destination"},
    })
    assert response.status_code == 200
    assert response.json()["results"][0]["ok"] is False
    assert "already exists" in response.json()["results"][0]["error"]
    assert source.exists()
    assert (destination / source.name).read_bytes() == b"keep existing"


def test_move_rejects_traversal_and_symlink_destinations(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Incoming.cbz"
    outside = tmp_path.parent / (tmp_path.name + "-outside")
    outside.mkdir()
    _make_series_cbz(source)
    (tmp_path / "escape").symlink_to(outside, target_is_directory=True)
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    _use_move_history(tmp_path, monkeypatch)

    traversal = client.post("/api/comics/move-preview", json={
        "paths": [source.name], "destinations": {source.name: "../outside"},
    })
    assert traversal.json()["results"][0]["ok"] is False
    symlink = client.post("/api/comics/move-preview", json={
        "paths": [source.name], "destinations": {source.name: "escape"},
    })
    assert symlink.json()["results"][0]["ok"] is False
    assert source.exists()


def test_move_same_series_to_different_destinations_keeps_previous_history(tmp_path: Path, monkeypatch) -> None:
    from archive_manager.services.move_history import get_move_destination, record_move_destinations

    _use_move_history(tmp_path, monkeypatch)
    assert record_move_destinations([("Batman", "Previously Saved")]) == ["batman"]
    updated = record_move_destinations([("Batman", "Destination A"), (" batman ", "Destination B")])
    assert updated == []
    assert get_move_destination("BATMAN") == {
        "series_name": "Batman",
        "destination": "Previously Saved",
    }


def test_move_rolls_back_completed_files_if_a_later_rename_fails(tmp_path: Path, monkeypatch) -> None:
    first = tmp_path / "First.cbz"
    second = tmp_path / "Second.cbz"
    destination = tmp_path / "Destination"
    destination.mkdir()
    _make_series_cbz(first)
    _make_series_cbz(second)
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    _use_move_history(tmp_path, monkeypatch)
    original_link = files_api.os.link
    calls = 0

    def fail_second_move(source, target, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("simulated move failure")
        return original_link(source, target, **kwargs)

    monkeypatch.setattr(files_api.os, "link", fail_second_move)
    response = client.post("/api/comics/move", json={
        "paths": [first.name, second.name],
        "destinations": {first.name: "Destination", second.name: "Destination"},
    })
    assert response.status_code == 500
    assert first.exists()
    assert second.exists()
    assert not (destination / first.name).exists()
    assert not (destination / second.name).exists()


def test_move_does_not_overwrite_a_destination_created_after_preview(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Incoming.cbz"
    destination = tmp_path / "Destination"
    destination.mkdir()
    _make_series_cbz(source)
    target = destination / source.name
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    _use_move_history(tmp_path, monkeypatch)
    original_link = files_api.os.link
    created = False

    def create_destination_before_link(src, dst, **kwargs):
        nonlocal created
        if not created:
            target.write_bytes(b"created by another process")
            created = True
        return original_link(src, dst, **kwargs)

    monkeypatch.setattr(files_api.os, "link", create_destination_before_link)
    response = client.post("/api/comics/move", json={
        "paths": [source.name],
        "destinations": {source.name: "Destination"},
    })

    assert response.status_code == 409
    assert source.exists()
    assert target.read_bytes() == b"created by another process"


def test_move_series_normalization_preserves_words_and_punctuation() -> None:
    from archive_manager.services.move_history import normalize_move_series

    assert normalize_move_series("  Batman   ") == "batman"
    assert normalize_move_series("The Batman") != normalize_move_series("Batman")
    assert normalize_move_series("X-Men") != normalize_move_series("X Men")


def test_rename_example_uses_the_shared_backend_formatter() -> None:
    response = client.post("/api/comics/rename-example", json={
        "format": "{series} v{volume} #{issue} ({year})",
        "issue_padding": 3,
        "volume_padding": 2,
    })

    assert response.status_code == 200
    assert response.json() == {"example": "Batman v01 #012 (2024).cbz"}


def test_rename_example_applies_backend_filename_cleanup_and_padding() -> None:
    response = client.post("/api/comics/rename-example", json={
        "format": "  {series} / {title}... ",
        "issue_padding": 4,
        "volume_padding": 3,
    })

    assert response.status_code == 200
    assert response.json()["example"] == "Batman  The Dark Knight Returns.cbz"


def test_rename_example_rejects_unsupported_fields() -> None:
    response = client.post("/api/comics/rename-example", json={
        "format": "{series} {unknown}",
    })

    assert response.status_code == 400
    assert "supported filename fields" in response.json()["detail"]


def test_rename_example_and_archive_preview_share_the_same_filename_rules(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Batman.cbz"
    make_cbz(source)
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    example = client.post("/api/comics/rename-example", json={
        "format": "{series} v{volume} #{issue}",
        "issue_padding": 3,
        "volume_padding": 2,
    })
    preview = client.post("/api/comics/rename-preview", json={
        "paths": [source.name],
        "format": "{series} v{volume} #{issue}",
        "issue_padding": 3,
        "volume_padding": 2,
    })

    assert example.status_code == 200
    assert preview.status_code == 200
    assert example.json()["example"] == "Batman v01 #012.cbz"
    assert preview.json()["results"][0]["new_name"] == "Batman v01 #001.cbz"


def test_metadata_fields_endpoint_returns_shared_contract() -> None:
    response = client.get("/api/comics/metadata-fields")
    assert response.status_code == 200
    contract = response.json()
    assert contract["schema_version"] == "2.0"
    assert any(field["field"] == "community_rating" for field in contract["fields"])
    assert any(field["field"] == "black_and_white" for group in contract["groups"] if group["name"] == "Technical & Pages" for field in group["fields"])


def test_metadata_save_final_validation_failure_restores_original_and_cleans_staging(
    tmp_path: Path, monkeypatch,
) -> None:
    from archive_manager.services import metadata_save
    from archive_manager.services.cbz_writer import CBZWriteError

    source = tmp_path / "rollback-validation.cbz"
    make_cbz(source)
    original = source.read_bytes()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    original_validate = metadata_save.validate_cbz_integrity
    calls = 0

    def reject_final_path(path: Path, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise CBZWriteError("simulated final-path validation failure")
        return original_validate(path, **kwargs)

    monkeypatch.setattr(metadata_save, "validate_cbz_integrity", reject_final_path)

    response = client.post("/api/comics/save-metadata", json={
        "path": source.name,
        "updates": complete_metadata(series="Changed Series", issue_number="1", volume="1"),
    })

    assert response.status_code == 422
    assert "final-path validation failure" in response.json()["detail"]
    assert source.read_bytes() == original
    assert list(tmp_path.glob(".archive-manager-update-*.cbz")) == []
    assert list(tmp_path.glob(".archive-manager-rollback-*.cbz")) == []



def test_page_preview_endpoints_generate_uncached_bounded_images(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Batman.cbz"
    small = BytesIO()
    Image.new("RGB", (1200, 1800), "red").save(small, format="JPEG")
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", small.getvalue())
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    thumbnail = client.get("/api/comics/page-preview", params={"path": source.name, "page_index": 0})
    assert thumbnail.status_code == 200
    assert thumbnail.headers["content-type"] == "image/jpeg"
    assert thumbnail.headers["cache-control"] == "no-store"
    with Image.open(BytesIO(thumbnail.content)) as image:
        assert image.size == (147, 220)

    lightbox = client.get("/api/comics/page-lightbox", params={"path": source.name, "page_index": 0})
    assert lightbox.status_code == 200
    assert lightbox.headers["cache-control"] == "no-store"
    with Image.open(BytesIO(lightbox.content)) as image:
        assert image.size == (800, 1200)

    missing = client.get("/api/comics/page-preview", params={"path": source.name, "page_index": 1})
    assert missing.status_code == 422



def test_detect_double_pages_endpoint_returns_page_metadata(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "Batman.cbz"
    portrait = BytesIO()
    Image.new("RGB", (900, 1400), "red").save(portrait, format="JPEG")
    landscape = BytesIO()
    Image.new("RGB", (1800, 1200), "blue").save(landscape, format="JPEG")
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", portrait.getvalue())
        archive.writestr("002.jpg", landscape.getvalue())
        archive.writestr("003.jpg", b"not an image")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))

    response = client.post("/api/comics/detect-double-pages", json={"path": source.name})

    assert response.status_code == 200
    result = response.json()
    assert result["scanned_count"] == 2
    assert result["skipped_count"] == 1
    assert result["pages"] == [
        {
            "archive_index": 0,
            "image_size": len(portrait.getvalue()),
            "image_width": 900,
            "image_height": 1400,
            "double_page": False,
        },
        {
            "archive_index": 1,
            "image_size": len(landscape.getvalue()),
            "image_width": 1800,
            "image_height": 1200,
            "double_page": True,
        },
    ]


def test_legacy_metadata_preview_generates_page_list_after_metadata_replacement(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "legacy-pages.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("pages/001.jpg", b"page one")
        archive.writestr("pages/002.jpg", b"page two")
        archive.writestr("CoMet.xml", b"<comet><series>Batman</series><title>Legacy title</title></comet>")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    _use_test_settings(tmp_path, monkeypatch)

    response = client.post("/api/comics/inspect-mapped", json={"paths": [source.name]})

    assert response.status_code == 200
    inspection = response.json()["results"][0]["inspection"]
    assert inspection["repair_required"] is True
    assert inspection["metadata_source"] == "Legacy embedded metadata (not migrated)"
    assert inspection["metadata"]["series"] == "Batman"
    assert inspection["metadata"]["pages"] == [
        {
            "image": 0,
            "type": "FrontCover",
            "double_page": False,
            "image_size": 0,
            "image_width": -1,
            "image_height": -1,
        },
        {
            "image": 1,
            "type": "Story",
            "double_page": False,
            "image_size": 0,
            "image_width": -1,
            "image_height": -1,
        },
    ]


def test_legacy_metadata_preview_preserves_xml_pages_and_appends_missing_archive_pages(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "legacy-partial-pages.cbz"
    comicinfo = (
        b'<ComicInfo><Pages>'
        b'<Page Image="0" Type="FrontCover" Bookmark="Cover" />'
        b'<Page Image="1" Type="Story" />'
        b'</Pages></ComicInfo>'
    )
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("pages/001.jpg", b"page one")
        archive.writestr("pages/002.jpg", b"page two")
        archive.writestr("pages/003.jpg", b"page three")
        archive.writestr("ComicInfo.xml", comicinfo)
        archive.writestr("CoMet.xml", b"<comet><series>Batman</series></comet>")
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(tmp_path))
    _use_test_settings(tmp_path, monkeypatch)

    response = client.post("/api/comics/inspect-mapped", json={"paths": [source.name]})

    assert response.status_code == 200
    inspection = response.json()["results"][0]["inspection"]
    pages = inspection["metadata"]["pages"]
    assert len(pages) == 3
    assert pages[0]["type"] == "FrontCover"
    assert pages[0]["bookmark"] == "Cover"
    assert pages[1]["type"] == "Story"
    assert pages[2] == {
        "image": 2,
        "type": "Story",
        "double_page": False,
        "image_size": 0,
        "image_width": -1,
        "image_height": -1,
    }
