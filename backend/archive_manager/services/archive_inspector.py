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

from archive_manager.services.archive_safety import UnsafeArchiveError, validate_archive_entries
from archive_manager.services.comicinfo_xml import read_comicinfo_xml, ComicInfoXmlError
from archive_manager.services.comicinfo_schema import SchemaValidationError, validate_comicinfo_xml
from archive_manager.services.filename_parser import parse_comic_filename

IMAGE_EXTENSIONS = {".avif", ".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
MAX_ARCHIVE_ENTRIES = 10_000
MAX_COMICINFO_BYTES = 2 * 1024 * 1024
MAX_COVER_SOURCE_BYTES = 32 * 1024 * 1024
MAX_COVER_PIXELS = 50_000_000
COVER_PREVIEW_SIZE = (512, 512)
COVER_LIGHTBOX_SIZE = (2400, 2400)

class ArchiveInspectionError(ValueError):
    """Raised when an archive cannot be safely inspected."""


def _natural_key(value: str) -> list[tuple[int, object]]:
    return [
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in re.split(r"(\d+)", value)
    ]


def _archive_member_path(name: str) -> PurePosixPath:
    """Interpret archive member paths consistently, regardless of slash style."""
    return PurePosixPath(name.replace("\\", "/"))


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
    *,
    allow_duplicate_comicinfo: bool = False,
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
            if _archive_member_path(name).suffix.casefold() in IMAGE_EXTENSIONS
            and not _archive_member_path(name).as_posix().startswith("__MACOSX/")
        ),
        key=_natural_key,
    )

    comicinfo_entries = [
        entry for entry in files
        if _archive_member_path(str(getattr(entry, "filename"))).name.casefold() == "comicinfo.xml"
    ]
    if len(comicinfo_entries) > 1:
        if not allow_duplicate_comicinfo:
            raise ArchiveInspectionError("Archive contains multiple ComicInfo.xml files")
        newest = max(
            enumerate(comicinfo_entries),
            key=lambda item: (tuple(getattr(item[1], "date_time", ())), item[0]),
        )[1]
        comicinfo_entries = [newest]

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
    # Filename-derived values are provisional editor defaults, not embedded XML.
    # Parse the name whether or not ComicInfo.xml exists, but never replace a
    # populated ComicInfo value with a filename guess.
    filename_metadata = parse_comic_filename(source_name) or {}
    if filename_metadata.get("issue_number"):
        issue_number = str(filename_metadata["issue_number"])
        numeric_issue = re.match(r"^(-?)0*(\d+)(.*)$", issue_number)
        if numeric_issue:
            sign, digits, suffix = numeric_issue.groups()
            filename_metadata["issue_number"] = f"{sign}{int(digits)}{suffix}"

    filename_derived_fields: list[str] = []
    if comicinfo_entries:
        metadata = metadata or {}
        for field, value in filename_metadata.items():
            current = metadata.get(field)
            if current is None or (isinstance(current, str) and not current.strip()):
                metadata[field] = value
                filename_derived_fields.append(field)
    else:
        metadata = filename_metadata or None
        filename_derived_fields = list(filename_metadata) if metadata else []

    metadata_source = "ComicInfo.xml" if comicinfo_entries else "Filename" if metadata else None

    return {
        "filename": _archive_member_path(source_name).name,
        "archive_type": archive_type,
        "valid": True,
        "entry_count": len(entries),
        "page_count": len(image_names),
        "cover_entry": _cover_member_name(image_names, metadata),
        "pages": image_names,
        "metadata": metadata if metadata else None,
        "metadata_source": metadata_source,
        "filename_derived_fields": filename_derived_fields,
        "metadata_schema_valid": metadata_schema_valid,
    }


def _read_zip_member(archive: zipfile.ZipFile, info: zipfile.ZipInfo) -> bytes:
    with archive.open(info, mode="r") as member:
        return member.read(MAX_COMICINFO_BYTES + 1)


def inspect_cbz(
    file_obj: BinaryIO,
    source_name: str = "uploaded.cbz",
    *,
    allow_duplicate_comicinfo: bool = False,
) -> dict[str, object]:
    """Inspect a seekable CBZ stream without extracting or modifying it."""
    try:
        file_obj.seek(0)
        with zipfile.ZipFile(file_obj, mode="r") as archive:
            return _inspection_result(
                source_name,
                "cbz",
                archive.infolist(),
                lambda info: _read_zip_member(archive, info),
                allow_duplicate_comicinfo=allow_duplicate_comicinfo,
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


def _cover_member_order(
    names: list[str], metadata: dict[str, object] | None = None,
) -> list[str]:
    """Order pages with ComicInfo FrontCover designation ahead of filename fallback."""
    natural_names = sorted(names, key=_natural_key)
    preferred: list[str] = []
    pages = metadata.get("pages") if isinstance(metadata, dict) else None
    if isinstance(pages, list):
        for page in pages:
            if not isinstance(page, dict) or str(page.get("type") or "").casefold() != "frontcover":
                continue
            try:
                image_index = int(page.get("image"))
            except (TypeError, ValueError):
                continue
            if 0 <= image_index < len(natural_names):
                preferred.append(natural_names[image_index])
    for name in natural_names:
        stem = _archive_member_path(name).stem.casefold().replace(" ", "").replace("-", "").replace("_", "")
        if stem in {"cover", "frontcover"}:
            preferred.append(name)
            break
    ordered: list[str] = []
    for name in preferred + natural_names:
        if name not in ordered:
            ordered.append(name)
    return ordered


def _cover_member_name(
    names: list[str], metadata: dict[str, object] | None = None,
) -> str | None:
    """Prefer ComicInfo FrontCover, then conventional names, then natural order."""
    ordered = _cover_member_order(names, metadata)
    return ordered[0] if ordered else None


def _archive_cover_metadata(entries: list[object], read_member: Callable[[object], bytes]) -> dict[str, object] | None:
    comicinfo = [
        entry for entry in entries
        if _is_regular_file(entry)
        and _archive_member_path(str(getattr(entry, "filename"))).name.casefold() == "comicinfo.xml"
    ]
    if not comicinfo:
        return None
    if len(comicinfo) > 1:
        raise ArchiveInspectionError("Archive contains multiple ComicInfo.xml files")
    entry = comicinfo[0]
    if int(getattr(entry, "file_size", 0)) > MAX_COMICINFO_BYTES or _is_password_protected(entry):
        return None
    try:
        raw = read_member(entry)
        if len(raw) > MAX_COMICINFO_BYTES:
            return None
        return _parse_comicinfo(raw)
    except (ArchiveInspectionError, OSError, RuntimeError):
        return None


def _validate_cover_source(raw: bytes) -> None:
    """Validate untrusted archive image bytes before hashing or previewing."""
    if not raw or len(raw) > MAX_COVER_SOURCE_BYTES:
        raise ArchiveInspectionError("Cover image is empty or exceeds the 32 MiB source limit")
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.width <= 0 or source.height <= 0 or source.width * source.height > MAX_COVER_PIXELS:
                raise ArchiveInspectionError("Cover image dimensions exceed the preview safety limit")
            source.load()
    except ArchiveInspectionError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ArchiveInspectionError(f"Unable to decode cover image: {exc}") from exc


def _make_cover_preview(raw: bytes, max_size: tuple[int, int] = COVER_PREVIEW_SIZE) -> bytes:
    """Decode an archive image and return a bounded JPEG image for the UI."""
    _validate_cover_source(raw)
    try:
        with Image.open(io.BytesIO(raw)) as source:
            image = ImageOps.exif_transpose(source)
            if image.mode in ("RGBA", "LA") or "transparency" in image.info:
                rgba = image.convert("RGBA")
                background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                background.alpha_composite(rgba)
                preview_image = background.convert("RGB")
                rgba.close()
                background.close()
            else:
                preview_image = image.convert("RGB")
            preview_image.thumbnail(max_size, Image.Resampling.LANCZOS)
            output = io.BytesIO()
            preview_image.save(output, format="JPEG", quality=82, optimize=True)
            preview_image.close()
            return output.getvalue()
    except ArchiveInspectionError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ArchiveInspectionError(f"Unable to decode cover image: {exc}") from exc


def extract_cover_image_bytes(
    file_obj: BinaryIO, source_name: str, page_index: int = 0, *,
    with_page_index: bool = False,
) -> bytes | tuple[int, bytes]:
    """Return validated original image bytes in ComicInfo-aware cover-first order.

    ComicInfo Pages/Image is interpreted against naturally sorted archive image
    entries. FrontCover wins, then a conventional cover filename, then page order.
    The first eight pages are available for identification's expanded pass.
    """
    if page_index < 0 or page_index > 7:
        raise ArchiveInspectionError("Only the first eight archive pages can be previewed for identification")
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
                image_infos = [
                    info for info in entries if not info.is_dir()
                    and _archive_member_path(info.filename).suffix.casefold() in IMAGE_EXTENSIONS
                    and not _archive_member_path(info.filename).as_posix().startswith("__MACOSX/")
                ]
                names = sorted((str(info.filename) for info in image_infos), key=_natural_key)
                if not names:
                    raise ArchiveInspectionError("Archive does not contain a cover image")
                metadata = _archive_cover_metadata(entries, lambda info: _read_zip_member(archive, info))
                ordered_names = _cover_member_order(names, metadata)
                if page_index >= len(ordered_names):
                    raise ArchiveInspectionError("Archive does not contain that many image pages")
                chosen = ordered_names[page_index]
                info = archive.getinfo(chosen)
                if info.file_size > MAX_COVER_SOURCE_BYTES:
                    raise ArchiveInspectionError("Cover image exceeds the 32 MiB source limit")
                with archive.open(info, "r") as member:
                    raw = member.read(MAX_COVER_SOURCE_BYTES + 1)
                _validate_cover_source(raw)
                return (names.index(chosen), raw) if with_page_index else raw
        if suffix == ".cbr":
            with rarfile.RarFile(file_obj, mode="r", errors="strict") as archive:
                entries = archive.infolist()
                try:
                    validate_archive_entries(entries)
                except UnsafeArchiveError as exc:
                    raise ArchiveInspectionError(str(exc)) from exc
                image_infos = [
                    info for info in entries if _is_regular_file(info)
                    and _archive_member_path(str(info.filename)).suffix.casefold() in IMAGE_EXTENSIONS
                    and not _archive_member_path(str(info.filename)).as_posix().startswith("__MACOSX/")
                ]
                names = sorted((str(info.filename) for info in image_infos), key=_natural_key)
                if not names:
                    raise ArchiveInspectionError("Archive does not contain a cover image")
                metadata = _archive_cover_metadata(entries, lambda info: _read_rar_member(archive, info))
                ordered_names = _cover_member_order(names, metadata)
                if page_index >= len(ordered_names):
                    raise ArchiveInspectionError("Archive does not contain that many image pages")
                chosen = ordered_names[page_index]
                info = next(item for item in image_infos if str(item.filename) == chosen)
                if int(getattr(info, "file_size", 0)) > MAX_COVER_SOURCE_BYTES:
                    raise ArchiveInspectionError("Cover image exceeds the 32 MiB source limit")
                with archive.open(info, mode="r") as member:
                    raw = member.read(MAX_COVER_SOURCE_BYTES + 1)
                _validate_cover_source(raw)
                return (names.index(chosen), raw) if with_page_index else raw
        raise ArchiveInspectionError("Only CBZ and CBR archives are supported")
    except ArchiveInspectionError:
        raise
    except (zipfile.BadZipFile, rarfile.Error, OSError, RuntimeError, NotImplementedError) as exc:
        raise ArchiveInspectionError(f"Unable to extract cover image: {exc}") from exc


def extract_cover_preview(
    file_obj: BinaryIO, source_name: str, page_index: int = 0, *,
    with_page_index: bool = False,
) -> bytes | tuple[int, bytes]:
    """Return a bounded JPEG preview for the UI, preserving optional page index."""
    result = extract_cover_image_bytes(
        file_obj, source_name, page_index, with_page_index=with_page_index,
    )
    if with_page_index:
        archive_page_index, raw = result
        return archive_page_index, _make_cover_preview(raw)
    return _make_cover_preview(result)


def extract_cover_lightbox(file_obj: BinaryIO, source_name: str) -> bytes:
    """Return a larger bounded JPEG cover for the editor lightbox."""
    raw = extract_cover_image_bytes(file_obj, source_name)
    return _make_cover_preview(raw, COVER_LIGHTBOX_SIZE)

