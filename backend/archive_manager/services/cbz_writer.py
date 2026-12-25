"""Staged CBZ metadata updates and safe CBR-to-CBZ conversion."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
import zipfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath

import rarfile
from zipremove import ZipFile as RepackingZipFile

from archive_manager.services.archive_safety import UnsafeArchiveError, validate_archive_entries
from archive_manager.services.archive_inspector import (
    IMAGE_EXTENSIONS,
    ArchiveInspectionError,
    _natural_key,
    inspect_cbz,
    inspect_cbr,
)
from archive_manager.services.comicinfo_xml import (
    ComicInfoXmlError,
    MAX_COMICINFO_BYTES,
    update_comicinfo_xml,
)


class CBZWriteError(RuntimeError):
    """Raised when a staged comic archive update cannot be completed safely."""



_ARCHIVE_COPY_CHUNK_SIZE = 4 * 1024 * 1024
_CBR_BSDTAR_TIMEOUT_SECONDS = 30 * 60
_LOGGER = logging.getLogger(__name__)


def _comicinfo_entries(infos: list[zipfile.ZipInfo]) -> list[zipfile.ZipInfo]:
    return [
        info for info in infos
        if not info.is_dir()
        and PurePosixPath(info.filename.replace("\\", "/")).name.casefold() == "comicinfo.xml"
    ]


def _archive_member_signature(path: Path) -> list[tuple[str, int, int, int]]:
    with zipfile.ZipFile(path, "r") as archive:
        return [
            (info.filename, info.CRC, info.file_size, info.compress_size)
            for info in archive.infolist()
            if not info.is_dir()
            and PurePosixPath(info.filename.replace("\\", "/")).name.casefold() != "comicinfo.xml"
        ]


def _stage_cbz_copy_patch(
    source: Path,
    temporary: Path,
    comicinfo_xml: bytes | None,
    progress_callback: Callable[[int, int], None] | None = None,
    replacement_name: str | None = None,
    replacement_bytes: bytes | None = None,
) -> None:
    """Copy a CBZ, remove old ComicInfo local records, then append replacement XML.

    Comic page records are moved as raw ZIP data by zipremove. They are not
    decompressed, recompressed, or CRC-scanned during this metadata-only patch.
    """
    source_signature = _archive_member_signature(source)
    if replacement_name is not None:
        source_signature = [item for item in source_signature if item[0] != replacement_name]
    source_size = source.stat().st_size
    copied = 0
    with source.open("rb") as input_stream, temporary.open("wb") as output_stream:
        while chunk := input_stream.read(_ARCHIVE_COPY_CHUNK_SIZE):
            output_stream.write(chunk)
            copied += len(chunk)
            if progress_callback:
                progress_callback(copied, max(1, source_size))
        output_stream.flush()
        os.fsync(output_stream.fileno())

    with RepackingZipFile(temporary, "a") as archive:
        metadata_entries = _comicinfo_entries(archive.infolist())
        removed_entries = list(metadata_entries)
        if replacement_name is not None:
            replacement_entries = [info for info in archive.infolist() if info.filename == replacement_name]
            if len(replacement_entries) != 1:
                raise CBZWriteError("The existing cover filename is missing or duplicated")
            removed_entries.extend(replacement_entries)
        removed = [archive.remove(info) for info in removed_entries]
        if removed:
            archive.repack(removed, chunk_size=_ARCHIVE_COPY_CHUNK_SIZE)
        if replacement_name is not None and replacement_bytes is not None:
            original_info = replacement_entries[0]
            replacement_info = zipfile.ZipInfo(replacement_name, date_time=original_info.date_time)
            replacement_info.compress_type = zipfile.ZIP_DEFLATED
            replacement_info.create_system = original_info.create_system
            replacement_info.external_attr = original_info.external_attr
            replacement_info.internal_attr = original_info.internal_attr
            replacement_info.comment = original_info.comment
            replacement_info.extra = b""
            archive.writestr(replacement_info, replacement_bytes)
        if comicinfo_xml is not None:
            info = zipfile.ZipInfo("ComicInfo.xml")
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, comicinfo_xml)

    with zipfile.ZipFile(temporary, "r") as check:
        metadata = _comicinfo_entries(check.infolist())
        expected_count = 1 if comicinfo_xml is not None else 0
        if len(metadata) != expected_count:
            raise CBZWriteError("Patched archive contains an unexpected number of ComicInfo.xml entries")
        if comicinfo_xml is not None and metadata[0].filename != "ComicInfo.xml":
            raise CBZWriteError("Replacement ComicInfo.xml is not at the archive root")
        if check.comment != _read_zip_comment(source):
            raise CBZWriteError("Patched archive comment changed unexpectedly")

    staged_signature = _archive_member_signature(temporary)
    if replacement_name is not None:
        staged_signature = [item for item in staged_signature if item[0] != replacement_name]
    if staged_signature != source_signature:
        raise CBZWriteError("Patched archive changed an unchanged archive member")
    if replacement_name is not None:
        with zipfile.ZipFile(temporary, "r") as check:
            matches = [info for info in check.infolist() if info.filename == replacement_name]
            if len(matches) != 1 or check.read(matches[0]) != replacement_bytes:
                raise CBZWriteError("Replacement cover bytes did not survive archive staging")

    if progress_callback:
        progress_callback(max(1, source_size), max(1, source_size))


def _read_zip_comment(path: Path) -> bytes:
    with zipfile.ZipFile(path, "r") as archive:
        return archive.comment


def _cbr_page_names(entries: list[object]) -> list[str]:
    """Return image member names in the same natural order used by inspection."""
    names = [
        str(entry.filename)
        for entry in entries
        if not entry.is_dir()
        and PurePosixPath(str(entry.filename).replace("\\", "/")).suffix.casefold() in IMAGE_EXTENSIONS
        and not PurePosixPath(str(entry.filename).replace("\\", "/")).as_posix().startswith("__MACOSX/")
    ]
    return sorted(names, key=_natural_key)


def _run_bsdtar_conversion(source: Path, temporary: Path) -> None:
    """Convert one complete RAR archive with libarchive, without extracting to disk."""
    environment = os.environ.copy()
    environment["LANG"] = "C.UTF-8"
    environment["LC_ALL"] = "C.UTF-8"
    subprocess.run(
        ["bsdtar", "-cf", str(temporary), "--format", "zip", "--options", "zip:compression=store", f"@{source}"],
        check=True, capture_output=True, text=True, env=environment,
        timeout=_CBR_BSDTAR_TIMEOUT_SECONDS,
    )


def _patch_converted_comicinfo(temporary: Path, updates: dict[str, object | None]) -> None:
    """Update ComicInfo in a disposable converted CBZ using raw-record repacking."""
    with zipfile.ZipFile(temporary, "r") as archive:
        metadata_entries = _comicinfo_entries(archive.infolist())
        if len(metadata_entries) > 1:
            raise CBZWriteError("Converted archive contains multiple ComicInfo.xml files")
        if metadata_entries:
            info = metadata_entries[0]
            if info.file_size > MAX_COMICINFO_BYTES:
                raise CBZWriteError("ComicInfo.xml exceeds the 2 MiB safety limit")
            with archive.open(info, "r") as member:
                existing_xml = member.read(MAX_COMICINFO_BYTES + 1)
            if len(existing_xml) > MAX_COMICINFO_BYTES:
                raise CBZWriteError("ComicInfo.xml exceeds the 2 MiB safety limit")
        else:
            existing_xml = b'<?xml version="1.0" encoding="utf-8"?><ComicInfo />'

    updated_xml = update_comicinfo_xml(existing_xml, updates)
    with RepackingZipFile(temporary, "a") as archive:
        metadata_entries = _comicinfo_entries(archive.infolist())
        removed = [archive.remove(info) for info in metadata_entries]
        if removed:
            archive.repack(removed, chunk_size=_ARCHIVE_COPY_CHUNK_SIZE)
        metadata_info = zipfile.ZipInfo("ComicInfo.xml")
        metadata_info.compress_type = zipfile.ZIP_STORED
        archive.writestr(metadata_info, updated_xml)


def _convert_cbr_with_rarfile(
    source: Path,
    temporary: Path,
    updates: dict[str, object | None],
    progress_callback: Callable[[int, int], None] | None,
) -> None:
    """Compatibility fallback using the existing 7-Zip-backed rarfile reader."""
    with rarfile.RarFile(source, mode="r", errors="strict") as original:
        entries = original.infolist()
        validate_archive_entries(entries)
        files = [entry for entry in entries if not entry.is_dir()]
        metadata_entries = [
            entry for entry in files
            if PurePosixPath(str(entry.filename).replace("\\", "/")).name.casefold() == "comicinfo.xml"
        ]
        if len(metadata_entries) > 1:
            raise CBZWriteError("Archive contains multiple ComicInfo.xml files")
        if metadata_entries:
            info = metadata_entries[0]
            if int(getattr(info, "file_size", 0)) > MAX_COMICINFO_BYTES:
                raise CBZWriteError("ComicInfo.xml exceeds the 2 MiB safety limit")
            with original.open(info, mode="r") as member:
                existing_xml = member.read(MAX_COMICINFO_BYTES + 1)
            if len(existing_xml) > MAX_COMICINFO_BYTES:
                raise CBZWriteError("ComicInfo.xml exceeds the 2 MiB safety limit")
        else:
            existing_xml = b'<?xml version="1.0" encoding="utf-8"?><ComicInfo />'
        updated_xml = update_comicinfo_xml(existing_xml, updates)
        progress_total = len(entries) + (0 if metadata_entries else 1)
        progress_completed = 0
        with zipfile.ZipFile(temporary, "w", allowZip64=True) as output:
            for info in entries:
                name = str(info.filename).replace("\\", "/")
                if info.is_dir() and not name.endswith("/"):
                    name += "/"
                try:
                    date_time = tuple(info.date_time)
                except (AttributeError, TypeError):
                    date_time = (1980, 1, 1, 0, 0, 0)
                zip_info = zipfile.ZipInfo(name, date_time=date_time)
                zip_info.compress_type = zipfile.ZIP_STORED
                zip_info.create_system = 3
                if info.is_dir():
                    zip_info.external_attr = (0o40755 << 16) | 0x10
                    output.writestr(zip_info, b"")
                elif metadata_entries and info is metadata_entries[0]:
                    continue
                else:
                    with original.open(info, mode="r") as source_member:
                        with output.open(zip_info, "w") as target_member:
                            shutil.copyfileobj(source_member, target_member, length=1024 * 1024)
                progress_completed += 1
                if progress_callback:
                    progress_callback(progress_completed, progress_total)
            metadata_info = zipfile.ZipInfo("ComicInfo.xml")
            metadata_info.compress_type = zipfile.ZIP_STORED
            output.writestr(metadata_info, updated_xml)
            progress_completed += 1
            if progress_callback:
                progress_callback(progress_completed, progress_total)


def stage_cbr_as_cbz_metadata_update(
    source_path: str | Path,
    staged_path: str | Path,
    updates: dict[str, object | None],
    progress_callback: Callable[[int, int], None] | None = None,
    conversion_method_callback: Callable[[str], None] | None = None,
) -> Path:
    """Convert CBR with one-pass bsdtar first and the 7-Zip-backed path as fallback.

    The original CBR is only listed before conversion. The temporary CBZ is
    patched and fully validated before it is installed at the staged path.
    The caller deletes the source only after the staged file is installed.
    """
    source = Path(source_path).resolve(strict=True)
    staged = Path(staged_path).resolve()
    if source.suffix.casefold() != ".cbr":
        raise CBZWriteError("Source comic must be a CBR file")
    if not source.is_file() or source == staged:
        raise CBZWriteError("Source and staged archive paths are invalid")
    if staged.exists() or not staged.parent.is_dir():
        raise CBZWriteError("Staged archive path already exists or its directory is missing")
    if not updates:
        raise CBZWriteError("At least one metadata field must be supplied")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".archive-manager-cbr-convert-", suffix=".cbz", dir=staged.parent,
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with rarfile.RarFile(source, mode="r", errors="strict") as original:
            entries = original.infolist()
            validate_archive_entries(entries)
            expected_pages = _cbr_page_names(entries)

        conversion_method = "CBR → CBZ (bsdtar)"
        try:
            _run_bsdtar_conversion(source, temporary)
            _patch_converted_comicinfo(temporary, updates)
            with zipfile.ZipFile(temporary, "r") as converted_zip:
                converted_pages = sorted(
                    (
                        info.filename for info in converted_zip.infolist()
                        if not info.is_dir()
                        and PurePosixPath(info.filename.replace("\\", "/")).suffix.casefold() in IMAGE_EXTENSIONS
                        and not PurePosixPath(info.filename.replace("\\", "/")).as_posix().startswith("__MACOSX/")
                    ),
                    key=_natural_key,
                )
            if converted_pages != expected_pages:
                raise CBZWriteError("bsdtar changed page names or order")
            with zipfile.ZipFile(temporary, "r") as validation:
                bad_member = validation.testzip()
                if bad_member is not None:
                    raise CBZWriteError(f"bsdtar output failed CRC validation: {bad_member}")
            with temporary.open("rb") as stream:
                fast_inspection = inspect_cbz(stream, source.stem + ".cbz")
            if fast_inspection.get("metadata") is None or fast_inspection.get("pages") != expected_pages:
                raise CBZWriteError("bsdtar output failed ComicInfo or page-list validation")
            if progress_callback:
                progress_callback(max(1, len(entries)), max(1, len(entries)))
        except Exception as exc:
            temporary.unlink(missing_ok=True)
            _LOGGER.warning("bsdtar CBR conversion failed, trying rarfile fallback: %s", exc)
            _convert_cbr_with_rarfile(source, temporary, updates, progress_callback)
            conversion_method = "CBR → CBZ (7-Zip fallback)"

        with zipfile.ZipFile(temporary, "r") as validation:
            bad_member = validation.testzip()
            if bad_member is not None:
                raise CBZWriteError(f"Converted archive failed CRC validation: {bad_member}")
        with temporary.open("rb") as stream:
            converted = inspect_cbz(stream, source.stem + ".cbz")
        if converted.get("metadata") is None:
            raise CBZWriteError("Converted archive does not contain readable ComicInfo metadata")
        if converted.get("pages") != expected_pages:
            raise CBZWriteError("Converted archive page names or reading order do not match the original CBR")
        if converted.get("page_count") != len(expected_pages):
            raise CBZWriteError("Converted archive page count does not match the original CBR")
        os.replace(temporary, staged)
        if conversion_method_callback:
            conversion_method_callback(conversion_method)
        return staged
    except (rarfile.Error, zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError,
            UnsafeArchiveError, ArchiveInspectionError, ComicInfoXmlError) as exc:
        temporary.unlink(missing_ok=True)
        if isinstance(exc, CBZWriteError):
            raise
        raise CBZWriteError(f"Unable to convert CBR to CBZ safely: {exc}") from exc
    except Exception as exc:
        temporary.unlink(missing_ok=True)
        if isinstance(exc, CBZWriteError):
            raise
        raise CBZWriteError(f"Unable to convert CBR to CBZ safely: {exc}") from exc

def stage_cbz_metadata_update(
    source_path: str | Path,
    staged_path: str | Path,
    updates: dict[str, object | None],
    progress_callback: Callable[[int, int], None] | None = None,
) -> Path:
    """Stage a metadata-only CBZ patch without rewriting comic page payloads."""
    source = Path(source_path).resolve(strict=True)
    staged = Path(staged_path).resolve()
    if source.suffix.casefold() != ".cbz":
        raise CBZWriteError("Metadata writing is currently supported for CBZ files only")
    if not source.is_file() or source == staged:
        raise CBZWriteError("Source and staged archive paths are invalid")
    if staged.exists() or not staged.parent.is_dir():
        raise CBZWriteError("Staged archive path already exists or its directory is missing")
    if not updates:
        raise CBZWriteError("At least one metadata field must be supplied")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".archive-manager-stage-", suffix=".cbz", dir=staged.parent,
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with zipfile.ZipFile(source, "r") as original:
            entries = original.infolist()
            validate_archive_entries(entries)
            metadata_entries = _comicinfo_entries(entries)
            if len(metadata_entries) > 1:
                raise CBZWriteError("Archive contains multiple ComicInfo.xml files")
            if metadata_entries:
                info = metadata_entries[0]
                if info.file_size > MAX_COMICINFO_BYTES:
                    raise CBZWriteError("ComicInfo.xml exceeds the 2 MiB safety limit")
                with original.open(info, "r") as member:
                    existing_xml = member.read(MAX_COMICINFO_BYTES + 1)
                if len(existing_xml) > MAX_COMICINFO_BYTES:
                    raise CBZWriteError("ComicInfo.xml exceeds the 2 MiB safety limit")
            else:
                existing_xml = b'<?xml version="1.0" encoding="utf-8"?><ComicInfo />'
            updated_xml = update_comicinfo_xml(existing_xml, updates)

        _stage_cbz_copy_patch(source, temporary, updated_xml, progress_callback)
        with temporary.open("rb") as stream:
            inspected = inspect_cbz(stream, source.name)
        if inspected.get("metadata_source") != "ComicInfo.xml" or inspected.get("metadata") is None:
            raise CBZWriteError("Staged archive does not contain readable embedded ComicInfo metadata")
        os.replace(temporary, staged)
        return staged
    except Exception as exc:
        temporary.unlink(missing_ok=True)
        if isinstance(exc, CBZWriteError):
            raise
        raise CBZWriteError(f"Unable to stage CBZ metadata update: {exc}") from exc



def stage_cbz_cover_replacement(
    source_path: str | Path,
    staged_path: str | Path,
    replacement_name: str,
    replacement_bytes: bytes,
    progress_callback: Callable[[int, int], None] | None = None,
    updates: dict[str, object | None] | None = None,
) -> Path:
    """Replace one existing cover image while retaining its archive path and page position."""
    from io import BytesIO
    from PIL import Image, ImageOps

    from archive_manager.services.archive_inspector import _validate_cover_source

    source = Path(source_path).resolve(strict=True)
    staged = Path(staged_path).resolve()
    if source.suffix.casefold() != ".cbz" or not source.is_file() or source == staged or staged.exists():
        raise CBZWriteError("Cover replacement requires a valid source CBZ and a new staged path")
    if not replacement_bytes:
        raise CBZWriteError("A replacement cover image is required")
    try:
        _validate_cover_source(replacement_bytes)
        with Image.open(BytesIO(replacement_bytes)) as image:
            oriented = ImageOps.exif_transpose(image)
            replacement_width, replacement_height = oriented.size
    except Exception as exc:
        raise CBZWriteError(f"Replacement cover is not a valid supported image: {exc}") from exc

    try:
        with zipfile.ZipFile(source, "r") as archive:
            entries = archive.infolist()
            validate_archive_entries(entries)
            names = [info.filename for info in entries if not info.is_dir()]
            if len(names) != len(set(names)):
                raise CBZWriteError("Archive contains duplicate file paths and cannot be safely edited")
            matches = [info for info in entries if not info.is_dir() and info.filename == replacement_name]
            if len(matches) != 1:
                raise CBZWriteError("The selected cover filename is missing or ambiguous")
            image_infos = [
                info for info in entries
                if not info.is_dir()
                and PurePosixPath(info.filename.replace("\\", "/")).suffix.casefold() in IMAGE_EXTENSIONS
                and not PurePosixPath(info.filename.replace("\\", "/")).as_posix().startswith("__MACOSX/")
            ]
            folders = {str(PurePosixPath(info.filename.replace("\\", "/")).parent) for info in image_infos}
            if len(folders) > 1:
                raise CBZWriteError(
                    "Cannot replace the cover. This archive contains comic pages in multiple folders. "
                    "ComicForge cannot safely determine how to preserve their paths and reading order. "
                    "Move the comic pages into a single folder within the archive, then try again. "
                    "No changes have been made to the original archive."
                )
            if matches[0] not in image_infos:
                raise CBZWriteError("The selected cover entry is not a supported comic image")
            image_names = sorted((info.filename for info in image_infos), key=_natural_key)
            cover_index = image_names.index(replacement_name)
            metadata_entries = _comicinfo_entries(entries)
            if len(metadata_entries) > 1:
                raise CBZWriteError("Archive contains multiple ComicInfo.xml files")
            if metadata_entries:
                metadata_info = metadata_entries[0]
                if metadata_info.file_size > MAX_COMICINFO_BYTES:
                    raise CBZWriteError("ComicInfo.xml exceeds the 2 MiB safety limit")
                with archive.open(metadata_info, "r") as member:
                    existing_xml = member.read(MAX_COMICINFO_BYTES + 1)
                if len(existing_xml) > MAX_COMICINFO_BYTES:
                    raise CBZWriteError("ComicInfo.xml exceeds the 2 MiB safety limit")
                from archive_manager.services.comicinfo_xml import read_comicinfo_xml
                metadata = read_comicinfo_xml(existing_xml)
                if updates:
                    from archive_manager.services.comicinfo_xml import update_comicinfo_xml
                    existing_xml = update_comicinfo_xml(existing_xml, updates)
                    metadata = read_comicinfo_xml(existing_xml)
                pages = metadata.get("pages")
                if isinstance(pages, list):
                    updated_pages = []
                    for page in pages:
                        item = dict(page)
                        if item.get("image") == cover_index:
                            if "image_size" in item:
                                item["image_size"] = len(replacement_bytes)
                            if "image_width" in item:
                                item["image_width"] = replacement_width
                            if "image_height" in item:
                                item["image_height"] = replacement_height
                        updated_pages.append(item)
                    from archive_manager.services.comicinfo_xml import update_comicinfo_xml
                    existing_xml = update_comicinfo_xml(existing_xml, {"pages": updated_pages})
            else:
                existing_xml = b'<?xml version="1.0" encoding="utf-8"?><ComicInfo />'
                if updates:
                    from archive_manager.services.comicinfo_xml import update_comicinfo_xml
                    existing_xml = update_comicinfo_xml(existing_xml, updates)

        _stage_cbz_copy_patch(
            source, staged, existing_xml, progress_callback,
            replacement_name=replacement_name, replacement_bytes=replacement_bytes,
        )
        with staged.open("rb") as stream:
            inspection = inspect_cbz(stream, source.name)
        if inspection.get("pages") != image_names or inspection.get("cover_entry") != replacement_name:
            raise CBZWriteError("Replacement archive changed page order or did not retain the selected cover")
        return staged
    except Exception as exc:
        Path(staged).unlink(missing_ok=True)
        if isinstance(exc, CBZWriteError):
            raise
        raise CBZWriteError(f"Unable to stage cover replacement safely: {exc}") from exc


def _copy_member_with_progress(
    source,
    destination,
    completed: int,
    total: int,
    progress_callback: Callable[[int, int], None] | None,
) -> int:
    while chunk := source.read(1024 * 1024):
        destination.write(chunk)
        completed += len(chunk)
        if progress_callback:
            progress_callback(completed, total)
    return completed


def stage_cbz_without_comicinfo(
    source_path: str | Path,
    staged_path: str | Path,
    progress_callback: Callable[[int, int], None] | None = None,
) -> Path:
    """Stage a CBZ copy with every ComicInfo.xml local record removed."""
    source, staged = Path(source_path).resolve(strict=True), Path(staged_path).resolve()
    if source.suffix.casefold() != ".cbz" or not source.is_file() or source == staged or staged.exists():
        raise CBZWriteError("Source or staged CBZ path is invalid")
    if not staged.parent.is_dir():
        raise CBZWriteError("Staged archive directory does not exist")
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".archive-manager-delete-tags-", suffix=".cbz", dir=staged.parent,
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with zipfile.ZipFile(source, "r") as original:
            entries = original.infolist()
            validate_archive_entries(entries)
            if not _comicinfo_entries(entries):
                raise CBZWriteError("This archive does not contain ComicInfo.xml")
        _stage_cbz_copy_patch(source, temporary, None, progress_callback)
        with temporary.open("rb") as stream:
            inspected = inspect_cbz(stream, source.name)
        if inspected.get("metadata_source") == "ComicInfo.xml":
            raise CBZWriteError("ComicInfo.xml is still present in staged archive")
        os.replace(temporary, staged)
        return staged
    except Exception as exc:
        temporary.unlink(missing_ok=True)
        if isinstance(exc, CBZWriteError):
            raise
        raise CBZWriteError(f"Unable to remove ComicInfo.xml safely: {exc}") from exc


def stage_cbr_without_comicinfo(
    source_path: str | Path,
    staged_path: str | Path,
    progress_callback: Callable[[int, int], None] | None = None,
) -> Path:
    """Convert a CBR to CBZ while omitting ComicInfo.xml and preserving page order."""
    source, staged = Path(source_path).resolve(strict=True), Path(staged_path).resolve()
    if source.suffix.casefold() != ".cbr" or not source.is_file() or source == staged or staged.exists():
        raise CBZWriteError("Source or staged CBR path is invalid")
    descriptor, temporary_name = tempfile.mkstemp(prefix=".archive-manager-delete-tags-", suffix=".cbz", dir=staged.parent)
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with rarfile.RarFile(source, mode="r", errors="strict") as original:
            entries = original.infolist()
            validate_archive_entries(entries)
            files = [i for i in entries if not i.is_dir()]
            metadata_entries = [i for i in files if PurePosixPath(str(i.filename).replace("\\", "/")).name.casefold() == "comicinfo.xml"]
            if not metadata_entries:
                raise CBZWriteError("This archive does not contain ComicInfo.xml")
            progress_total = sum(
                max(0, int(info.file_size)) for info in files
                if not any(info is item for item in metadata_entries)
            )
            progress_completed = 0
            if progress_callback:
                progress_callback(0, progress_total)
            with zipfile.ZipFile(temporary, "w", allowZip64=True) as output:
                for info in entries:
                    name = str(info.filename).replace("\\", "/")
                    if any(info is item for item in metadata_entries):
                        continue
                    zi = zipfile.ZipInfo(name, date_time=tuple(getattr(info, "date_time", (1980, 1, 1, 0, 0, 0))))
                    zi.compress_type = zipfile.ZIP_STORED
                    if info.is_dir():
                        zi.external_attr = (0o40755 << 16) | 0x10
                        output.writestr(zi, b"")
                    else:
                        with original.open(info, mode="r") as src, output.open(zi, "w") as dst:
                            progress_completed = _copy_member_with_progress(
                                src, dst, progress_completed, progress_total, progress_callback,
                            )
            if progress_callback and progress_total == 0:
                progress_callback(1, 1)
        with zipfile.ZipFile(temporary, "r") as check:
            bad = check.testzip()
            if bad is not None:
                raise CBZWriteError(f"Staged archive failed CRC validation: {bad}")
        with temporary.open("rb") as stream:
            inspected = inspect_cbz(stream, source.stem + ".cbz")
        with source.open("rb") as stream:
            original_inspection = inspect_cbr(stream, source.name)
        if inspected.get("metadata_source") == "ComicInfo.xml" or inspected.get("page_count") != original_inspection.get("page_count") or inspected.get("pages") != original_inspection.get("pages"):
            raise CBZWriteError("Converted archive failed metadata removal or page preservation checks")
        os.replace(temporary, staged)
        return staged
    except Exception as exc:
        temporary.unlink(missing_ok=True)
        if isinstance(exc, CBZWriteError):
            raise
        raise CBZWriteError(f"Unable to convert CBR and remove ComicInfo.xml safely: {exc}") from exc


def repair_cbz_multiple_comicinfo(archive_path: str | Path) -> dict[str, object]:
    """Keep the newest ComicInfo.xml, normalize it to the archive root, and replace atomically.

    Archive timestamps determine age. If timestamps tie, the later archive
    entry wins. Every existing ComicInfo.xml copy is removed and the selected
    XML is appended once as root-level ComicInfo.xml. Comic page records are
    preserved without decompression or a full CRC scan.
    """
    source = Path(archive_path).resolve(strict=True)
    if source.suffix.casefold() != ".cbz" or not source.is_file():
        raise CBZWriteError("Duplicate ComicInfo repair is supported for CBZ files only")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".archive-manager-repair-comicinfo-", suffix=".cbz", dir=source.parent,
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with zipfile.ZipFile(source, "r") as original:
            entries = original.infolist()
            validate_archive_entries(entries)
            metadata = [
                (index, info) for index, info in enumerate(entries)
                if not info.is_dir()
                and PurePosixPath(info.filename.replace("\\", "/")).name.casefold() == "comicinfo.xml"
            ]
            if len(metadata) < 2:
                raise CBZWriteError("Archive does not contain multiple ComicInfo.xml files")

            newest_index, newest_info = max(
                metadata, key=lambda item: (tuple(item[1].date_time), item[0]),
            )
            removed_names = [
                info.filename for index, info in metadata if index != newest_index
            ]
            if newest_info.file_size > MAX_COMICINFO_BYTES:
                raise CBZWriteError("ComicInfo.xml exceeds the 2 MiB safety limit")
            with original.open(newest_info, "r") as member:
                newest_xml = member.read(MAX_COMICINFO_BYTES + 1)
            if len(newest_xml) > MAX_COMICINFO_BYTES:
                raise CBZWriteError("ComicInfo.xml exceeds the 2 MiB safety limit")

            _stage_cbz_copy_patch(source, temporary, newest_xml)

        with temporary.open("rb") as stream:
            inspection = inspect_cbz(stream, source.name)
        if inspection.get("metadata_source") != "ComicInfo.xml" or not inspection.get("metadata"):
            raise CBZWriteError("Newest ComicInfo.xml could not be read after normalization")

        os.replace(temporary, source)
        inspection["comicinfo_repair"] = {
            "removed": removed_names,
            "kept": newest_info.filename,
            "normalized_path": "ComicInfo.xml",
        }
        return inspection
    except Exception as exc:
        temporary.unlink(missing_ok=True)
        if isinstance(exc, CBZWriteError):
            raise
        raise CBZWriteError(f"Unable to repair duplicate ComicInfo.xml entries safely: {exc}") from exc


def validate_cbz_integrity(
    archive_path: str | Path,
    *,
    expected_pages: list[str] | None = None,
    verify_crc: bool = True,
) -> dict[str, object]:
    """Validate CBZ structure, optionally scanning every member to verify CRCs."""
    path = Path(archive_path)
    try:
        if verify_crc:
            with zipfile.ZipFile(path, "r") as archive:
                bad_member = archive.testzip()
                if bad_member is not None:
                    raise CBZWriteError(f"Archive failed CRC validation: {bad_member}")
        with path.open("rb") as stream:
            inspection = inspect_cbz(stream, path.name)
        if expected_pages is not None and inspection.get("pages") != expected_pages:
            raise CBZWriteError("Installed archive page names or reading order do not match the source")
        return inspection
    except CBZWriteError:
        raise
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError,
            ArchiveInspectionError, UnsafeArchiveError) as exc:
        raise CBZWriteError(f"Archive integrity validation failed: {exc}") from exc
