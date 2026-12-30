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

import rarfile

from archive_manager.services.application_errors import ApplicationError

from archive_manager.services.archive_transaction import ArchiveInstallError, install_staged_archive
from archive_manager.services.cbz_writer import (
    CBZWriteError,
    stage_cbz_metadata_update,
    stage_cbr_as_cbz_metadata_update,
    stage_cbz_cover_replacement,
    validate_cbz_integrity,
    stage_cbz_without_comicinfo,
    stage_cbr_without_comicinfo,
)
from archive_manager.services.archive_entries import comicinfo_entries
from archive_manager.services.comicvine_notes import extract_comicvine_volume_ids
from archive_manager.services.identification_history import record_confirmation
from archive_manager.services.archive_inspector import inspect_cbz
from archive_manager.services.comicinfo_xml import (
    MAX_COMICINFO_BYTES,
    normalize_comicinfo_metadata,
    read_comicinfo_xml,
)
from archive_manager.services.metadata_contract import FIELD_TAGS
from archive_manager.services.mapped_paths import configured_root, safe_mapped_path
from archive_manager.services.file_fingerprint import file_fingerprint

_ARCHIVE_WRITE_LOCK = threading.RLock()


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
            matches = comicinfo_entries(archive.infolist())
            if len(matches) != 1:
                raise CBZWriteError("Saved archive must contain exactly one ComicInfo.xml file")
            info = matches[0]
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

    try:
        expected_values = normalize_comicinfo_metadata(updates, validate=True)
    except ValueError as exc:
        raise CBZWriteError(f"Unable to normalize expected ComicInfo metadata: {exc}") from exc

    for field, expected in expected_values.items():
        actual_value = actual.get(field)
        if expected is None or (isinstance(expected, str) and not expected.strip()):
            if actual_value not in (None, ""):
                raise CBZWriteError(f"Saved ComicInfo.xml did not clear the {field} field")
            continue
        if isinstance(expected, list):
            if field == "pages" and not expected and actual_value is None:
                continue
            if actual_value != expected:
                raise CBZWriteError(f"Saved ComicInfo.xml does not contain the expected {field} value")
            continue
        if actual_value != expected:
            raise CBZWriteError(f"Saved ComicInfo.xml does not contain the expected {field} value")


def _archive_has_comicinfo(path: Path) -> bool:
    """Check archive directory records without opening any ComicInfo.xml payload."""
    try:
        if path.suffix.casefold() == ".cbz":
            with zipfile.ZipFile(path, "r") as archive:
                return bool(comicinfo_entries(archive.infolist()))
        with rarfile.RarFile(path, mode="r", errors="strict") as archive:
            return bool(comicinfo_entries(archive.infolist()))
    except Exception as exc:
        raise ApplicationError(status_code=422, detail=f"Unable to read comic archive entries: {exc}") from exc


@contextmanager
def archive_write_lock():
    """Serialize archive mutations across manual actions and background jobs."""
    with _ARCHIVE_WRITE_LOCK:
        yield


def _save_comic_metadata(relative_path: str, updates: dict[str, object | None], series_year: str | None = None, progress_callback: Callable[[int, int], None] | None = None, replace_cover: bool = False, replacement_cover: bytes | None = None, cover_entry: str | None = None) -> dict[str, Any]:
    """Safely stage, validate, and install metadata for one mapped comic."""
    comic_path = safe_mapped_path(relative_path)
    if not comic_path.is_file() or comic_path.suffix.casefold() not in {".cbz", ".cbr"}:
        raise ApplicationError(status_code=400, detail="Select a CBZ or CBR file")
    if not stat.S_ISREG(comic_path.stat().st_mode):
        raise ApplicationError(status_code=400, detail="Selected comic is not a regular file")

    converting_cbr = comic_path.suffix.casefold() == ".cbr"
    destination_path = comic_path.with_suffix(".cbz") if converting_cbr else comic_path
    if converting_cbr and destination_path.exists():
        raise ApplicationError(
            status_code=409,
            detail="A CBZ with this filename already exists. Rename or move it before converting this CBR.",
        )
    # Only inspect archive directory records here. Metadata values must arrive
    # from the already-loaded editor state, never from the source ComicInfo.xml.
    had_comicinfo_xml = _archive_has_comicinfo(comic_path)
    required_fields = set(FIELD_TAGS) | {"pages"}
    missing_fields = sorted(required_fields.difference(updates))
    if missing_fields:
        raise ApplicationError(
            status_code=422,
            detail="Complete editor metadata is required. Missing fields: " + ", ".join(missing_fields),
        )
    if replace_cover and (not replacement_cover or not cover_entry):
        raise ApplicationError(status_code=422, detail="A valid replacement image and selected cover entry are required.")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".archive-manager-update-", suffix=".cbz", dir=comic_path.parent,
    )
    os.close(descriptor)
    staged_path = Path(temporary_name)
    staged_path.unlink()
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
                    cover_entry or "", replacement_cover or b"",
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
                    cover_entry or "", replacement_cover or b"",
                    progress_callback=progress_callback,
                    updates=updates,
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
        if converting_cbr:
            try:
                os.link(staged_path, destination_path)
            except FileExistsError as exc:
                raise ApplicationError(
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
            def validate_installed(path: Path) -> dict[str, Any]:
                installed_inspection = validate_cbz_integrity(path, verify_crc=False)
                _verify_embedded_metadata(path, installed_inspection, updates)
                return installed_inspection

            inspection = install_staged_archive(
                staged_path, comic_path, validator=validate_installed,
            )
            assert inspection is not None
            saved_path = comic_path
        relative_saved_path = saved_path.relative_to(configured_root()).as_posix()
        inspection["path"] = relative_saved_path
        inspection["file_size_bytes"] = staged_size
        # This is the verified post-save archive identity used by the existing
        # ComicRecord after it is rebased from the newly written XML.
        inspection["file_fingerprint"] = file_fingerprint(saved_path)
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
    except ApplicationError:
        staged_path.unlink(missing_ok=True)
        if installed_conversion_path:
            destination_path.unlink(missing_ok=True)
        raise
    except CBZWriteError as exc:
        staged_path.unlink(missing_ok=True)
        if installed_conversion_path:
            destination_path.unlink(missing_ok=True)
        raise ApplicationError(status_code=422, detail=str(exc)) from exc
    except ArchiveInstallError as exc:
        staged_path.unlink(missing_ok=True)
        raise ApplicationError(status_code=500, detail=str(exc)) from exc
    except OSError as exc:
        staged_path.unlink(missing_ok=True)
        if installed_conversion_path:
            destination_path.unlink(missing_ok=True)
        raise ApplicationError(status_code=500, detail="Unable to safely save or convert the comic archive") from exc
    except Exception:
        staged_path.unlink(missing_ok=True)
        if installed_conversion_path:
            destination_path.unlink(missing_ok=True)
        raise


def _delete_comicinfo(
    relative_path: str,
    progress_callback: Callable[[int, int], None] | None = None,
) -> dict[str, Any]:
    """Remove ComicInfo.xml transactionally, converting CBR archives to CBZ."""
    comic_path = safe_mapped_path(relative_path)
    if not comic_path.is_file() or comic_path.suffix.casefold() not in {".cbz", ".cbr"}:
        raise ApplicationError(status_code=400, detail="Select a CBZ or CBR file")
    if not stat.S_ISREG(comic_path.stat().st_mode):
        raise ApplicationError(status_code=400, detail="Selected comic is not a regular file")
    converting_cbr = comic_path.suffix.casefold() == ".cbr"
    destination = comic_path.with_suffix(".cbz") if converting_cbr else comic_path
    if converting_cbr and destination.exists():
        raise ApplicationError(status_code=409, detail="A CBZ with this filename already exists. Rename or move it before converting this CBR.")
    descriptor, temp_name = tempfile.mkstemp(prefix=".archive-manager-delete-tags-", suffix=".cbz", dir=comic_path.parent)
    os.close(descriptor)
    staged = Path(temp_name)
    staged.unlink()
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
            def validate_installed(path: Path) -> dict[str, Any]:
                installed_inspection = validate_cbz_integrity(path, verify_crc=False)
                if installed_inspection.get("metadata_source") == "ComicInfo.xml":
                    raise CBZWriteError("ComicInfo.xml remains in the updated archive")
                return installed_inspection

            inspection = install_staged_archive(
                staged, comic_path, validator=validate_installed,
            )
            assert inspection is not None
            saved_path = comic_path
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
    except ApplicationError:
        staged.unlink(missing_ok=True)
        if installed:
            destination.unlink(missing_ok=True)
        raise
    except ArchiveInstallError as exc:
        staged.unlink(missing_ok=True)
        raise ApplicationError(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        staged.unlink(missing_ok=True)
        if installed:
            destination.unlink(missing_ok=True)
        if isinstance(exc, CBZWriteError):
            raise ApplicationError(status_code=422, detail=str(exc)) from exc
        if isinstance(exc, OSError):
            raise ApplicationError(status_code=500, detail="Unable to safely delete ComicInfo.xml from the comic archive") from exc
        raise




def save_comic_metadata(
    relative_path: str,
    updates: dict[str, object | None],
    series_year: str | None = None,
    progress_callback: Callable[[int, int], None] | None = None,
    replace_cover: bool = False,
    replacement_cover: bytes | None = None,
    cover_entry: str | None = None,
) -> dict[str, Any]:
    with archive_write_lock():
        return _save_comic_metadata(
            relative_path, updates, series_year, progress_callback,
            replace_cover=replace_cover, replacement_cover=replacement_cover,
            cover_entry=cover_entry,
        )


def delete_comicinfo(
    relative_path: str,
    progress_callback: Callable[[int, int], None] | None = None,
) -> dict[str, Any]:
    with archive_write_lock():
        return _delete_comicinfo(relative_path, progress_callback)
