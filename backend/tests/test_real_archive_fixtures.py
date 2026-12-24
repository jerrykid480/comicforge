"""Integration tests for original CBZ and RAR5 archive fixtures."""

from pathlib import Path

from archive_manager.services.archive_inspector import inspect_cbr, inspect_cbz


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "archives"
CBZ_FIXTURE = FIXTURE_DIR / "comicforge-test.cbz"
NO_PAGES_FIXTURE = FIXTURE_DIR / "malformed-test.cbz"
RAR5_FIXTURE = FIXTURE_DIR / "rar5-multiple-files.cbr"


def test_real_comicforge_cbz_fixture() -> None:
    assert CBZ_FIXTURE.is_file(), f"CBZ fixture does not exist: {CBZ_FIXTURE}"
    with CBZ_FIXTURE.open("rb") as archive:
        result = inspect_cbz(archive, CBZ_FIXTURE.name)

    assert result["archive_type"] == "cbz"
    assert result["valid"] is True
    assert result["page_count"] == 3
    assert result["metadata"] is not None
    assert result["metadata"]["series"] == "ComicForge Test Series"
    assert result["metadata"]["issue_number"] == "1"
    assert result["metadata"]["title"] == "Fixture Issue 001"
    assert result["cover_entry"] == "pages/001.png"


def test_cbz_without_pages_reports_zero_pages() -> None:
    assert NO_PAGES_FIXTURE.is_file(), f"CBZ fixture does not exist: {NO_PAGES_FIXTURE}"
    with NO_PAGES_FIXTURE.open("rb") as archive:
        result = inspect_cbz(archive, NO_PAGES_FIXTURE.name)

    assert result["archive_type"] == "cbz"
    assert result["valid"] is True
    assert result["page_count"] == 0
    assert result["cover_entry"] is None
    assert result["metadata_source"] != "ComicInfo.xml"


def test_rar5_archive_fixture_is_recognized() -> None:
    assert RAR5_FIXTURE.is_file(), f"RAR5 fixture does not exist: {RAR5_FIXTURE}"
    with RAR5_FIXTURE.open("rb") as archive:
        assert archive.read(8) == b"Rar!\\x1a\\x07\\x01\\x00"
        archive.seek(0)
        result = inspect_cbr(archive, "fixture.cbr")

    assert result["archive_type"] == "cbr"
    assert result["valid"] is True
    assert result["entry_count"] == 4
    assert result["page_count"] == 0
    assert result["pages"] == []
    # The inspector falls back to the supplied filename when ComicInfo is absent.
    assert result["metadata"] == {"series": "fixture"}
