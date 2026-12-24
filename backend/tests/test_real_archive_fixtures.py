"""Integration tests using the repository's original CBZ fixture.

The fixture is synthetic and contains no copyrighted comic pages. The RAR5
integration test remains opt-in because no redistributable RAR5 fixture is
currently checked in.
"""

import os
from pathlib import Path

import pytest

from archive_manager.services.archive_inspector import inspect_cbr, inspect_cbz


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "archives"
CBZ_FIXTURE = FIXTURE_DIR / "comicforge-test.cbz"
NO_PAGES_FIXTURE = FIXTURE_DIR / "malformed-test.cbz"
RAR5_FIXTURE = os.getenv("ARCHIVE_MANAGER_RAR5_FIXTURE")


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


def test_real_tmnt_rar5_cbr_fixture() -> None:
    if not RAR5_FIXTURE:
        pytest.skip("set ARCHIVE_MANAGER_RAR5_FIXTURE to run the real RAR5 test")
    path = Path(RAR5_FIXTURE)
    assert path.is_file(), f"RAR5 fixture does not exist: {path}"
    with path.open("rb") as archive:
        result = inspect_cbr(archive, path.name)

    assert result["archive_type"] == "cbr"
    assert result["page_count"] == 31
    assert result["metadata"] is not None
    assert result["metadata"]["series"]
    assert result["metadata"]["issue_number"]
