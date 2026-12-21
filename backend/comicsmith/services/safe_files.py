"""Backup-first atomic replacement helpers for metadata archive updates.

Callers must build and validate a complete staged archive before invoking
replace_file_atomically. The staged file is copied to a temporary sibling so
the final os.replace occurs on the destination filesystem.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import stat
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable


class SafeReplacementError(RuntimeError):
    """Raised when a staged replacement cannot be committed safely."""


def sha256_file(path: Path, *, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def _fsync_directory(path: Path) -> None:
    """Best-effort directory fsync on platforms that support opening directories."""
    flags = getattr(os, "O_DIRECTORY", 0) | os.O_RDONLY
    try:
        descriptor = os.open(path, flags)
    except OSError:
        return
    try:
        try:
            os.fsync(descriptor)
        except OSError:
            # Some network and userspace filesystems do not support directory fsync.
            pass
    finally:
        os.close(descriptor)


def _copy_to_temp(source: Path, destination_dir: Path, prefix: str) -> Path:
    descriptor, temporary_name = tempfile.mkstemp(prefix=prefix, dir=destination_dir)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as output, source.open("rb") as input_stream:
            shutil.copyfileobj(input_stream, output, length=1024 * 1024)
            output.flush()
            os.fsync(output.fileno())
        shutil.copystat(source, temporary, follow_symlinks=True)
        return temporary
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def replace_file_atomically(
    staged_path: str | Path,
    destination_path: str | Path,
    backup_dir: str | Path,
    *,
    validator: Callable[[Path], None] | None = None,
) -> Path:
    """Back up destination, validate staged bytes, then atomically replace it.

    Returns the durable backup path. The destination is not changed if staging,
    backup creation, or validation fails.
    """
    staged = Path(staged_path).resolve(strict=True)
    destination = Path(destination_path).resolve(strict=True)
    backup_root = Path(backup_dir).resolve()
    if not staged.is_file() or not destination.is_file():
        raise SafeReplacementError("Staged and destination paths must be existing files")
    if staged == destination:
        raise SafeReplacementError("Staged file must differ from destination")

    backup_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    backup = backup_root / f"{destination.name}.{stamp}.{uuid.uuid4().hex[:8]}.bak"
    backup_temp = _copy_to_temp(destination, backup_root, ".backup-")
    replacement_temp: Path | None = None

    try:
        os.replace(backup_temp, backup)
        _fsync_directory(backup_root)

        replacement_temp = _copy_to_temp(staged, destination.parent, ".comicsmith-")
        if validator is not None:
            validator(replacement_temp)

        # Keep the existing destination's mode when replacing it.
        current_mode = stat.S_IMODE(destination.stat().st_mode)
        os.chmod(replacement_temp, current_mode)
        os.replace(replacement_temp, destination)
        replacement_temp = None
        _fsync_directory(destination.parent)
        return backup
    except Exception as exc:
        if replacement_temp is not None:
            replacement_temp.unlink(missing_ok=True)
        backup_temp.unlink(missing_ok=True)
        raise SafeReplacementError(f"Safe replacement failed: {exc}") from exc
