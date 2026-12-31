"""Read-only inspection of CBZ and CBR comic archives.

CBZ is read with Python's ZIP support. CBR is parsed with rarfile, which uses
the 7-Zip RAR backend for compressed members.
No archive members are extracted to the application workspace or modified.
"""

from __future__ import annotations

import io
import re
import zipfile
from typing import BinaryIO, Callable

import rarfile
from PIL import Image, ImageOps, UnidentifiedImageError

from archive_manager.services.archive_safety import UnsafeArchiveError, validate_archive_entries
from archive_manager.services.archive_entries import (
    archive_member_path,
    comicinfo_entries,
    image_page_entries,
    is_archive_regular_file,
    natural_sort_key,
    natural_sorted,
)
from archive_manager.services.comicinfo_xml import read_comicinfo_xml, ComicInfoXmlError
from archive_manager.services.comicinfo_schema import SchemaValidationError, validate_comicinfo_xml
from archive_manager.services.filename_parser import parse_comic_filename

MAX_ARCHIVE_ENTRIES = 10_000
MAX_COMICINFO_BYTES = 2 * 1024 * 1024
MAX_COVER_SOURCE_BYTES = 32 * 1024 * 1024
MAX_COVER_PIXELS = 50_000_000
COVER_PREVIEW_SIZE = (512, 512)
COVER_LIGHTBOX_SIZE = (2400, 2400)

class ArchiveInspectionError(ValueError):
    """Raised when an archive cannot be safely inspected."""


def _local_name(tag: str) -> str:
    """Remove an optional XML namespace from an element name."""
    return tag.rsplit("}", 1)[-1]


def _parse_comicinfo(xml_bytes: bytes) -> dict[str, object]:
    try:
        return read_comicinfo_xml(xml_bytes)
    except ComicInfoXmlError as exc:
        raise ArchiveInspectionError(str(exc)) from exc


def _is_password_protected(entry: object) -> bool:
    check = getattr(entry, "needs_password", None)
    return bool(check()) if callable(check) else False


def _is_regular_file(entry: object) -> bool:
    return is_archive_regular_file(entry)


def _apply_default_page_list(
    metadata: dict[str, object] | None,
    image_count: int,
) -> dict[str, object] | None:
    """Build ComicTagger-style Page records from archive image entries.

    ComicInfo Page element order identifies archive image order. The Image
    attribute is display order. Existing records therefore stay in their XML
    order, and missing archive-image records are appended in archive order.
    This reads archive directory records only, never image payloads.
    """
    if image_count <= 0:
        return metadata

    result = dict(metadata or {})
    raw_pages = result.get("pages")
    pages = [dict(page) for page in raw_pages if isinstance(page, dict)] if isinstance(raw_pages, list) else []
    # ComicInfo Page element order maps to archive image order. The Image
    # attribute is the display order, so never use it to match an existing
    # record to an archive entry.
    used_display_indexes = {
        page["image"]
        for page in pages
        if isinstance(page.get("image"), int) and not isinstance(page.get("image"), bool)
    }
    for archive_index in range(len(pages), image_count):
        display_index = archive_index
        while display_index in used_display_indexes:
            display_index += 1
        pages.append({
            "image": display_index,
            "type": "Story",
            "double_page": False,
            "image_size": 0,
            "image_width": -1,
            "image_height": -1,
        })
        used_display_indexes.add(display_index)

    if pages and not any(
        "FrontCover" in str(page.get("type") or "").split()
        for page in pages
    ):
        first_display_page = min(range(len(pages)), key=lambda index: pages[index]["image"])
        pages[first_display_page] = {**pages[first_display_page], "type": "FrontCover"}

    result["pages"] = pages
    return result


def _inspection_result(
    source_name: str,
    archive_type: str,
    entries: list[object],
    read_member: Callable[[object], bytes],
    *,
    allow_duplicate_comicinfo: bool = False,
    defer_page_list: bool = False,
) -> dict[str, object]:
    try:
        validate_archive_entries(entries)
    except UnsafeArchiveError as exc:
        raise ArchiveInspectionError(str(exc)) from exc

    files = [entry for entry in entries if _is_regular_file(entry)]
    image_names = natural_sorted(
        str(getattr(entry, "filename")) for entry in image_page_entries(files)
    )

    comicinfo_matches = comicinfo_entries(files)
    if len(comicinfo_matches) > 1:
        if not allow_duplicate_comicinfo:
            raise ArchiveInspectionError("Archive contains multiple ComicInfo.xml files")
        newest = max(
            enumerate(comicinfo_matches),
            key=lambda item: (tuple(getattr(item[1], "date_time", ())), item[0]),
        )[1]
        comicinfo_matches = [newest]

    metadata = None
    metadata_schema_valid = None
    if comicinfo_matches:
        info = comicinfo_matches[0]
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
    if comicinfo_matches:
        metadata = metadata or {}
        for field, value in filename_metadata.items():
            current = metadata.get(field)
            if current is None or (isinstance(current, str) and not current.strip()):
                metadata[field] = value
                filename_derived_fields.append(field)
    else:
        metadata = filename_metadata or None
        filename_derived_fields = list(filename_metadata) if metadata else []

    metadata_source = "ComicInfo.xml" if comicinfo_matches else "Filename" if metadata else None
    if not defer_page_list:
        metadata = _apply_default_page_list(metadata, len(image_names))

    return {
        "filename": archive_member_path(source_name).name,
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
    defer_page_list: bool = False,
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
                defer_page_list=defer_page_list,
            )
    except ArchiveInspectionError:
        raise
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError) as exc:
        raise ArchiveInspectionError(f"Unable to read CBZ archive: {exc}") from exc


def _read_rar_member(archive: rarfile.RarFile, info: rarfile.RarInfo) -> bytes:
    with archive.open(info, mode="r") as member:
        return member.read(MAX_COMICINFO_BYTES + 1)


def inspect_cbr(
    file_obj: BinaryIO,
    source_name: str = "uploaded.cbr",
    *,
    defer_page_list: bool = False,
) -> dict[str, object]:
    """Inspect a seekable CBR stream using rarfile, without extracting files to disk."""
    try:
        file_obj.seek(0)
        with rarfile.RarFile(file_obj, mode="r", errors="strict") as archive:
            return _inspection_result(
                source_name,
                "cbr",
                archive.infolist(),
                lambda info: _read_rar_member(archive, info),
                defer_page_list=defer_page_list,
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
    natural_names = sorted(names, key=natural_sort_key)
    preferred: list[str] = []
    pages = metadata.get("pages") if isinstance(metadata, dict) else None
    if isinstance(pages, list):
        # ComicInfo Page element order identifies the archive image. The
        # Image attribute is the page's display index, not its archive index.
        for archive_index, page in enumerate(pages):
            if not isinstance(page, dict) or str(page.get("type") or "").casefold() != "frontcover":
                continue
            if archive_index < len(natural_names):
                preferred.append(natural_names[archive_index])
    for name in natural_names:
        stem = archive_member_path(name).stem.casefold().replace(" ", "").replace("-", "").replace("_", "")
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
    comicinfo = comicinfo_entries(entries)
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
    The first eight ordered image pages are available for preview selection.
    ComicVine identification requests only page_index=0.
    """
    if page_index < 0 or page_index > 7:
        raise ArchiveInspectionError("Only the first eight archive pages are available for preview selection")
    suffix = archive_member_path(source_name).suffix.casefold()
    try:
        file_obj.seek(0)
        if suffix == ".cbz":
            with zipfile.ZipFile(file_obj, mode="r") as archive:
                entries = archive.infolist()
                try:
                    validate_archive_entries(entries)
                except UnsafeArchiveError as exc:
                    raise ArchiveInspectionError(str(exc)) from exc
                image_infos = image_page_entries(entries)
                names = natural_sorted(str(info.filename) for info in image_infos)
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
                image_infos = image_page_entries(entries)
                names = natural_sorted(str(info.filename) for info in image_infos)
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



PAGE_THUMBNAIL_SIZE = (160, 220)
PAGE_LIGHTBOX_SIZE = (900, 1200)


def extract_page_preview(
    file_obj: BinaryIO,
    source_name: str,
    archive_index: int,
    *,
    lightbox: bool = False,
) -> bytes:
    """Read one naturally ordered archive image and return a bounded JPEG preview.

    Page previews are generated on demand and are not stored in the persistent
    application cache. The archive image is decoded only for this request.
    """
    if archive_index < 0:
        raise ArchiveInspectionError("Page index must be zero or greater")

    suffix = archive_member_path(source_name).suffix.casefold()
    max_size = PAGE_LIGHTBOX_SIZE if lightbox else PAGE_THUMBNAIL_SIZE
    try:
        file_obj.seek(0)
        if suffix == ".cbz":
            with zipfile.ZipFile(file_obj, mode="r") as archive:
                entries = archive.infolist()
                try:
                    validate_archive_entries(entries)
                except UnsafeArchiveError as exc:
                    raise ArchiveInspectionError(str(exc)) from exc
                names = natural_sorted(
                    str(info.filename) for info in image_page_entries(entries)
                )
                if archive_index >= len(names):
                    raise ArchiveInspectionError("Archive does not contain that page image")
                info = archive.getinfo(names[archive_index])
                if info.file_size > MAX_COVER_SOURCE_BYTES:
                    raise ArchiveInspectionError("Page image exceeds the 32 MiB source limit")
                with archive.open(info, mode="r") as member:
                    raw = member.read(MAX_COVER_SOURCE_BYTES + 1)
        elif suffix == ".cbr":
            with rarfile.RarFile(file_obj, mode="r", errors="strict") as archive:
                entries = archive.infolist()
                try:
                    validate_archive_entries(entries)
                except UnsafeArchiveError as exc:
                    raise ArchiveInspectionError(str(exc)) from exc
                image_entries = image_page_entries(entries)
                names = natural_sorted(str(info.filename) for info in image_entries)
                if archive_index >= len(names):
                    raise ArchiveInspectionError("Archive does not contain that page image")
                info = next(item for item in image_entries if str(item.filename) == names[archive_index])
                if int(getattr(info, "file_size", 0)) > MAX_COVER_SOURCE_BYTES:
                    raise ArchiveInspectionError("Page image exceeds the 32 MiB source limit")
                with archive.open(info, mode="r") as member:
                    raw = member.read(MAX_COVER_SOURCE_BYTES + 1)
        else:
            raise ArchiveInspectionError("Only CBZ and CBR archives are supported")

        if len(raw) > MAX_COVER_SOURCE_BYTES:
            raise ArchiveInspectionError("Page image exceeds the 32 MiB source limit")
        return _make_page_preview(raw, max_size)
    except ArchiveInspectionError:
        raise
    except (zipfile.BadZipFile, rarfile.Error, OSError, RuntimeError, NotImplementedError) as exc:
        raise ArchiveInspectionError(f"Unable to read page image: {exc}") from exc



def _make_page_preview(raw: bytes, max_size: tuple[int, int]) -> bytes:
    """Decode one page image once and return a safe, bounded JPEG preview."""
    if not raw or len(raw) > MAX_COVER_SOURCE_BYTES:
        raise ArchiveInspectionError("Page image is empty or exceeds the 32 MiB source limit")
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.width <= 0 or source.height <= 0 or source.width * source.height > MAX_COVER_PIXELS:
                raise ArchiveInspectionError("Page image dimensions exceed the preview safety limit")
            source.load()
            image = ImageOps.exif_transpose(source)
            try:
                if image.mode in ("RGBA", "LA") or "transparency" in image.info:
                    rgba = image.convert("RGBA")
                    background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                    try:
                        background.alpha_composite(rgba)
                        preview_image = background.convert("RGB")
                    finally:
                        rgba.close()
                        background.close()
                else:
                    preview_image = image.convert("RGB")
                try:
                    preview_image.thumbnail(max_size, Image.Resampling.LANCZOS)
                    output = io.BytesIO()
                    preview_image.save(output, format="JPEG", quality=82, optimize=True)
                    return output.getvalue()
                finally:
                    preview_image.close()
            finally:
                if image is not source:
                    image.close()
    except ArchiveInspectionError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ArchiveInspectionError(f"Unable to decode page image: {exc}") from exc


def inspect_double_page_candidates(file_obj: BinaryIO, source_name: str) -> dict[str, object]:
    """Read page dimensions and byte sizes for an explicit double-page scan.

    This mirrors ComicTagger's page metadata scan: page dimensions determine
    DoublePage (width >= height), while the source byte size and dimensions
    populate the non-editable ComicInfo Page attributes. Images are processed
    one at a time and are never extracted to disk or retained in a cache.
    Unreadable, oversized, or unsafe images are skipped without blocking the
    remaining pages.
    """
    suffix = archive_member_path(source_name).suffix.casefold()
    scanned_pages: list[dict[str, int | bool]] = []
    skipped_count = 0

    def scan_entries(entries: list[object], read_member: Callable[[object], bytes]) -> None:
        nonlocal skipped_count
        try:
            validate_archive_entries(entries)
        except UnsafeArchiveError as exc:
            raise ArchiveInspectionError(str(exc)) from exc

        image_entries = image_page_entries(entries)
        names = natural_sorted(str(getattr(entry, "filename")) for entry in image_entries)
        entries_by_name = {str(getattr(entry, "filename")): entry for entry in image_entries}

        for archive_index, name in enumerate(names):
            info = entries_by_name[name]
            if _is_password_protected(info) or int(getattr(info, "file_size", 0) or 0) > MAX_COVER_SOURCE_BYTES:
                skipped_count += 1
                continue
            try:
                raw = read_member(info)
                if not raw or len(raw) > MAX_COVER_SOURCE_BYTES:
                    skipped_count += 1
                    continue
                with Image.open(io.BytesIO(raw)) as source:
                    width, height = source.size
                    if width <= 0 or height <= 0 or width * height > MAX_COVER_PIXELS:
                        skipped_count += 1
                        continue
                    scanned_pages.append({
                        "archive_index": archive_index,
                        "image_size": len(raw),
                        "image_width": width,
                        "image_height": height,
                        "double_page": width >= height,
                    })
            except (
                UnidentifiedImageError,
                OSError,
                ValueError,
                Image.DecompressionBombError,
                RuntimeError,
                rarfile.Error,
                zipfile.BadZipFile,
                NotImplementedError,
            ):
                skipped_count += 1

    try:
        file_obj.seek(0)
        if suffix == ".cbz":
            with zipfile.ZipFile(file_obj, mode="r") as archive:
                def read_zip_page(info: object) -> bytes:
                    with archive.open(info, mode="r") as member:
                        return member.read(MAX_COVER_SOURCE_BYTES + 1)
                scan_entries(archive.infolist(), read_zip_page)
        elif suffix == ".cbr":
            with rarfile.RarFile(file_obj, mode="r", errors="strict") as archive:
                def read_rar_page(info: object) -> bytes:
                    with archive.open(info, mode="r") as member:
                        return member.read(MAX_COVER_SOURCE_BYTES + 1)
                scan_entries(archive.infolist(), read_rar_page)
        else:
            raise ArchiveInspectionError("Only CBZ and CBR archives are supported")
    except ArchiveInspectionError:
        raise
    except (zipfile.BadZipFile, rarfile.Error, OSError, RuntimeError, NotImplementedError) as exc:
        raise ArchiveInspectionError(f"Unable to scan archive pages: {exc}") from exc

    return {
        "pages": scanned_pages,
        "scanned_count": len(scanned_pages),
        "skipped_count": skipped_count,
    }
