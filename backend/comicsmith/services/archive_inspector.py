"""Read-only inspection of CBZ and CBR comic archives.

CBZ is read with Python's ZIP support. CBR is parsed with rarfile, which uses
the 7-Zip RAR backend for compressed members.
No archive members are extracted to the application workspace or modified.
"""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import PurePosixPath
from typing import BinaryIO, Callable

import rarfile
from PIL import Image, ImageOps, UnidentifiedImageError

from comicsmith.services.archive_safety import UnsafeArchiveError, validate_archive_entries
from comicsmith.services.comicinfo_xml import read_comicinfo_xml, ComicInfoXmlError
from comicsmith.services.comicinfo_schema import SchemaValidationError, validate_comicinfo_xml
from comicsmith.services.filename_parser import parse_comic_filename

IMAGE_EXTENSIONS = {".avif", ".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
MAX_ARCHIVE_ENTRIES = 10_000
MAX_COMICINFO_BYTES = 2 * 1024 * 1024
MAX_COVER_SOURCE_BYTES = 32 * 1024 * 1024
MAX_COVER_PIXELS = 50_000_000
COVER_PREVIEW_SIZE = (512, 512)

class ArchiveInspectionError(ValueError):
    """Raised when an archive cannot be safely inspected."""


def _natural_key(value: str) -> list[tuple[int, object]]:
    return [
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in re.split(r"(\d+)", value)
    ]


def _local_name(tag: str) -> str:
    """Remove an optional XML namespace from an element name."""
    return tag.rsplit("}", 1)[-1]


def _parse_comicinfo(xml_bytes: bytes) -> dict[str, object]:
    try:
        return read_comicinfo_xml(xml_bytes)
    except ComicInfoXmlError as exc:
        raise ArchiveInspectionError(str(exc)) from exc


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
    metadata_schema_valid = None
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
        try:
            validate_comicinfo_xml(xml_bytes)
            metadata_schema_valid = True
        except SchemaValidationError:
            metadata_schema_valid = False
    else:
        # Filename-derived values are provisional editor defaults, not embedded XML.
        fallback_name = PurePosixPath(source_name).name.casefold()
        metadata = (
            parse_comic_filename(source_name) or None
            if fallback_name not in {"uploaded.cbz", "uploaded.cbr"}
            else None
        )

    metadata_source = "ComicInfo.xml" if comicinfo_entries else "Filename" if metadata else None

    return {
        "filename": PurePosixPath(source_name).name,
        "archive_type": archive_type,
        "valid": True,
        "entry_count": len(entries),
        "page_count": len(image_names),
        "cover_entry": _cover_member_name(image_names),
        "pages": image_names,
        "metadata": metadata if metadata else None,
        "metadata_source": metadata_source,
        "metadata_schema_valid": metadata_schema_valid,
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


def extract_cover_preview(file_obj: BinaryIO, source_name: str, page_index: int = 0) -> bytes:
    """Return a bounded JPEG preview for a selected archive page without extracting to disk.

    Page zero prefers a conventionally named cover. Later indexes inspect subsequent
    pages in natural filename order, allowing issue identification to recover when
    the first image is a back cover, splash page, or otherwise unhelpful.
    """
    if page_index < 0 or page_index > 2:
        raise ArchiveInspectionError("Only the first three archive pages can be previewed for identification")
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
                ordered_names = [chosen] + [name for name in sorted(names, key=_natural_key) if name != chosen]
                if page_index >= len(ordered_names):
                    raise ArchiveInspectionError("Archive does not contain that many image pages")
                chosen = ordered_names[page_index]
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
                ordered_names = [chosen] + [name for name in sorted(names, key=_natural_key) if name != chosen]
                if page_index >= len(ordered_names):
                    raise ArchiveInspectionError("Archive does not contain that many image pages")
                chosen = ordered_names[page_index]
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
