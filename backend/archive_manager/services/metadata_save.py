"""Transactional metadata writes for mapped comic archives."""

from __future__ import annotations

import os
import stat
import tempfile
import threading
import zipfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable

from fastapi import HTTPException

from archive_manager.services.cbz_writer import (
    CBZWriteError,
    stage_cbz_metadata_update,
    stage_cbr_as_cbz_metadata_update,
    stage_cbz_cover_replacement,
    validate_cbz_integrity,
    stage_cbz_without_comicinfo,
    stage_cbr_without_comicinfo,
)
from archive_manager.services.comicvine_notes import extract_comicvine_volume_ids
from archive_manager.services.identification_history import record_confirmation
from archive_manager.services.archive_inspector import ArchiveInspectionError, inspect_cbz, inspect_cbr
from archive_manager.services.comicinfo_xml import FIELD_TAGS, MAX_COMICINFO_BYTES, read_comicinfo_xml
from archive_manager.services.mapped_paths import configured_root, safe_mapped_path

_ARCHIVE_WRITE_LOCK = threading.RLock()


def _preserve_archive_for_rollback(source: Path) -> Path:
    """Retain the original inode without copying the complete archive."""
    descriptor, rollback_name = tempfile.mkstemp(
        prefix=".archive-manager-rollback-", suffix=source.suffix, dir=source.parent,
    )
    os.close(descriptor)
    rollback = Path(rollback_name)
    rollback.unlink()
    try:
        os.link(source, rollback)
    except OSError:
        # Some mounted filesystems do not support hard links. A same-directory
        # rename is the safe fallback and keeps the original bytes intact.
        os.replace(source, rollback)
    return rollback


def _verify_embedded_metadata(
    archive_path: Path,
    inspection: dict[str, Any],
    updates: dict[str, object | None],
) -> None:
    """Verify saved values against raw embedded XML, never filename fallback."""
    if inspection.get("metadata_source") != "ComicInfo.xml":
        raise CBZWriteError("Saved archive does not contain readable embedded ComicInfo.xml metadata")
    try:
        with zipfile.ZipFile(archive_path, "r") as archive:
            matches = [
                name for name in archive.namelist()
                if name.replace("\\", "/").rsplit("/", 1)[-1].casefold() == "comicinfo.xml"
            ]
            if len(matches) != 1:
                raise CBZWriteError("Saved archive must contain exactly one ComicInfo.xml file")
            info = archive.getinfo(matches[0])
            if info.file_size > MAX_COMICINFO_BYTES:
                raise CBZWriteError("ComicInfo.xml exceeds the 2 MiB safety limit")
            with archive.open(info, "r") as member:
                xml_bytes = member.read(MAX_COMICINFO_BYTES + 1)
        if len(xml_bytes) > MAX_COMICINFO_BYTES:
            raise CBZWriteError("ComicInfo.xml exceeds the 2 MiB safety limit")
        actual = read_comicinfo_xml(xml_bytes)
    except CBZWriteError:
        raise
    except Exception as exc:
        raise CBZWriteError(f"Unable to verify embedded ComicInfo.xml: {exc}") from exc

    for field, expected in updates.items():
        if expected is None:
            continue
        actual_value = actual.get(field)
        if isinstance(expected, str) and not expected.strip():
            if actual_value not in (None, ""):
                raise CBZWriteError(f"Saved ComicInfo.xml did not clear the {field} field")
            continue
        if isinstance(expected, list):
            if actual_value != expected:
                raise CBZWriteError(f"Saved ComicInfo.xml does not contain the expected {field} value")
            continue
        if str(actual_value or "").strip() != str(expected).strip():
            raise CBZWriteError(f"Saved ComicInfo.xml does not contain the expected {field} value")


@contextmanager
def archive_write_lock():
    """Serialize archive mutations across manual actions and background jobs."""
    with _ARCHIVE_WRITE_LOCK:
        yield


def _save_comic_metadata(relative_path: str, updates: dict[str, object | None], series_year: str | None = None, progress_callback: Callable[[int, int], None] | None = None, replace_cover: bool = False, replacement_cover: bytes | None = None) -> dict[str, Any]:
    """Safely stage, validate, and install metadata for one mapped comic."""
    comic_path = safe_mapped_path(relative_path)
    if not comic_path.is_file() or comic_path.suffix.casefold() not in {".cbz", ".cbr"}:
        raise HTTPException(status_code=400, detail="Select a CBZ or CBR file")
    if not stat.S_ISREG(comic_path.stat().st_mode):
        raise HTTPException(status_code=400, detail="Selected comic is not a regular file")

    converting_cbr = comic_path.suffix.casefold() == ".cbr"
    destination_path = comic_path.with_suffix(".cbz") if converting_cbr else comic_path
    if converting_cbr and destination_path.exists():
        raise HTTPException(
            status_code=409,
            detail="A CBZ with this filename already exists. Rename or move it before converting this CBR.",
        )
    # Read the current archive metadata before staging. Filename-derived values
    # are useful defaults when XML is absent or incomplete, while explicit
    # editor updates always take precedence over those defaults.
    try:
        with comic_path.open("rb") as source_stream:
            source_inspection = (
                inspect_cbr(source_stream, comic_path.name)
                if converting_cbr else inspect_cbz(source_stream, comic_path.name)
            )
    except ArchiveInspectionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    had_comicinfo_xml = source_inspection.get("metadata_source") == "ComicInfo.xml"
    if replace_cover and (not replacement_cover or not source_inspection.get("cover_entry")):
        raise HTTPException(status_code=422, detail="A valid replacement image and identifiable existing cover are required.")
    complete_updates: dict[str, object | None] = {}
    for field, value in (source_inspection.get("metadata") or {}).items():
        if (
            (field in FIELD_TAGS or field == "pages")
            and value is not None
            and not (isinstance(value, str) and not value.strip())
        ):
            complete_updates[field] = value
    for field, value in updates.items():
        if value is not None:
            complete_updates[field] = value
    if not complete_updates:
        raise HTTPException(status_code=400, detail="No populated metadata fields are available to save")
    updates = complete_updates

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".archive-manager-update-", suffix=".cbz", dir=comic_path.parent,
    )
    os.close(descriptor)
    staged_path = Path(temporary_name)
    staged_path.unlink()
    rollback_path: Path | None = None
    installed_conversion_path = False
    try:
        original_stat = comic_path.stat()
        if converting_cbr:
            conversion_methods: list[str] = []
            stage_cbr_as_cbz_metadata_update(
                comic_path,
                staged_path,
                updates,
                progress_callback=progress_callback,
                conversion_method_callback=conversion_methods.append,
            )
            write_method = conversion_methods[0] if conversion_methods else "CBR conversion"
            write_priority = "Fallback" if "7-Zip fallback" in write_method else "Preferred"
        else:
            if replace_cover:
                stage_cbz_cover_replacement(
                    comic_path, staged_path,
                    str(source_inspection["cover_entry"]), replacement_cover or b"",
                    progress_callback=progress_callback,
                    updates=updates,
                )
            elif progress_callback:
                stage_cbz_metadata_update(comic_path, staged_path, updates, progress_callback=progress_callback)
            else:
                stage_cbz_metadata_update(comic_path, staged_path, updates)
            write_method = "CBZ copy-and-patch"
            write_priority = "Preferred"
        if replace_cover and converting_cbr:
            cover_stage_descriptor, cover_stage_name = tempfile.mkstemp(
                prefix=".archive-manager-cover-", suffix=".cbz", dir=comic_path.parent,
            )
            os.close(cover_stage_descriptor)
            cover_stage_path = Path(cover_stage_name)
            cover_stage_path.unlink()
            try:
                stage_cbz_cover_replacement(
                    staged_path, cover_stage_path,
                    str(source_inspection["cover_entry"]), replacement_cover or b"",
                    progress_callback=progress_callback,
                )
                os.replace(cover_stage_path, staged_path)
            finally:
                cover_stage_path.unlink(missing_ok=True)
        if replace_cover:
            with staged_path.open("rb") as staged_stream:
                staged_inspection = inspect_cbz(staged_stream, staged_path.name)
            staged_pages = (staged_inspection.get("metadata") or {}).get("pages")
            if isinstance(staged_pages, list):
                updates["pages"] = staged_pages

        os.chmod(staged_path, stat.S_IMODE(original_stat.st_mode))
        if hasattr(os, "chown") and os.geteuid() == 0:
            os.chown(staged_path, original_stat.st_uid, original_stat.st_gid)

        # Validate staged output before installation, then validate the final path
        # after installation. A failed final check must not consume the source CBR
        # or leave a failed CBZ metadata update in place.
        inspection = validate_cbz_integrity(staged_path, verify_crc=converting_cbr)
        _verify_embedded_metadata(staged_path, inspection, updates)

        staged_size = staged_path.stat().st_size
        if not converting_cbr:
            rollback_path = _preserve_archive_for_rollback(comic_path)
        if converting_cbr:
            try:
                os.link(staged_path, destination_path)
            except FileExistsError as exc:
                raise HTTPException(
                    status_code=409,
                    detail="A CBZ with this filename already exists. The original CBR was not changed.",
                ) from exc
            installed_conversion_path = True
            staged_path.unlink()
            saved_path = destination_path
            inspection = validate_cbz_integrity(saved_path)
            _verify_embedded_metadata(saved_path, inspection, updates)
            comic_path.unlink()
            installed_conversion_path = False
        else:
            os.replace(staged_path, comic_path)
            saved_path = comic_path
            try:
                inspection = validate_cbz_integrity(saved_path, verify_crc=False)
                _verify_embedded_metadata(saved_path, inspection, updates)
            except Exception:
                if rollback_path is not None and rollback_path.exists():
                    os.replace(rollback_path, comic_path)
                    rollback_path = None
                raise

        if rollback_path is not None:
            rollback_path.unlink(missing_ok=True)
            rollback_path = None
        relative_saved_path = saved_path.relative_to(configured_root()).as_posix()
        inspection["path"] = relative_saved_path
        inspection["file_size_bytes"] = staged_size
        saved_metadata = inspection.get("metadata") or {}
        saved_notes = str(saved_metadata.get("notes") or "")
        saved_volume_ids = extract_comicvine_volume_ids(saved_notes)
        if saved_volume_ids:
            record_confirmation(
                volume_id=saved_volume_ids[-1],
                series_name=saved_metadata.get("series"),
                publisher=saved_metadata.get("publisher"),
                series_start_year=series_year or saved_metadata.get("series_year"),
            )
        return {
            "path": relative_saved_path,
            "converted_from_cbr": converting_cbr,
            "original_cbr_deleted": converting_cbr,
            "xml_action": "updated" if had_comicinfo_xml else "created",
            "write_method": write_method,
            "write_priority": write_priority,
            "ok": True,
            "cover_replaced": replace_cover,
            "inspection": inspection,
        }
    except HTTPException:
        staged_path.unlink(missing_ok=True)
        if installed_conversion_path:
            destination_path.unlink(missing_ok=True)
        if rollback_path is not None and rollback_path.exists():
            os.replace(rollback_path, comic_path)
            rollback_path = None
        raise
    except CBZWriteError as exc:
        staged_path.unlink(missing_ok=True)
        if installed_conversion_path:
            destination_path.unlink(missing_ok=True)
        if rollback_path is not None and rollback_path.exists():
            os.replace(rollback_path, comic_path)
            rollback_path = None
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except OSError as exc:
        staged_path.unlink(missing_ok=True)
        if installed_conversion_path:
            destination_path.unlink(missing_ok=True)
        if rollback_path is not None and rollback_path.exists():
            os.replace(rollback_path, comic_path)
            rollback_path = None
        raise HTTPException(status_code=500, detail="Unable to safely save or convert the comic archive") from exc
    except Exception:
        staged_path.unlink(missing_ok=True)
        if installed_conversion_path:
            destination_path.unlink(missing_ok=True)
        if rollback_path is not None and rollback_path.exists():
            os.replace(rollback_path, comic_path)
            rollback_path = None
        raise


def _delete_comicinfo(
    relative_path: str,
    progress_callback: Callable[[int, int], None] | None = None,
) -> dict[str, Any]:
    """Remove ComicInfo.xml transactionally, converting CBR archives to CBZ."""
    comic_path = safe_mapped_path(relative_path)
    if not comic_path.is_file() or comic_path.suffix.casefold() not in {".cbz", ".cbr"}:
        raise HTTPException(status_code=400, detail="Select a CBZ or CBR file")
    if not stat.S_ISREG(comic_path.stat().st_mode):
        raise HTTPException(status_code=400, detail="Selected comic is not a regular file")
    converting_cbr = comic_path.suffix.casefold() == ".cbr"
    destination = comic_path.with_suffix(".cbz") if converting_cbr else comic_path
    if converting_cbr and destination.exists():
        raise HTTPException(status_code=409, detail="A CBZ with this filename already exists. Rename or move it before converting this CBR.")
    descriptor, temp_name = tempfile.mkstemp(prefix=".archive-manager-delete-tags-", suffix=".cbz", dir=comic_path.parent)
    os.close(descriptor)
    staged = Path(temp_name)
    staged.unlink()
    backup: Path | None = None
    installed = False
    try:
        original_stat = comic_path.stat()
        if converting_cbr:
            stage_cbr_without_comicinfo(comic_path, staged, progress_callback=progress_callback)
            write_method = "CBR → CBZ (7-Zip direct)"
        else:
            stage_cbz_without_comicinfo(comic_path, staged, progress_callback=progress_callback)
            write_method = "CBZ copy-and-patch"
        os.chmod(staged, stat.S_IMODE(original_stat.st_mode))
        if hasattr(os, "chown") and os.geteuid() == 0:
            os.chown(staged, original_stat.st_uid, original_stat.st_gid)
        inspection = validate_cbz_integrity(staged, verify_crc=converting_cbr)
        if inspection.get("metadata_source") == "ComicInfo.xml":
            raise CBZWriteError("ComicInfo.xml remains in the staged archive")
        if not converting_cbr:
            backup = _preserve_archive_for_rollback(comic_path)
        if converting_cbr:
            os.link(staged, destination)
            installed = True
            staged.unlink()
            inspection = validate_cbz_integrity(destination)
            if inspection.get("metadata_source") == "ComicInfo.xml":
                raise CBZWriteError("ComicInfo.xml remains in the converted archive")
            comic_path.unlink()
            installed = False
            saved_path = destination
        else:
            os.replace(staged, comic_path)
            saved_path = comic_path
            try:
                inspection = validate_cbz_integrity(saved_path, verify_crc=False)
                if inspection.get("metadata_source") == "ComicInfo.xml":
                    raise CBZWriteError("ComicInfo.xml remains in the updated archive")
            except Exception:
                if backup and backup.exists():
                    os.replace(backup, comic_path)
                    backup = None
                raise
        if backup:
            backup.unlink(missing_ok=True)
            backup = None
        saved_relative = saved_path.relative_to(configured_root()).as_posix()
        inspection["path"] = saved_relative
        return {
            "path": saved_relative,
            "converted_from_cbr": converting_cbr,
            "original_cbr_deleted": converting_cbr,
            "xml_action": "deleted",
            "write_method": write_method,
            "write_priority": "Preferred",
            "ok": True,
            "inspection": inspection,
        }
    except HTTPException:
        staged.unlink(missing_ok=True)
        if installed:
            destination.unlink(missing_ok=True)
        if backup and backup.exists():
            os.replace(backup, comic_path)
            backup = None
        raise
    except Exception as exc:
        staged.unlink(missing_ok=True)
        if installed:
            destination.unlink(missing_ok=True)
        if backup and backup.exists():
            os.replace(backup, comic_path)
            backup = None
        if isinstance(exc, CBZWriteError):
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if isinstance(exc, OSError):
            raise HTTPException(status_code=500, detail="Unable to safely delete ComicInfo.xml from the comic archive") from exc
        raise




def save_comic_metadata(
    relative_path: str,
    updates: dict[str, object | None],
    series_year: str | None = None,
    progress_callback: Callable[[int, int], None] | None = None,
    replace_cover: bool = False,
    replacement_cover: bytes | None = None,
) -> dict[str, Any]:
    with archive_write_lock():
        return _save_comic_metadata(
            relative_path, updates, series_year, progress_callback,
            replace_cover=replace_cover, replacement_cover=replacement_cover,
        )


def delete_comicinfo(
    relative_path: str,
    progress_callback: Callable[[int, int], None] | None = None,
) -> dict[str, Any]:
    with archive_write_lock():
        return _delete_comicinfo(relative_path, progress_callback)
