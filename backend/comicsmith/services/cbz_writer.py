"""Staged CBZ ComicInfo updates without extracting comic pages to disk.

CBR/RAR writing is intentionally not implemented here. Python's common RAR
libraries are read-oriented, and ComicSmith must not fake CBR support by
renaming or silently converting archives.
"""
from __future__ import annotations

import copy
import os
import shutil
import tempfile
import zipfile
from pathlib import Path

from comicsmith.services.archive_safety import UnsafeArchiveError, validate_archive_entries
from comicsmith.services.archive_inspector import ArchiveInspectionError, inspect_cbz
from comicsmith.services.comicinfo_xml import (
    ComicInfoXmlError,
    MAX_COMICINFO_BYTES,
    update_comicinfo_xml,
)


class CBZWriteError(RuntimeError):
    """Raised when a staged CBZ metadata update cannot be completed safely."""


def stage_cbz_metadata_update(
    source_path: str | Path,
    staged_path: str | Path,
    updates: dict[str, object | None],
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
        prefix=".comicsmith-stage-",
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

                if not replaced:
                    new_info = zipfile.ZipInfo("ComicInfo.xml")
                    new_info.compress_type = zipfile.ZIP_DEFLATED
                    output.writestr(new_info, updated_xml)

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
