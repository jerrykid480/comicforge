"""Rollback-safe installation of an already staged single archive."""

from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path
from typing import Callable, TypeVar

_LOGGER = logging.getLogger(__name__)
_Result = TypeVar("_Result")


class ArchiveInstallError(OSError):
    """An archive install failed and the original remains at recovery_path."""

    def __init__(self, message: str, recovery_path: Path) -> None:
        super().__init__(f"{message} Original archive recovery copy: {recovery_path}")
        self.recovery_path = recovery_path


def _remove_artifact(path: Path, *, purpose: str) -> bool:
    try:
        path.unlink(missing_ok=True)
        return True
    except OSError:
        _LOGGER.warning("Unable to remove %s artifact at %s", purpose, path, exc_info=True)
        return False


def install_staged_archive(
    staged_path: str | Path,
    destination_path: str | Path,
    *,
    validator: Callable[[Path], _Result] | None = None,
) -> _Result | None:
    """Install a staged archive, validating it before discarding the original.

    The rollback link is created beside the destination, so it is on the same
    filesystem. Hard links preserve the original inode without copying archive
    bytes. Filesystems that do not support hard links fall back to a same-directory
    rename. If validation fails, the original is restored. If restoration fails,
    the recovery artifact is deliberately retained and its exact path is raised.
    The staged file is owned by this function and is cleaned on every exit.
    """
    staged = Path(staged_path)
    destination = Path(destination_path)
    if staged.parent != destination.parent:
        raise ValueError("Staged and destination archives must share a directory")
    if staged == destination:
        raise ValueError("Staged and destination archive paths must differ")
    if not staged.is_file() or not destination.is_file():
        raise FileNotFoundError("Staged and destination archives must both exist")

    descriptor, rollback_name = tempfile.mkstemp(
        prefix=".archive-manager-rollback-",
        suffix=destination.suffix,
        dir=destination.parent,
    )
    os.close(descriptor)
    rollback = Path(rollback_name)
    rollback_owned = False
    original_moved = False

    try:
        try:
            rollback.unlink()
        except OSError:
            _remove_artifact(rollback, purpose="empty rollback placeholder")
            raise

        try:
            os.link(destination, rollback)
            rollback_owned = True
        except OSError as link_error:
            # Same-directory rename is the no-copy fallback on filesystems that
            # do not permit hard links. The original remains recoverable by name.
            try:
                os.replace(destination, rollback)
                rollback_owned = True
                original_moved = True
            except OSError as preserve_error:
                _remove_artifact(rollback, purpose="empty rollback placeholder")
                raise OSError(
                    f"Unable to preserve the original archive using a hard link or rename: {preserve_error}"
                ) from link_error

        try:
            os.replace(staged, destination)
        except BaseException as install_error:
            if original_moved:
                try:
                    os.replace(rollback, destination)
                    rollback_owned = False
                except OSError as restore_error:
                    raise ArchiveInstallError(
                        f"Archive installation failed and restoring the original also failed: {restore_error}",
                        rollback,
                    ) from install_error
            else:
                rollback_owned = not _remove_artifact(rollback, purpose="rollback")
            raise

        try:
            result = validator(destination) if validator is not None else None
        except BaseException as validation_error:
            try:
                os.replace(rollback, destination)
                rollback_owned = False
            except OSError as restore_error:
                raise ArchiveInstallError(
                    f"Installed archive validation failed and restoring the original also failed: {restore_error}",
                    rollback,
                ) from validation_error
            raise

        rollback_owned = not _remove_artifact(rollback, purpose="rollback")
        return result
    finally:
        _remove_artifact(staged, purpose="staged archive")
        # Keep rollback_owned artifacts only when restoration failed or cleanup
        # itself failed. The warning above includes the exact remaining path.
