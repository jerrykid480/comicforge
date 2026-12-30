"""Inspection and safe repair of comics in the configured mapped folder."""

from __future__ import annotations

import logging
import stat
import time
import uuid
from typing import Any

from archive_manager.services.application_errors import ApplicationError
from archive_manager.services.app_settings import settings_store
from archive_manager.services.archive_inspector import ArchiveInspectionError, inspect_cbr, inspect_cbz
from archive_manager.services.cbz_writer import CBZWriteError, repair_cbz_multiple_comicinfo
from archive_manager.services.legacy_metadata import LegacyMetadataError, migrate_cbz_legacy_metadata
from archive_manager.services.mapped_paths import safe_mapped_path
from archive_manager.services.metadata_save import archive_write_lock
from archive_manager.services.file_fingerprint import file_fingerprint

logger = logging.getLogger(__name__)
COMIC_EXTENSIONS = {".cbz", ".cbr"}


def inspect_mapped_comics(paths: list[str]) -> dict[str, Any]:
    """Inspect selected files directly from the mapped folder without uploading them."""
    request_id = uuid.uuid4().hex[:12]
    started_at = time.monotonic()
    total = len(paths)
    logger.info(
        "Mapped comic inspection started: request_id=%s total=%d",
        request_id,
        total,
    )
    results = []
    for index, relative_path in enumerate(paths, start=1):
        comic_started_at = time.monotonic()
        logger.info(
            "Mapped comic inspection item started: request_id=%s item=%d/%d path=%s",
            request_id,
            index,
            total,
            relative_path,
        )
        try:
            comic_path = safe_mapped_path(relative_path)
            if not comic_path.is_file() or comic_path.suffix.casefold() not in COMIC_EXTENSIONS:
                raise ApplicationError(status_code=400, detail="Select a CBZ or CBR file")
            if not stat.S_ISREG(comic_path.stat().st_mode):
                raise ApplicationError(status_code=400, detail="Selected comic is not a regular file")
            migration = None
            repair_types: list[str] = []
            repairs_applied: list[str] = []
            if comic_path.suffix.casefold() == ".cbz":
                auto_repair = bool(settings_store.read()[0].get("auto_repair", False))
                try:
                    with archive_write_lock():
                        preview = migrate_cbz_legacy_metadata(comic_path, dry_run=True)
                        if preview.get("duplicate_comicinfo"):
                            repair_types.append("duplicate_comicinfo")
                        if preview.get("needs_repair"):
                            repair_types.append("legacy_metadata")
                        if auto_repair:
                            if preview.get("duplicate_comicinfo"):
                                duplicate_result = repair_cbz_multiple_comicinfo(comic_path)
                                repairs_applied.append("duplicate_comicinfo")
                            migration = migrate_cbz_legacy_metadata(comic_path)
                            if migration.get("migrated"):
                                repairs_applied.append("legacy_metadata")
                        else:
                            migration = preview
                except LegacyMetadataError as migration_error:
                    migration = {"migrated": False, "error": str(migration_error)}
            inspector = inspect_cbz if comic_path.suffix.casefold() == ".cbz" else inspect_cbr
            inspection_fingerprint = file_fingerprint(comic_path)
            with comic_path.open("rb") as stream:
                result = inspector(
                    stream,
                    comic_path.name,
                    **({"allow_duplicate_comicinfo": True} if comic_path.suffix.casefold() == ".cbz" else {}),
                )
            if file_fingerprint(comic_path) != inspection_fingerprint:
                raise ApplicationError(
                    status_code=409,
                    detail="The comic changed during inspection. Reopen it to inspect the current archive.",
                )
            result["file_fingerprint"] = inspection_fingerprint
            if migration is not None and migration.get("migrated"):
                result["legacy_metadata_migration"] = migration
            elif migration is not None and migration.get("needs_repair"):
                result["legacy_metadata_preview"] = migration
                result["metadata"] = migration.get("metadata") or result.get("metadata")
                result["metadata_source"] = "Legacy embedded metadata (not migrated)"
                result["metadata_schema_valid"] = None
            if repair_types and not auto_repair:
                result["repair_required"] = True
                result["repair_types"] = repair_types
            if repairs_applied:
                result["repairs_applied"] = repairs_applied
                result["repair_methods"] = [
                    {
                        "type": repair_type,
                        "method": (
                            "CBZ copy-and-patch"
                            if repair_type == "duplicate_comicinfo"
                            else "Streamed ZIP rebuild"
                        ),
                        "priority": "Preferred",
                    }
                    for repair_type in repairs_applied
                ]
                if "duplicate_comicinfo" in repairs_applied:
                    result["comicinfo_repair"] = duplicate_result.get("comicinfo_repair")
            result["path"] = relative_path
            result["file_size_bytes"] = comic_path.stat().st_size
            results.append({"path": relative_path, "ok": True, "inspection": result})
            logger.info(
                "Mapped comic inspection item completed: request_id=%s item=%d/%d path=%s outcome=success elapsed_seconds=%.3f",
                request_id,
                index,
                total,
                relative_path,
                time.monotonic() - comic_started_at,
            )
        except (ApplicationError, ArchiveInspectionError, CBZWriteError, OSError) as exc:
            detail = exc.detail if isinstance(exc, ApplicationError) else str(exc)
            results.append({"path": relative_path, "ok": False, "error": detail})
            logger.warning(
                "Mapped comic inspection item completed: request_id=%s item=%d/%d path=%s outcome=failure elapsed_seconds=%.3f error=%s",
                request_id,
                index,
                total,
                relative_path,
                time.monotonic() - comic_started_at,
                detail,
            )
        except Exception:
            logger.exception(
                "Unexpected error inspecting mapped comic: request_id=%s item=%d/%d path=%s",
                request_id,
                index,
                total,
                relative_path,
            )
            results.append({
                "path": relative_path,
                "ok": False,
                "error": "Unexpected inspection error. Check the server logs for details.",
            })
            logger.error(
                "Mapped comic inspection item completed: request_id=%s item=%d/%d path=%s outcome=failure elapsed_seconds=%.3f error=unexpected",
                request_id,
                index,
                total,
                relative_path,
                time.monotonic() - comic_started_at,
            )
    succeeded = sum(1 for result in results if result["ok"])
    logger.info(
        "Mapped comic inspection finished: request_id=%s total=%d succeeded=%d failed=%d elapsed_seconds=%.3f",
        request_id,
        total,
        succeeded,
        total - succeeded,
        time.monotonic() - started_at,
    )
    return {"results": results}
