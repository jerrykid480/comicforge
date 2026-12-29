from pathlib import Path

import pytest

from archive_manager.services import archive_transaction
from archive_manager.services.archive_transaction import ArchiveInstallError, install_staged_archive


def _archive_pair(tmp_path: Path) -> tuple[Path, Path]:
    destination = tmp_path / "comic.cbz"
    staged = tmp_path / ".archive-manager-update-test.cbz"
    destination.write_bytes(b"original archive bytes")
    staged.write_bytes(b"staged archive bytes")
    return staged, destination


def test_install_removes_staged_and_rollback_artifacts(tmp_path: Path) -> None:
    staged, destination = _archive_pair(tmp_path)
    validated: list[Path] = []

    result = install_staged_archive(
        staged, destination,
        validator=lambda path: validated.append(path) or path.read_bytes(),
    )

    assert result == b"staged archive bytes"
    assert validated == [destination]
    assert destination.read_bytes() == b"staged archive bytes"
    assert not staged.exists()
    assert list(tmp_path.glob(".archive-manager-rollback-*")) == []


def test_validation_failure_restores_original_and_cleans_artifacts(tmp_path: Path) -> None:
    staged, destination = _archive_pair(tmp_path)
    original = destination.read_bytes()

    def reject(_path: Path) -> None:
        raise ValueError("simulated final validation failure")

    with pytest.raises(ValueError, match="simulated final validation failure"):
        install_staged_archive(staged, destination, validator=reject)

    assert destination.read_bytes() == original
    assert not staged.exists()
    assert list(tmp_path.glob(".archive-manager-rollback-*")) == []


def test_unsupported_hard_links_fall_back_to_rename_and_restore(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    staged, destination = _archive_pair(tmp_path)
    original = destination.read_bytes()

    def reject_link(*_args: object, **_kwargs: object) -> None:
        raise OSError("hard links are unavailable")

    monkeypatch.setattr(archive_transaction.os, "link", reject_link)

    with pytest.raises(ValueError, match="validation rejected"):
        install_staged_archive(
            staged, destination,
            validator=lambda _path: (_ for _ in ()).throw(ValueError("validation rejected")),
        )

    assert destination.read_bytes() == original
    assert not staged.exists()
    assert list(tmp_path.glob(".archive-manager-rollback-*")) == []


def test_restore_failure_retains_and_reports_recovery_archive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    staged, destination = _archive_pair(tmp_path)
    original = destination.read_bytes()
    original_replace = archive_transaction.os.replace
    calls = 0

    def fail_restore(source: str | Path, target: str | Path) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("simulated restore failure")
        original_replace(source, target)

    monkeypatch.setattr(archive_transaction.os, "replace", fail_restore)

    with pytest.raises(ArchiveInstallError, match="simulated restore failure") as error:
        install_staged_archive(
            staged, destination,
            validator=lambda _path: (_ for _ in ()).throw(ValueError("invalid staged archive")),
        )

    recovery = error.value.recovery_path
    assert recovery.exists()
    assert recovery.read_bytes() == original
    assert str(recovery) in str(error.value)
    assert destination.read_bytes() == b"staged archive bytes"
    assert not staged.exists()


def test_failed_install_keeps_original_and_cleans_hard_link(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    staged, destination = _archive_pair(tmp_path)
    original = destination.read_bytes()

    def fail_install(_source: str | Path, _target: str | Path) -> None:
        raise OSError("simulated install failure")

    monkeypatch.setattr(archive_transaction.os, "replace", fail_install)

    with pytest.raises(OSError, match="simulated install failure"):
        install_staged_archive(staged, destination)

    assert destination.read_bytes() == original
    assert not staged.exists()
    assert list(tmp_path.glob(".archive-manager-rollback-*")) == []
