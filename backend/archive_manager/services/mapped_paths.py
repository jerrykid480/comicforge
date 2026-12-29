"""Safe resolution of paths inside the configured comics mount."""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath

from archive_manager.services.application_errors import ApplicationError

def configured_root() -> Path:
    raw_root = os.environ.get("ARCHIVE_MANAGER_COMICS_DIR", "/comics")
    root = Path(raw_root)
    try:
        if root.is_symlink() or not root.exists() or not root.is_dir():
            raise ApplicationError(status_code=503, detail="The mapped comics directory is unavailable")
        return root.resolve(strict=True)
    except OSError as exc:
        raise ApplicationError(status_code=503, detail="The mapped comics directory is unavailable") from exc


def safe_mapped_path(relative_path: str, *, must_exist: bool = True) -> Path:
    root = configured_root()
    candidate = PurePosixPath(relative_path or ".")
    if candidate.is_absolute() or any(part in {"..", ""} for part in candidate.parts):
        raise ApplicationError(status_code=400, detail="Invalid mapped-directory path")

    current = root
    try:
        for part in candidate.parts:
            if part == ".":
                continue
            current = current / part
            if current.is_symlink():
                raise ApplicationError(status_code=403, detail="Symbolic links are not browsable")
        resolved = current.resolve(strict=must_exist)
        resolved.relative_to(root)
    except ApplicationError:
        raise
    except (OSError, ValueError) as exc:
        raise ApplicationError(status_code=404, detail="Mapped path was not found") from exc
    return resolved


