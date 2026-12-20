"""Defensive archive-member validation shared by CBZ and CBR readers.

This module deliberately validates names and declared resource costs without
extracting archive members. Extraction code must still write through a
separate, root-confined helper.
"""
from __future__ import annotations

import re
import stat
from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath
from typing import Iterable


@dataclass(frozen=True)
class ArchiveLimits:
    max_entries: int = 10_000
    max_member_bytes: int = 2 * 1024 * 1024 * 1024
    max_total_uncompressed_bytes: int = 20 * 1024 * 1024 * 1024
    max_compression_ratio: float = 1_000.0


DEFAULT_LIMITS = ArchiveLimits()


class UnsafeArchiveError(ValueError):
    """Raised when archive structure or declared resource use is unsafe."""


def validate_member_name(name: str) -> None:
    """Reject absolute, traversal, drive-qualified, and NUL-containing names."""
    if not name or "\x00" in name:
        raise UnsafeArchiveError("Archive contains an empty or invalid member name")

    normalized = name.replace("\\", "/")
    posix = PurePosixPath(normalized)
    windows = PureWindowsPath(name)
    if posix.is_absolute() or windows.is_absolute() or windows.drive:
        raise UnsafeArchiveError(f"Archive contains an absolute member path: {name!r}")
    if any(part == ".." for part in normalized.split("/")):
        raise UnsafeArchiveError(f"Archive contains a path traversal member: {name!r}")


def _is_symlink(info: object) -> bool:
    mode = getattr(info, "external_attr", 0) >> 16
    if mode and stat.S_ISLNK(mode):
        return True
    check = getattr(info, "is_symlink", None)
    return bool(check()) if callable(check) else False


def validate_archive_entries(
    entries: Iterable[object],
    *,
    limits: ArchiveLimits = DEFAULT_LIMITS,
) -> None:
    """Validate archive entry paths and declared expansion costs."""
    total_size = 0
    count = 0

    for entry in entries:
        count += 1
        if count > limits.max_entries:
            raise UnsafeArchiveError(
                f"Archive contains too many entries (limit: {limits.max_entries})"
            )

        name = getattr(entry, "filename", None)
        if name is None:
            name = getattr(entry, "name", None)
        if name is None:
            name = getattr(entry, "key", None)
        if name is None:
            raise UnsafeArchiveError("Archive contains an entry without a name")
        validate_member_name(str(name))

        if _is_symlink(entry):
            raise UnsafeArchiveError(f"Archive contains a symbolic link: {name!r}")

        size = int(
            getattr(entry, "file_size", getattr(entry, "uncompressed_size", 0)) or 0
        )
        compressed = int(
            getattr(entry, "compress_size", getattr(entry, "compressed_size", 0)) or 0
        )
        if size < 0 or compressed < 0:
            raise UnsafeArchiveError(f"Archive contains invalid size metadata: {name!r}")
        if size > limits.max_member_bytes:
            raise UnsafeArchiveError(f"Archive member is too large: {name!r}")

        total_size += size
        if total_size > limits.max_total_uncompressed_bytes:
            raise UnsafeArchiveError("Archive exceeds the total uncompressed size limit")

        if size > 0 and compressed == 0:
            raise UnsafeArchiveError(f"Archive member has an invalid compression size: {name!r}")
        if compressed > 0 and size / compressed > limits.max_compression_ratio:
            raise UnsafeArchiveError(f"Archive member has a suspicious compression ratio: {name!r}")
