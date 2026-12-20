"""Read-only inspection of CBZ archives.

This is a deliberately narrow first implementation. It uses Python's ZIP support
for the initial CBZ baseline while the ComicTagger/comicapi package integration
is validated separately. It never extracts archive members or modifies the file.
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath
from typing import BinaryIO
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

IMAGE_EXTENSIONS = {".avif", ".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
MAX_ARCHIVE_ENTRIES = 10_000
MAX_COMICINFO_BYTES = 2 * 1024 * 1024

_METADATA_FIELDS = {
    "series": "Series",
    "issue_number": "Number",
    "title": "Title",
    "publisher": "Publisher",
    "year": "Year",
    "month": "Month",
    "day": "Day",
    "volume": "Volume",
    "count": "Count",
    "writer": "Writer",
    "penciller": "Penciller",
    "inker": "Inker",
    "colorist": "Colorist",
    "letterer": "Letterer",
    "cover_artist": "CoverArtist",
    "editor": "Editor",
    "summary": "Summary",
    "genre": "Genre",
    "format": "Format",
    "age_rating": "AgeRating",
    "language": "LanguageISO",
    "web": "Web",
    "characters": "Characters",
    "teams": "Teams",
    "locations": "Locations",
    "story_arc": "StoryArc",
    "series_group": "SeriesGroup",
}


class ArchiveInspectionError(ValueError):
    """Raised when an archive cannot be safely inspected."""


@dataclass(frozen=True)
class ComicMetadata:
    """Normalized subset of ComicInfo.xml fields, retaining source values."""

    series: str | None = None
    issue_number: str | None = None
    title: str | None = None
    publisher: str | None = None
    year: str | None = None
    month: str | None = None
    day: str | None = None
    volume: str | None = None
    count: str | None = None
    writer: str | None = None
    penciller: str | None = None
    inker: str | None = None
    colorist: str | None = None
    letterer: str | None = None
    cover_artist: str | None = None
    editor: str | None = None
    summary: str | None = None
    genre: str | None = None
    format: str | None = None
    age_rating: str | None = None
    language: str | None = None
    web: str | None = None
    characters: str | None = None
    teams: str | None = None
    locations: str | None = None
    story_arc: str | None = None
    series_group: str | None = None


def _natural_key(value: str) -> list[tuple[int, object]]:
    return [
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in re.split(r"(\d+)", value)
    ]


def _local_name(tag: str) -> str:
    """Remove an optional XML namespace from an element name."""
    return tag.rsplit("}", 1)[-1]


def _read_comicinfo(archive: zipfile.ZipFile, names: list[str]) -> ComicMetadata | None:
    matches = [
        name for name in names
        if PurePosixPath(name).name.casefold() == "comicinfo.xml"
    ]
    if not matches:
        return None
    if len(matches) > 1:
        raise ArchiveInspectionError("Archive contains multiple ComicInfo.xml files")

    info = archive.getinfo(matches[0])
    if info.file_size > MAX_COMICINFO_BYTES:
        raise ArchiveInspectionError("ComicInfo.xml exceeds the 2 MiB safety limit")

    xml_bytes = archive.read(info)
    upper_xml = xml_bytes.upper()
    if b"<!DOCTYPE" in upper_xml or b"<!ENTITY" in upper_xml:
        raise ArchiveInspectionError("ComicInfo.xml contains a prohibited DTD or entity declaration")

    try:
        root = ElementTree.fromstring(xml_bytes)
    except (ElementTree.ParseError, DefusedXmlException) as exc:
        raise ArchiveInspectionError(f"ComicInfo.xml is not valid XML: {exc}") from exc

    values: dict[str, str | None] = {}
    by_source_name = {source.casefold(): field for field, source in _METADATA_FIELDS.items()}
    for child in root:
        field = by_source_name.get(_local_name(child.tag).casefold())
        if field:
            value = "".join(child.itertext()).strip()
            values[field] = value or None
    return ComicMetadata(**values)


def inspect_cbz(file_obj: BinaryIO, source_name: str = "uploaded.cbz") -> dict[str, object]:
    """Inspect a seekable CBZ stream without extracting or modifying it."""
    try:
        file_obj.seek(0)
        with zipfile.ZipFile(file_obj, mode="r") as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ARCHIVE_ENTRIES:
                raise ArchiveInspectionError(
                    f"Archive contains too many entries (limit: {MAX_ARCHIVE_ENTRIES})"
                )

            names = [entry.filename for entry in entries if not entry.is_dir()]
            image_names = sorted(
                (
                    name for name in names
                    if PurePosixPath(name).suffix.casefold() in IMAGE_EXTENSIONS
                    and not name.startswith("__MACOSX/")
                ),
                key=_natural_key,
            )
            metadata = _read_comicinfo(archive, names)

            return {
                "filename": PurePosixPath(source_name).name,
                "archive_type": "cbz",
                "valid": True,
                "entry_count": len(entries),
                "page_count": len(image_names),
                "cover_entry": image_names[0] if image_names else None,
                "pages": image_names,
                "metadata": asdict(metadata) if metadata else None,
                "metadata_source": "ComicInfo.xml" if metadata else None,
            }
    except ArchiveInspectionError:
        raise
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError) as exc:
        raise ArchiveInspectionError(f"Unable to read CBZ archive: {exc}") from exc
