"""Read-only inspection of CBZ and CBR comic archives.

CBZ is read with Python's ZIP support. CBR is parsed with rarfile, which uses
an external RAR backend (unar in the project container) for compressed members.
No archive members are extracted to the application workspace or modified.
"""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath
from typing import BinaryIO, Callable

import rarfile
from PIL import Image, ImageOps, UnidentifiedImageError
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from comicsmith.services.archive_safety import UnsafeArchiveError, validate_archive_entries

IMAGE_EXTENSIONS = {".avif", ".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
MAX_ARCHIVE_ENTRIES = 10_000
MAX_COMICINFO_BYTES = 2 * 1024 * 1024
MAX_COVER_SOURCE_BYTES = 32 * 1024 * 1024
MAX_COVER_PIXELS = 50_000_000
COVER_PREVIEW_SIZE = (512, 512)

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
    "notes": "Notes",
    "isbn": "ISBN",
    "gtin": "GTIN",
    "imprint": "Imprint",
    "scan_information": "ScanInformation",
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
    notes: str | None = None
    isbn: str | None = None
    gtin: str | None = None
    imprint: str | None = None
    scan_information: str | None = None


def _natural_key(value: str) -> list[tuple[int, object]]:
    return [
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in re.split(r"(\d+)", value)
    ]


def _local_name(tag: str) -> str:
    """Remove an optional XML namespace from an element name."""
    return tag.rsplit("}", 1)[-1]


def _parse_comicinfo(xml_bytes: bytes) -> ComicMetadata:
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


def _is_directory(entry: object) -> bool:
    check = getattr(entry, "is_dir", None) or getattr(entry, "isdir", None)
    return bool(check()) if callable(check) else False


def _is_password_protected(entry: object) -> bool:
    check = getattr(entry, "needs_password", None)
    return bool(check()) if callable(check) else False


def _is_regular_file(entry: object) -> bool:
    check = getattr(entry, "is_file", None)
    if callable(check):
        return bool(check())
    return not _is_directory(entry)


def _inspection_result(
    source_name: str,
    archive_type: str,
    entries: list[object],
    read_member: Callable[[object], bytes],
) -> dict[str, object]:
    try:
        validate_archive_entries(entries)
    except UnsafeArchiveError as exc:
        raise ArchiveInspectionError(str(exc)) from exc

    files = [entry for entry in entries if _is_regular_file(entry)]
    names = [str(getattr(entry, "filename")) for entry in files]
    image_names = sorted(
        (
            name for name in names
            if PurePosixPath(name).suffix.casefold() in IMAGE_EXTENSIONS
            and not name.startswith("__MACOSX/")
        ),
        key=_natural_key,
    )

    comicinfo_entries = [
        entry for entry in files
        if PurePosixPath(str(getattr(entry, "filename"))).name.casefold() == "comicinfo.xml"
    ]
    if len(comicinfo_entries) > 1:
        raise ArchiveInspectionError("Archive contains multiple ComicInfo.xml files")

    metadata = None
    if comicinfo_entries:
        info = comicinfo_entries[0]
        if int(getattr(info, "file_size", 0)) > MAX_COMICINFO_BYTES:
            raise ArchiveInspectionError("ComicInfo.xml exceeds the 2 MiB safety limit")
        if _is_password_protected(info):
            raise ArchiveInspectionError("ComicInfo.xml is password-protected")
        xml_bytes = read_member(info)
        if len(xml_bytes) > MAX_COMICINFO_BYTES:
            raise ArchiveInspectionError("ComicInfo.xml exceeds the 2 MiB safety limit")
        metadata = _parse_comicinfo(xml_bytes)

    return {
        "filename": PurePosixPath(source_name).name,
        "archive_type": archive_type,
        "valid": True,
        "entry_count": len(entries),
        "page_count": len(image_names),
        "cover_entry": _cover_member_name(image_names),
        "pages": image_names,
        "metadata": asdict(metadata) if metadata else None,
        "metadata_source": "ComicInfo.xml" if metadata else None,
    }


def _read_zip_member(archive: zipfile.ZipFile, info: zipfile.ZipInfo) -> bytes:
    with archive.open(info, mode="r") as member:
        return member.read(MAX_COMICINFO_BYTES + 1)


def inspect_cbz(file_obj: BinaryIO, source_name: str = "uploaded.cbz") -> dict[str, object]:
    """Inspect a seekable CBZ stream without extracting or modifying it."""
    try:
        file_obj.seek(0)
        with zipfile.ZipFile(file_obj, mode="r") as archive:
            return _inspection_result(
                source_name,
                "cbz",
                archive.infolist(),
                lambda info: _read_zip_member(archive, info),
            )
    except ArchiveInspectionError:
        raise
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError) as exc:
        raise ArchiveInspectionError(f"Unable to read CBZ archive: {exc}") from exc


def _read_rar_member(archive: rarfile.RarFile, info: rarfile.RarInfo) -> bytes:
    with archive.open(info, mode="r") as member:
        return member.read(MAX_COMICINFO_BYTES + 1)


def inspect_cbr(file_obj: BinaryIO, source_name: str = "uploaded.cbr") -> dict[str, object]:
    """Inspect a seekable CBR stream using rarfile, without extracting files to disk."""
    try:
        file_obj.seek(0)
        with rarfile.RarFile(file_obj, mode="r", errors="strict") as archive:
            return _inspection_result(
                source_name,
                "cbr",
                archive.infolist(),
                lambda info: _read_rar_member(archive, info),
            )
    except ArchiveInspectionError:
        raise
    except (rarfile.Error, OSError, RuntimeError, NotImplementedError) as exc:
        raise ArchiveInspectionError(
            f"Unable to read CBR archive. Check that it is a valid, unencrypted RAR archive "
            f"and that the RAR extraction utility is installed: {exc}"
        ) from exc


def _cover_member_name(names: list[str]) -> str | None:
    """Prefer conventional cover filenames, otherwise use the first natural page."""
    if not names:
        return None
    for name in names:
        stem = PurePosixPath(name).stem.casefold().replace(" ", "").replace("-", "").replace("_", "")
        if stem in {"cover", "frontcover"}:
            return name
    return sorted(names, key=_natural_key)[0]


def _make_cover_preview(raw: bytes) -> bytes:
    """Decode an untrusted archive image and return a bounded JPEG thumbnail."""
    if not raw or len(raw) > MAX_COVER_SOURCE_BYTES:
        raise ArchiveInspectionError("Cover image is empty or exceeds the 32 MiB preview limit")
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.width <= 0 or source.height <= 0 or source.width * source.height > MAX_COVER_PIXELS:
                raise ArchiveInspectionError("Cover image dimensions exceed the preview safety limit")
            source.load()
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail(COVER_PREVIEW_SIZE, Image.Resampling.LANCZOS)
            output = io.BytesIO()
            image.save(output, format="JPEG", quality=82, optimize=True)
            return output.getvalue()
    except ArchiveInspectionError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ArchiveInspectionError(f"Unable to decode cover image: {exc}") from exc


def extract_cover_preview(file_obj: BinaryIO, source_name: str) -> bytes:
    """Return a small JPEG preview from a CBZ/CBR without extracting to disk."""
    suffix = PurePosixPath(source_name).suffix.casefold()
    try:
        file_obj.seek(0)
        if suffix == ".cbz":
            with zipfile.ZipFile(file_obj, mode="r") as archive:
                entries = archive.infolist()
                try:
                    validate_archive_entries(entries)
                except UnsafeArchiveError as exc:
                    raise ArchiveInspectionError(str(exc)) from exc
                names = [str(info.filename) for info in entries if not info.is_dir()
                    and PurePosixPath(info.filename).suffix.casefold() in IMAGE_EXTENSIONS
                    and not info.filename.startswith("__MACOSX/")]
                chosen = _cover_member_name(names)
                if chosen is None:
                    raise ArchiveInspectionError("Archive does not contain a cover image")
                info = archive.getinfo(chosen)
                if info.file_size > MAX_COVER_SOURCE_BYTES:
                    raise ArchiveInspectionError("Cover image exceeds the 32 MiB preview limit")
                with archive.open(info, "r") as member:
                    raw = member.read(MAX_COVER_SOURCE_BYTES + 1)
                return _make_cover_preview(raw)
        if suffix == ".cbr":
            with rarfile.RarFile(file_obj, mode="r", errors="strict") as archive:
                entries = archive.infolist()
                try:
                    validate_archive_entries(entries)
                except UnsafeArchiveError as exc:
                    raise ArchiveInspectionError(str(exc)) from exc
                names = [str(info.filename) for info in entries if _is_regular_file(info)
                    and PurePosixPath(str(info.filename)).suffix.casefold() in IMAGE_EXTENSIONS
                    and not str(info.filename).startswith("__MACOSX/")]
                chosen = _cover_member_name(names)
                if chosen is None:
                    raise ArchiveInspectionError("Archive does not contain a cover image")
                info = next(item for item in entries if str(item.filename) == chosen)
                if int(getattr(info, "file_size", 0)) > MAX_COVER_SOURCE_BYTES:
                    raise ArchiveInspectionError("Cover image exceeds the 32 MiB preview limit")
                with archive.open(info, mode="r") as member:
                    raw = member.read(MAX_COVER_SOURCE_BYTES + 1)
                return _make_cover_preview(raw)
        raise ArchiveInspectionError("Only CBZ and CBR archives are supported")
    except ArchiveInspectionError:
        raise
    except (zipfile.BadZipFile, rarfile.Error, OSError, RuntimeError, NotImplementedError) as exc:
        raise ArchiveInspectionError(f"Unable to extract cover preview: {exc}") from exc
