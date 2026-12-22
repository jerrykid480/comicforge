"""Optional integration tests using user-supplied real comic archives.

Set ARCHIVE_MANAGER_CBZ_FIXTURE and/or ARCHIVE_MANAGER_RAR5_FIXTURE to local paths.
The copyrighted sample archives are deliberately not stored in this repository.
"""

import os
from pathlib import Path

import pytest

from archive_manager.services.archive_inspector import inspect_cbr, inspect_cbz


CBZ_FIXTURE = os.getenv("ARCHIVE_MANAGER_CBZ_FIXTURE")
RAR5_FIXTURE = os.getenv("ARCHIVE_MANAGER_RAR5_FIXTURE")


@pytest.mark.skipif(not CBZ_FIXTURE, reason="set ARCHIVE_MANAGER_CBZ_FIXTURE to run the real CBZ test")
def test_real_tmnt_cbz_fixture() -> None:
    path = Path(CBZ_FIXTURE)
    assert path.is_file(), f"CBZ fixture does not exist: {path}"
    with path.open("rb") as archive:
        result = inspect_cbz(archive, path.name)

    assert result["archive_type"] == "cbz"
    assert result["page_count"] == 29
    assert result["metadata"] is not None
    assert result["metadata"]["series"]
    assert result["metadata"]["issue_number"]


@pytest.mark.skipif(not RAR5_FIXTURE, reason="set ARCHIVE_MANAGER_RAR5_FIXTURE to run the real RAR5 test")
def test_real_tmnt_rar5_cbr_fixture() -> None:
    path = Path(RAR5_FIXTURE)
    assert path.is_file(), f"RAR5 fixture does not exist: {path}"
    with path.open("rb") as archive:
        result = inspect_cbr(archive, path.name)

    assert result["archive_type"] == "cbr"
    assert result["page_count"] == 31
    assert result["metadata"] is not None
    assert result["metadata"]["series"]
    assert result["metadata"]["issue_number"]
