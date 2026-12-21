from pathlib import Path

import pytest

from comicsmith.services.safe_files import (
    SafeReplacementError,
    replace_file_atomically,
    sha256_file,
)


def test_replacement_creates_backup_and_replaces_destination(tmp_path: Path) -> None:
    original = tmp_path / "comic.cbz"
    staged = tmp_path / "comic-staged.cbz"
    backups = tmp_path / "backups"
    original.write_bytes(b"old archive")
    staged.write_bytes(b"new archive")

    backup = replace_file_atomically(staged, original, backups)

    assert original.read_bytes() == b"new archive"
    assert backup.read_bytes() == b"old archive"
    assert backup.parent == backups
    assert sha256_file(original) != sha256_file(backup)


def test_validation_failure_preserves_original_and_backup(tmp_path: Path) -> None:
    original = tmp_path / "comic.cbz"
    staged = tmp_path / "comic-staged.cbz"
    backups = tmp_path / "backups"
    original.write_bytes(b"old archive")
    staged.write_bytes(b"invalid archive")

    def reject(_path: Path) -> None:
        raise ValueError("archive validation failed")

    with pytest.raises(SafeReplacementError, match="validation failed"):
        replace_file_atomically(staged, original, backups, validator=reject)

    assert original.read_bytes() == b"old archive"
    assert len(list(backups.glob("*.bak"))) == 1


def test_rejects_same_staged_and_destination_path(tmp_path: Path) -> None:
    original = tmp_path / "comic.cbz"
    original.write_bytes(b"archive")
    with pytest.raises(SafeReplacementError, match="must differ"):
        replace_file_atomically(original, original, tmp_path / "backups")
