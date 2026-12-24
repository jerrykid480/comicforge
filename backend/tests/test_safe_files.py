from pathlib import Path

import pytest

from archive_manager.services.safe_files import (
    SafeReplacementError,
    replace_file_atomically,
    sha256_file,
)


def test_replacement_replaces_destination_without_creating_backup(tmp_path: Path) -> None:
    original = tmp_path / "comic.cbz"
    staged = tmp_path / "comic-staged.cbz"
    original.write_bytes(b"old archive")
    staged.write_bytes(b"new archive")

    result = replace_file_atomically(staged, original)

    assert result == original
    assert original.read_bytes() == b"new archive"
    assert list(tmp_path.glob("*.bak")) == []
    assert sha256_file(original) == sha256_file(staged)


def test_validation_failure_preserves_original_without_backup(tmp_path: Path) -> None:
    original = tmp_path / "comic.cbz"
    staged = tmp_path / "comic-staged.cbz"
    original.write_bytes(b"old archive")
    staged.write_bytes(b"invalid archive")

    def reject(_path: Path) -> None:
        raise ValueError("archive validation failed")

    with pytest.raises(SafeReplacementError, match="validation failed"):
        replace_file_atomically(staged, original, validator=reject)

    assert original.read_bytes() == b"old archive"
    assert list(tmp_path.glob("*.bak")) == []


def test_rejects_same_staged_and_destination_path(tmp_path: Path) -> None:
    original = tmp_path / "comic.cbz"
    original.write_bytes(b"archive")
    with pytest.raises(SafeReplacementError, match="must differ"):
        replace_file_atomically(original, original)
