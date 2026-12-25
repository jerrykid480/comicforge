"""Lightweight filesystem fingerprinting for Auto Run archive safety checks."""
from __future__ import annotations

from pathlib import Path


def file_fingerprint(path: Path | str) -> str:
    """Return a versioned identity/change fingerprint without reading file data.

    Device and inode identify the filesystem object at a path. Size, mtime, and
    ctime detect ordinary content changes, including writes that restore mtime.
    This is intentionally not a cryptographic content hash.
    """
    stat = Path(path).stat()
    return (
        f"v2:{stat.st_dev}:{stat.st_ino}:{stat.st_size}:"
        f"{stat.st_mtime_ns}:{stat.st_ctime_ns}"
    )
