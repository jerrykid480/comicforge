"""Staged CBZ metadata updates and safe CBR-to-CBZ conversion."""

from __future__ import annotations

import copy
import os
import shutil
import tempfile
import zipfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath

import rarfile

from archive_manager.services.archive_safety import UnsafeArchiveError, validate_archive_entries
from archive_manager.services.archive_inspector import ArchiveInspectionError, inspect_cbz, inspect_cbr
from archive_manager.services.comicinfo_xml import (
    ComicInfoXmlError,
    MAX_COMICINFO_BYTES,
    update_comicinfo_xml,
)


class CBZWriteError(RuntimeError):
    """Raised when a staged comic archive update cannot be completed safely."""


def stage_cbr_as_cbz_metadata_update(
    source_path: str | Path,
    staged_path: str | Path,
    updates: dict[str, object | None],
    progress_callback: Callable[[int, int], None] | None = None,
) -> Path:
    """Convert a CBR to a staged CBZ, update ComicInfo, and leave the CBR untouched.

    Comic page and attachment bytes are copied unchanged and stored without
    recompression. The caller is responsible for atomically installing the
    staged CBZ and deleting the source only after installation succeeds.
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
            replaced = False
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
                        output.writestr(zip_info, updated_xml)
                        replaced = True
                    else:
                        with original.open(info, mode="r") as source_member:
                            with output.open(zip_info, "w") as target_member:
                                shutil.copyfileobj(source_member, target_member, length=1024 * 1024)
                    progress_completed += 1
                    if progress_callback:
                        progress_callback(progress_completed, progress_total)
                if not replaced:
                    metadata_info = zipfile.ZipInfo("ComicInfo.xml")
                    metadata_info.compress_type = zipfile.ZIP_STORED
                    output.writestr(metadata_info, updated_xml)
                    progress_completed += 1
                    if progress_callback:
                        progress_callback(progress_completed, progress_total)

        with zipfile.ZipFile(temporary, "r") as validation:
            bad_member = validation.testzip()
            if bad_member is not None:
                raise CBZWriteError(f"Converted archive failed CRC validation: {bad_member}")
        with temporary.open("rb") as stream:
            converted = inspect_cbz(stream, source.stem + ".cbz")
        with source.open("rb") as stream:
            original_inspection = inspect_cbr(stream, source.name)
        if converted.get("metadata") is None:
            raise CBZWriteError("Converted archive does not contain readable ComicInfo metadata")
        if converted.get("page_count") != original_inspection.get("page_count"):
            raise CBZWriteError("Converted archive page count does not match the original CBR")
        if converted.get("pages") != original_inspection.get("pages"):
            raise CBZWriteError("Converted archive page names or reading order do not match the original CBR")
        os.replace(temporary, staged)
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
    """Create a fully validated staged CBZ, leaving source_path untouched."""
    source = Path(source_path).resolve(strict=True)
    staged = Path(staged_path).resolve()
    if source.suffix.casefold() != ".cbz":
        raise CBZWriteError("Metadata writing is currently supported for CBZ files only")
    if not source.is_file():
        raise CBZWriteError("Source comic must be a regular file")
    if source == staged:
        raise CBZWriteError("Staged archive path must differ from the source")
    if staged.exists():
        raise CBZWriteError("Staged archive path already exists")
    if not staged.parent.is_dir():
        raise CBZWriteError("Staged archive directory does not exist")
    if not updates:
        raise CBZWriteError("At least one metadata field must be supplied")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".archive-manager-stage-",
        suffix=".cbz",
        dir=staged.parent,
    )
    os.close(descriptor)
    temporary = Path(temporary_name)

    try:
        with zipfile.ZipFile(source, "r") as original:
            entries = original.infolist()
            validate_archive_entries(entries)
            metadata_entries = [
                info for info in entries
                if Path(info.filename.replace("\\", "/")).name.casefold() == "comicinfo.xml"
                and not info.is_dir()
            ]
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
            replaced = False
            progress_total = len(entries) + (0 if metadata_entries else 1)
            progress_completed = 0

            with zipfile.ZipFile(temporary, "w", allowZip64=True) as output:
                output.comment = original.comment
                for info in entries:
                    if info.is_dir():
                        output.writestr(copy.copy(info), b"")
                    elif metadata_entries and info is metadata_entries[0]:
                        output.writestr(copy.copy(info), updated_xml)
                        replaced = True
                    else:
                        with original.open(info, "r") as source_member:
                            with output.open(copy.copy(info), "w") as target_member:
                                shutil.copyfileobj(source_member, target_member, length=1024 * 1024)
                    progress_completed += 1
                    if progress_callback:
                        progress_callback(progress_completed, progress_total)

                if not replaced:
                    new_info = zipfile.ZipInfo("ComicInfo.xml")
                    new_info.compress_type = zipfile.ZIP_DEFLATED
                    output.writestr(new_info, updated_xml)
                    progress_completed += 1
                    if progress_callback:
                        progress_callback(progress_completed, progress_total)

        # Validate the complete staged archive, including every member CRC.
        with zipfile.ZipFile(temporary, "r") as validation:
            bad_member = validation.testzip()
            if bad_member is not None:
                raise CBZWriteError(f"Staged archive failed CRC validation: {bad_member}")

        with temporary.open("rb") as stream:
            inspected = inspect_cbz(stream, source.name)
        if inspected.get("metadata") is None:
            raise CBZWriteError("Staged archive does not contain readable ComicInfo metadata")

        os.replace(temporary, staged)
        return staged
    except (
        zipfile.BadZipFile,
        OSError,
        RuntimeError,
        NotImplementedError,
        UnsafeArchiveError,
        ArchiveInspectionError,
        ComicInfoXmlError,
    ) as exc:
        temporary.unlink(missing_ok=True)
        if isinstance(exc, CBZWriteError):
            raise
        raise CBZWriteError(f"Unable to stage CBZ metadata update: {exc}") from exc
    except Exception as exc:
        temporary.unlink(missing_ok=True)
        if isinstance(exc, CBZWriteError):
            raise
        raise CBZWriteError(f"Unable to stage CBZ metadata update: {exc}") from exc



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
    """Stage a CBZ copy with every ComicInfo.xml entry removed."""
    source, staged = Path(source_path).resolve(strict=True), Path(staged_path).resolve()
    if source.suffix.casefold() != ".cbz" or not source.is_file() or source == staged or staged.exists():
        raise CBZWriteError("Source or staged CBZ path is invalid")
    descriptor, temporary_name = tempfile.mkstemp(prefix=".archive-manager-delete-tags-", suffix=".cbz", dir=staged.parent)
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with zipfile.ZipFile(source, "r") as original:
            entries = original.infolist()
            validate_archive_entries(entries)
            metadata_entries = [i for i in entries if not i.is_dir() and PurePosixPath(i.filename.replace("\\", "/")).name.casefold() == "comicinfo.xml"]
            if not metadata_entries:
                raise CBZWriteError("This archive does not contain ComicInfo.xml")
            progress_total = sum(
                max(0, int(info.file_size)) for info in entries
                if not info.is_dir() and info not in metadata_entries
            )
            progress_completed = 0
            if progress_callback:
                progress_callback(0, progress_total)
            with zipfile.ZipFile(temporary, "w", allowZip64=True) as output:
                output.comment = original.comment
                for info in entries:
                    if info in metadata_entries:
                        continue
                    if info.is_dir():
                        output.writestr(copy.copy(info), b"")
                    else:
                        with original.open(info, "r") as src, output.open(copy.copy(info), "w") as dst:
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
    XML is written once as root-level ComicInfo.xml. The original archive is
    untouched unless the rebuilt archive passes CRC and metadata validation.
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

            with zipfile.ZipFile(temporary, "w", allowZip64=True) as output:
                output.comment = original.comment
                for index, info in enumerate(entries):
                    if any(index == metadata_index for metadata_index, _ in metadata):
                        continue
                    if info.is_dir():
                        output.writestr(copy.copy(info), b"")
                    else:
                        with original.open(info, "r") as source_member:
                            with output.open(copy.copy(info), "w") as target_member:
                                shutil.copyfileobj(source_member, target_member, length=1024 * 1024)

                normalized_info = copy.copy(newest_info)
                normalized_info.filename = "ComicInfo.xml"
                normalized_info.orig_filename = "ComicInfo.xml"
                output.writestr(normalized_info, newest_xml)

        with zipfile.ZipFile(temporary, "r") as validation:
            bad_member = validation.testzip()
            if bad_member is not None:
                raise CBZWriteError(f"Repaired archive failed CRC validation: {bad_member}")
            normalized_entries = [
                info.filename for info in validation.infolist()
                if not info.is_dir()
                and PurePosixPath(info.filename.replace("\\", "/")).name.casefold() == "comicinfo.xml"
            ]
            if normalized_entries != ["ComicInfo.xml"]:
                raise CBZWriteError("Repaired archive does not contain exactly one root-level ComicInfo.xml")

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
) -> dict[str, object]:
    """Read every CBZ member to verify CRCs, then validate its archive structure.

    This is intentionally run on the installed destination as well as on staged
    output, so the caller only reports success after the final path is readable.
    """
    path = Path(archive_path)
    try:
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
