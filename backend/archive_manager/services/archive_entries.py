"""Shared rules for interpreting archive member names and comic entries.

These helpers operate on archive directory records only. They do not extract
members or perform filesystem writes.
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Iterable

IMAGE_EXTENSIONS = {
    ".avif", ".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp",
}


def archive_member_path(name: str) -> PurePosixPath:
    """Interpret ZIP/RAR member paths with either slash convention."""
    return PurePosixPath(str(name).replace("\\", "/"))


def is_archive_directory(entry: object) -> bool:
    """Support ZIP's is_dir and rarfile's is_dir/isdir entry protocols."""
    check = getattr(entry, "is_dir", None) or getattr(entry, "isdir", None)
    return bool(check()) if callable(check) else False


def is_archive_regular_file(entry: object) -> bool:
    """Use an entry's explicit file predicate when the archive library exposes one."""
    check = getattr(entry, "is_file", None)
    if callable(check):
        return bool(check())
    return not is_archive_directory(entry)


def is_macos_metadata_path(name: str) -> bool:
    """Identify root-level macOS __MACOSX metadata entries.

    Match the established case-sensitive root-folder rule. A nested folder
    named __MACOSX is not treated as the archive's macOS metadata directory.
    """
    return archive_member_path(name).as_posix().startswith("__MACOSX/")


def is_comicinfo_entry(entry: object) -> bool:
    """Return whether a non-directory archive entry is named ComicInfo.xml."""
    if not is_archive_regular_file(entry):
        return False
    name = getattr(entry, "filename", None)
    if name is None:
        name = getattr(entry, "name", None)
    if name is None:
        return False
    return archive_member_path(str(name)).name.casefold() == "comicinfo.xml"


def comicinfo_entries(entries: Iterable[object]) -> list[object]:
    """Return ComicInfo.xml entries in original archive order."""
    return [entry for entry in entries if is_comicinfo_entry(entry)]


def is_image_page_entry(entry: object) -> bool:
    """Return whether an entry is a supported comic page image."""
    if not is_archive_regular_file(entry):
        return False
    name = getattr(entry, "filename", None)
    if name is None:
        name = getattr(entry, "name", None)
    if name is None:
        return False
    path = archive_member_path(str(name))
    return path.suffix.casefold() in IMAGE_EXTENSIONS and not is_macos_metadata_path(str(name))


def image_page_entries(entries: Iterable[object]) -> list[object]:
    """Return supported image-page entries, preserving archive order."""
    return [entry for entry in entries if is_image_page_entry(entry)]


def natural_sort_key(value: str) -> list[tuple[int, object]]:
    """Return the established case-insensitive natural-sort key."""
    return [
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in re.split(r"(\d+)", value)
    ]


def natural_sorted(values: Iterable[str]) -> list[str]:
    """Sort archive member names using the shared natural-sort rule."""
    return sorted(values, key=natural_sort_key)
