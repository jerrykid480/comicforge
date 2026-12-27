"""Mapped-folder browsing, inspection, and safe metadata updates."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import stat
from pathlib import Path, PurePosixPath
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response, StreamingResponse
from archive_manager.api.settings import settings_store
from pydantic import BaseModel, Field

from archive_manager.services.archive_inspector import ArchiveInspectionError, extract_cover_preview, extract_cover_lightbox, inspect_cbr, inspect_cbz
from archive_manager.services.discovery_store import DiscoveryStore
from archive_manager.api.cache import cache_store
from archive_manager.api.progress import stream_with_progress
from archive_manager.services.series_grouping import group_inspected_comics
from archive_manager.services.mapped_paths import configured_root, safe_mapped_path
from archive_manager.services.metadata_save import delete_comicinfo, save_comic_metadata, archive_write_lock
from archive_manager.services.metadata_comparison import compare_metadata
from archive_manager.services.metadata_contract import metadata_field_contract
from archive_manager.services.cbz_writer import CBZWriteError, repair_cbz_multiple_comicinfo
from archive_manager.api.limits import MAX_BULK_COMIC_ITEMS
from archive_manager.services.legacy_metadata import LegacyMetadataError, migrate_cbz_legacy_metadata
from archive_manager.services.move_history import get_move_destinations, record_move_destinations, normalize_move_series

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["comics"])
COMIC_EXTENSIONS = {".cbz", ".cbr"}
MAX_DIRECTORY_ITEMS = 1000
class InspectMappedRequest(BaseModel):
    paths: list[str] = Field(min_length=1, max_length=MAX_BULK_COMIC_ITEMS)


class InspectFolderRequest(BaseModel):
    path: str = "."
    recursive: bool = False


class DeleteTagsRequest(BaseModel):
    path: str = Field(min_length=1)


class SaveMetadataRequest(BaseModel):
    path: str = Field(min_length=1)
    updates: dict[str, object | None] = Field(min_length=1)
    series_year: str | None = Field(default=None, max_length=8)


class MetadataComparisonRequest(BaseModel):
    baseline: dict[str, Any] = Field(default_factory=dict)
    updates: dict[str, Any] = Field(default_factory=dict)
    filename_derived_fields: list[str] = Field(default_factory=list, max_length=100)


class RenameFilesRequest(BaseModel):
    paths: list[str] = Field(min_length=1, max_length=MAX_BULK_COMIC_ITEMS)
    format: str = Field(min_length=1, max_length=240)
    issue_padding: int = Field(default=3, ge=0, le=5)
    volume_padding: int = Field(default=2, ge=0, le=5)
    filename_overrides: dict[str, str] = Field(default_factory=dict, max_length=MAX_BULK_COMIC_ITEMS)


class RenameExampleRequest(BaseModel):
    format: str = Field(min_length=1, max_length=240)
    issue_padding: int = Field(default=3, ge=0, le=5)
    volume_padding: int = Field(default=2, ge=0, le=5)


class MoveFilesRequest(BaseModel):
    paths: list[str] = Field(min_length=1, max_length=MAX_BULK_COMIC_ITEMS)
    destinations: dict[str, str] = Field(default_factory=dict)


RENAME_FIELDS = {"series", "year", "volume", "issue", "title", "publisher"}
_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/|?*]')


@router.get("/comics/metadata-fields")
def get_metadata_fields() -> dict[str, Any]:
    """Return the canonical ComicForge metadata field contract."""
    return metadata_field_contract()


@router.post("/comics/metadata-comparison")
def compare_comic_metadata(request: MetadataComparisonRequest) -> dict[str, Any]:
    """Return backend-authoritative metadata differences without touching the archive."""
    return compare_metadata(
        request.baseline,
        request.updates,
        set(request.filename_derived_fields),
    )


@router.get("/files")
def browse_mapped_files(
    path: str = Query(default="."),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=200, ge=1, le=MAX_DIRECTORY_ITEMS),
    session_id: str | None = Query(default=None, min_length=1, max_length=64),
) -> dict[str, Any]:
    """List a stable, disk-backed page of folders and CBZ/CBR files."""
    directory = safe_mapped_path(path)
    if not directory.is_dir():
        raise HTTPException(status_code=400, detail="Selected path is not a directory")
    store = DiscoveryStore()
    if session_id:
        try:
            total, page = store.get_browse_page(session_id, path, offset, limit)
        except KeyError as exc:
            raise HTTPException(status_code=410, detail="This browse session expired. Refresh the folder listing.") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        def directory_entries():
            try:
                with os.scandir(directory) as iterator:
                    for entry in iterator:
                        if entry.name.startswith(".") or entry.is_symlink():
                            continue
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                yield {"name": entry.name, "path": (Path(path) / entry.name).as_posix(), "kind": "directory"}
                            elif entry.is_file(follow_symlinks=False) and Path(entry.name).suffix.casefold() in COMIC_EXTENSIONS:
                                info = entry.stat(follow_symlinks=False)
                                yield {"name": entry.name, "path": (Path(path) / entry.name).as_posix(), "kind": "file", "size_bytes": info.st_size}
                        except OSError:
                            continue
            except OSError as exc:
                raise HTTPException(status_code=403, detail="Unable to read this mapped directory") from exc
        session_id = store.create_browse_snapshot(path, directory_entries())
        total, page = store.get_browse_page(session_id, path, offset, limit)
    return {
        "path": "." if path in {"", "."} else path,
        "parent": str(PurePosixPath(path).parent) if path not in {"", "."} else None,
        "session_id": session_id,
        "entries": page,
        "offset": offset,
        "limit": limit,
        "total": total,
        "has_more": offset + len(page) < total,
        "truncated": offset + len(page) < total,
    }


@router.get("/comics/discover-folder")
def discover_mapped_folder(
    path: str = Query(default="."),
    recursive: bool = Query(default=False),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=1000),
    session_id: str | None = Query(default=None, min_length=1, max_length=64),
) -> dict[str, Any]:
    """Return a stable, disk-backed page of comic paths without inspecting archives."""
    directory = safe_mapped_path(path)
    if not directory.is_dir():
        raise HTTPException(status_code=400, detail="Selected path is not a directory")
    store = DiscoveryStore()
    if session_id:
        try:
            total, page = store.get_page(session_id, path, recursive, offset, limit)
        except KeyError as exc:
            raise HTTPException(status_code=410, detail="This discovery session expired. Start folder discovery again.") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        root = configured_root()
        def discovered_paths():
            if recursive:
                for current, directories, filenames in os.walk(directory, topdown=True, followlinks=False):
                    current_path = Path(current)
                    directories[:] = sorted([name for name in directories if not name.startswith(".") and not (current_path / name).is_symlink()], key=str.casefold)
                    for filename in filenames:
                        candidate = current_path / filename
                        if filename.startswith(".") or candidate.is_symlink() or candidate.suffix.casefold() not in COMIC_EXTENSIONS:
                            continue
                        try:
                            if candidate.is_file():
                                yield candidate.resolve(strict=True).relative_to(root).as_posix()
                        except (OSError, ValueError):
                            continue
            else:
                try:
                    with os.scandir(directory) as entries:
                        for entry in entries:
                            if entry.name.startswith(".") or entry.is_symlink():
                                continue
                            if entry.is_file(follow_symlinks=False) and Path(entry.name).suffix.casefold() in COMIC_EXTENSIONS:
                                yield (Path(path) / entry.name).as_posix()
                except OSError as exc:
                    raise HTTPException(status_code=403, detail="Unable to read this mapped directory") from exc
        session_id = store.create_snapshot(path, recursive, discovered_paths())
        total, page = store.get_page(session_id, path, recursive, offset, limit)
    return {"path": "." if path in {"", "."} else path, "recursive": recursive, "session_id": session_id, "offset": offset, "limit": limit, "total": total, "paths": page, "has_more": offset + len(page) < total}

@router.post("/comics/inspect-mapped")
def inspect_mapped_comics(request: InspectMappedRequest) -> dict[str, Any]:
    """Inspect selected files directly from the mapped folder without uploading them."""
    results = []
    for relative_path in request.paths:
        try:
            comic_path = safe_mapped_path(relative_path)
            if not comic_path.is_file() or comic_path.suffix.casefold() not in COMIC_EXTENSIONS:
                raise HTTPException(status_code=400, detail="Select a CBZ or CBR file")
            if not stat.S_ISREG(comic_path.stat().st_mode):
                raise HTTPException(status_code=400, detail="Selected comic is not a regular file")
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
            with comic_path.open("rb") as stream:
                result = inspector(
                    stream,
                    comic_path.name,
                    **({"allow_duplicate_comicinfo": True} if comic_path.suffix.casefold() == ".cbz" else {}),
                )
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
        except (HTTPException, ArchiveInspectionError, CBZWriteError, OSError) as exc:
            detail = exc.detail if isinstance(exc, HTTPException) else str(exc)
            results.append({"path": relative_path, "ok": False, "error": detail})
        except Exception:
            logger.exception("Unexpected error inspecting mapped comic %s", relative_path)
            results.append({
                "path": relative_path,
                "ok": False,
                "error": "Unexpected inspection error. Check the server logs for details.",
            })
    return {"results": results}

@router.post("/comics/inspect-folder")
def inspect_mapped_folder(request: InspectFolderRequest) -> dict[str, Any]:
    """Inspect comics in a selected folder, optionally including its subfolders."""
    directory = safe_mapped_path(request.path)
    if not directory.is_dir():
        raise HTTPException(status_code=400, detail="Selected path is not a directory")

    root = configured_root()
    selected_paths: list[str] = []
    if request.recursive:
        candidates = []
        for current, directories, filenames in os.walk(directory, topdown=True, followlinks=False):
            current_path = Path(current)
            directories[:] = sorted(
                [name for name in directories if not name.startswith(".") and not (current_path / name).is_symlink()],
                key=str.casefold,
            )
            for filename in sorted(filenames, key=str.casefold):
                candidate = current_path / filename
                if (
                    filename.startswith(".")
                    or candidate.is_symlink()
                    or candidate.suffix.casefold() not in COMIC_EXTENSIONS
                ):
                    continue
                candidates.append(candidate)
                if len(candidates) > MAX_BULK_COMIC_ITEMS:
                    break
            if len(candidates) > MAX_BULK_COMIC_ITEMS:
                break
    else:
        try:
            with os.scandir(directory) as entries:
                candidates = sorted(
                    (
                        Path(entry.path)
                        for entry in entries
                        if not entry.name.startswith(".")
                        and not entry.is_symlink()
                        and entry.is_file(follow_symlinks=False)
                        and Path(entry.name).suffix.casefold() in COMIC_EXTENSIONS
                    ),
                    key=lambda candidate: candidate.name.casefold(),
                )
        except OSError as exc:
            raise HTTPException(status_code=403, detail="Unable to read this mapped directory") from exc

    for candidate in candidates:
        try:
            relative = candidate.resolve(strict=True).relative_to(root).as_posix()
        except (OSError, ValueError):
            continue
        selected_paths.append(relative)
        if len(selected_paths) > MAX_BULK_COMIC_ITEMS:
            break

    if not selected_paths:
        return {"results": [], "total_found": 0, "truncated": False, "series_grouping": group_inspected_comics([])}

    limited_paths = sorted(selected_paths[:MAX_BULK_COMIC_ITEMS], key=str.casefold)
    result = inspect_mapped_comics(InspectMappedRequest(paths=limited_paths))
    result["total_found"] = len(selected_paths)
    result["truncated"] = len(selected_paths) > MAX_BULK_COMIC_ITEMS
    result["series_grouping"] = group_inspected_comics(result["results"])
    return result


class RepairMetadataRequest(BaseModel):
    path: str = Field(min_length=1)


@router.post("/comics/repair-metadata")
def repair_comic_metadata(request: RepairMetadataRequest) -> dict[str, Any]:
    """Migrate legacy embedded metadata and normalize duplicate ComicInfo entries."""
    comic_path = safe_mapped_path(request.path)
    if not comic_path.is_file() or comic_path.suffix.casefold() != ".cbz":
        raise HTTPException(status_code=400, detail="Metadata repair is supported for CBZ files only")
    if not stat.S_ISREG(comic_path.stat().st_mode):
        raise HTTPException(status_code=400, detail="Selected comic is not a regular file")

    repairs: list[str] = []
    with archive_write_lock():
        preview = migrate_cbz_legacy_metadata(comic_path, dry_run=True)
        if preview.get("duplicate_comicinfo"):
            duplicate_result = repair_cbz_multiple_comicinfo(comic_path)
            repairs.append("duplicate_comicinfo")
        migration = migrate_cbz_legacy_metadata(comic_path)
        if migration.get("migrated"):
            repairs.append("legacy_metadata")
        with comic_path.open("rb") as stream:
            inspection = inspect_cbz(stream, comic_path.name)
    if migration.get("migrated"):
        inspection["legacy_metadata_migration"] = migration
    if "duplicate_comicinfo" in repairs:
        inspection["comicinfo_repair"] = duplicate_result.get("comicinfo_repair")
    inspection["repairs_applied"] = repairs
    inspection["repair_methods"] = [
        {
            "type": repair_type,
            "method": (
                "CBZ copy-and-patch"
                if repair_type == "duplicate_comicinfo"
                else "Streamed ZIP rebuild"
            ),
            "priority": "Preferred",
        }
        for repair_type in repairs
    ]
    return {"path": request.path, "inspection": inspection, "repairs_applied": repairs}


@router.post("/comics/delete-tags", response_model=None)
def delete_comic_tags(request: DeleteTagsRequest, progress: bool = False) -> dict[str, Any] | StreamingResponse:
    """Delete embedded ComicInfo.xml, optionally streaming archive-copy progress."""
    if not progress:
        return delete_comicinfo(request.path)
    return stream_with_progress(
        lambda report: delete_comicinfo(request.path, progress_callback=report),
        "Unable to safely delete ComicInfo.xml from the comic archive.",
    )




@router.post("/comics/save-metadata-with-cover", response_model=None)
async def save_mapped_comic_metadata_with_cover(
    path: str = Form(..., min_length=1),
    updates: str = Form(...),
    replacement_cover: UploadFile = File(...),
    series_year: str | None = Form(default=None, max_length=8),
    progress: bool = Query(default=False),
) -> dict[str, Any] | StreamingResponse:
    """Save ComicInfo metadata and replace its selected cover in one transaction."""
    try:
        parsed_updates = json.loads(updates)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Metadata updates must be valid JSON.") from exc
    if not isinstance(parsed_updates, dict) or not parsed_updates:
        raise HTTPException(status_code=400, detail="At least one metadata field must be supplied.")
    replacement_bytes = await replacement_cover.read(32 * 1024 * 1024 + 1)
    await replacement_cover.close()
    if not replacement_bytes or len(replacement_bytes) > 32 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Replacement cover must be a non-empty image no larger than 32 MiB.")

    def save(report=None):
        return save_comic_metadata(
            path, parsed_updates, series_year,
            progress_callback=report,
            replace_cover=True,
            replacement_cover=replacement_bytes,
        )

    if not progress:
        return save()
    return stream_with_progress(
        save,
        "Unable to safely save metadata and replace the cover.",
    )

@router.post("/comics/save-metadata", response_model=None)
def save_mapped_comic_metadata(request: SaveMetadataRequest, progress: bool = False) -> dict[str, Any] | StreamingResponse:
    """Save metadata, optionally streaming archive-copy progress events."""
    if not progress:
        return save_comic_metadata(request.path, request.updates, request.series_year)
    return stream_with_progress(
        lambda report: save_comic_metadata(
            request.path, request.updates, request.series_year,
            progress_callback=report,
        ),
        "Unable to safely save the comic archive.",
    )


def _pad_number(value: object, padding: int) -> str:
    if padding not in {0, 2, 3, 4, 5}:
        raise HTTPException(status_code=400, detail="Number padding must be None or between 2 and 5 digits.")
    text_value = str(value or "").strip()
    return text_value if padding == 0 else text_value.zfill(padding)


def _rename_target(
    source: Path,
    template: str,
    metadata: dict[str, Any] | None,
    issue_padding: int = 3,
    volume_padding: int = 2,
) -> str:
    values = {
        "series": str((metadata or {}).get("series") or ""),
        "year": str((metadata or {}).get("year") or ""),
        "volume": _pad_number((metadata or {}).get("volume"), volume_padding),
        "issue": _pad_number((metadata or {}).get("issue_number") or (metadata or {}).get("number"), issue_padding),
        "title": str((metadata or {}).get("title") or ""),
        "publisher": str((metadata or {}).get("publisher") or ""),
    }
    fields = re.findall(r"\{([^{}]+)\}", template)
    if not fields or any(field not in RENAME_FIELDS for field in fields):
        raise HTTPException(status_code=400, detail="Use supported filename fields: {series}, {year}, {volume}, {issue}, {title}, {publisher}.")
    if re.search(r"\{[^{}]*\}", re.sub(r"\{(?:series|year|volume|issue|title|publisher)\}", "", template)):
        raise HTTPException(status_code=400, detail="The filename format contains an unsupported field.")
    rendered = template
    for field, value in values.items():
        rendered = rendered.replace("{" + field + "}", value)
    rendered = re.sub(r"\s+", " ", rendered).strip(" .")
    rendered = _INVALID_FILENAME_CHARS.sub("", rendered).replace("\\", "")
    rendered = re.sub(r"[\x00-\x1f]", "", rendered).strip(" .")
    rendered = re.sub(r"[. ]+$", "", rendered)
    if not rendered:
        raise HTTPException(status_code=422, detail="The filename format produced an empty name. Check the comic metadata.")
    if rendered in {".", ".."} or len(rendered) > 220:
        raise HTTPException(status_code=422, detail="The generated filename is invalid or too long.")
    return rendered + source.suffix.lower()



@router.post("/comics/rename-example")
def preview_rename_example(request: RenameExampleRequest) -> dict[str, str]:
    """Render the Settings sample with the exact formatter used by real renames."""
    sample_metadata = {
        "series": "Batman",
        "year": "2024",
        "volume": "1",
        "issue_number": "12",
        "title": "The Dark Knight Returns",
        "publisher": "DC Comics",
    }
    return {
        "example": _rename_target(
            Path("sample.cbz"),
            request.format,
            sample_metadata,
            request.issue_padding,
            request.volume_padding,
        )
    }


def _manual_rename_target(source: Path, filename_stem: str) -> tuple[str | None, str | None]:
    """Validate a user-edited filename stem and retain the source archive extension."""
    stem = filename_stem.strip()
    if not stem:
        return None, "Filename cannot be empty."
    if (
        stem in {".", ".."}
        or "/" in stem
        or "\\" in stem
        or _INVALID_FILENAME_CHARS.search(stem)
        or any(ord(character) < 32 for character in stem)
        or stem.endswith((".", " "))
    ):
        return None, "Filename contains invalid characters."
    if len(stem) > 220:
        return None, "Filename is too long."
    return stem + source.suffix.lower(), None


def _build_rename_preview(
    paths: list[str],
    template: str,
    issue_padding: int = 3,
    volume_padding: int = 2,
    filename_overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    preview: list[dict[str, Any]] = []
    destinations: set[str] = set()
    overrides = filename_overrides or {}
    if set(overrides).difference(paths):
        raise HTTPException(status_code=400, detail="Filename overrides must refer to selected comic paths.")
    for relative in paths:
        source = safe_mapped_path(relative)
        if not source.is_file() or source.suffix.casefold() not in COMIC_EXTENSIONS:
            raise HTTPException(status_code=400, detail=f"{relative} is not a supported comic archive.")
        if relative in overrides:
            new_name, validation_error = _manual_rename_target(source, overrides[relative])
            if validation_error:
                preview.append({
                    "path": relative,
                    "old_name": source.name,
                    "new_name": None,
                    "ok": False,
                    "unchanged": False,
                    "error": validation_error,
                })
                continue
            assert new_name is not None
        else:
            inspector = inspect_cbz if source.suffix.casefold() == ".cbz" else inspect_cbr
            try:
                with source.open("rb") as stream:
                    inspection = inspector(stream, source.name)
            except (ArchiveInspectionError, OSError) as exc:
                preview.append({"path": relative, "old_name": source.name, "ok": False, "error": str(exc)})
                continue
            new_name = _rename_target(source, template, inspection.get("metadata"), issue_padding, volume_padding)
        destination = source.with_name(new_name)
        target_relative = destination.relative_to(configured_root()).as_posix()
        collision = destination.exists() and destination != source
        duplicate = str(destination).casefold() in destinations
        destinations.add(str(destination).casefold())
        unchanged = destination == source
        preview.append({
            "path": relative,
            "new_path": target_relative,
            "old_name": source.name,
            "new_name": new_name,
            "ok": not collision and not duplicate,
            "unchanged": unchanged,
            "error": "A file with this name already exists." if collision else "Multiple selected files would receive this name." if duplicate else None,
        })
    return preview



@router.post("/comics/rename-preview")
def preview_comic_renames(request: RenameFilesRequest) -> dict[str, Any]:
    """Build a metadata-based rename preview without changing any files."""
    return {"results": _build_rename_preview(request.paths, request.format, request.issue_padding, request.volume_padding, request.filename_overrides)}


@router.post("/comics/rename")
def rename_comics(request: RenameFilesRequest) -> dict[str, Any]:
    """Rename selected archives after rechecking all destinations for conflicts."""
    with archive_write_lock():
        preview = _build_rename_preview(request.paths, request.format, request.issue_padding, request.volume_padding, request.filename_overrides)
        failures = [item for item in preview if not item["ok"]]
        if failures:
            return {"renamed": [], "results": preview, "ok": False}
        operations: list[tuple[Path, Path]] = []
        for item in preview:
            source = safe_mapped_path(item["path"])
            destination = safe_mapped_path(item["new_path"], must_exist=False)
            if source == destination:
                continue
            if destination.exists():
                raise HTTPException(status_code=409, detail=f"Destination already exists: {item['new_name']}")
            operations.append((source, destination))
        completed: list[tuple[Path, Path]] = []
        try:
            for source, destination in operations:
                if source == destination:
                    completed.append((source, destination))
                    continue
                os.rename(source, destination)
                completed.append((source, destination))
        except OSError as exc:
            for source, destination in reversed(completed):
                if source != destination and destination.exists() and not source.exists():
                    os.rename(destination, source)
            raise HTTPException(status_code=500, detail="Rename failed. Completed changes were rolled back where possible.") from exc
        renamed = [
            {"old_path": old.relative_to(configured_root()).as_posix(),
             "path": new.relative_to(configured_root()).as_posix()}
            for old, new in completed
        ]
        return {"renamed": renamed, "results": preview, "ok": True}



def _build_move_preview(
    paths: list[str],
    destination_overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Resolve saved XML series destinations and validate every move target."""
    overrides = destination_overrides or {}
    inspected_items: list[dict[str, Any]] = []
    series_names: list[str] = []

    # Inspect archives first, then fetch all remembered destinations in one
    # SQLite query. This keeps a 500-comic preview from opening 500 connections.
    for relative in paths:
        source = safe_mapped_path(relative)
        if not source.is_file() or source.suffix.casefold() not in COMIC_EXTENSIONS:
            raise HTTPException(status_code=400, detail=f"{relative} is not a supported comic archive.")
        if not stat.S_ISREG(source.stat().st_mode):
            raise HTTPException(status_code=400, detail=f"{relative} is not a regular comic archive.")
        inspector = inspect_cbz if source.suffix.casefold() == ".cbz" else inspect_cbr
        try:
            with source.open("rb") as stream:
                inspection = inspector(stream, source.name)
        except (ArchiveInspectionError, OSError) as exc:
            inspected_items.append({
                "path": relative, "source": source, "series": None,
                "inspection_error": str(exc),
            })
            continue

        metadata = inspection.get("metadata")
        derived = set(inspection.get("filename_derived_fields") or [])
        series = ""
        if inspection.get("metadata_source") == "ComicInfo.xml" and "series" not in derived:
            if isinstance(metadata, dict):
                series = str(metadata.get("series") or "").strip()
        if series:
            series_names.append(series)
        inspected_items.append({
            "path": relative, "source": source, "series": series or None,
            "inspection_error": None,
        })

    remembered_by_key = get_move_destinations(series_names)
    preview: list[dict[str, Any]] = []
    targets: set[str] = set()
    for item in inspected_items:
        relative = item["path"]
        source = item["source"]
        series = item["series"]
        if item["inspection_error"]:
            preview.append({
                "path": relative, "old_name": source.name, "series": None,
                "remembered_destination": None, "destination": overrides.get(relative),
                "new_path": None, "ok": False, "unchanged": False,
                "error": item["inspection_error"],
            })
            continue

        remembered = remembered_by_key.get(normalize_move_series(series)) if series else None
        remembered_path = remembered.get("destination") if remembered else None
        destination_relative = overrides.get(relative) or remembered_path
        if not destination_relative:
            preview.append({
                "path": relative, "old_name": source.name, "series": series,
                "remembered_destination": remembered_path, "destination": None,
                "new_path": None, "ok": False, "unchanged": False,
                "error": "Choose a destination folder. No saved destination exists for this ComicInfo series.",
            })
            continue

        try:
            destination_dir = safe_mapped_path(destination_relative)
            if not destination_dir.is_dir():
                raise HTTPException(status_code=400, detail="Destination must be an existing folder.")
            if source.stat().st_dev != destination_dir.stat().st_dev:
                raise HTTPException(
                    status_code=400,
                    detail="Source and destination are on different filesystems. Move requires both folders to share a filesystem.",
                )
            target = destination_dir / source.name
            target_relative = target.relative_to(configured_root()).as_posix()
            safe_mapped_path(target_relative, must_exist=False)
        except HTTPException as exc:
            preview.append({
                "path": relative, "old_name": source.name, "series": series,
                "remembered_destination": remembered_path, "destination": destination_relative,
                "new_path": None, "ok": False, "unchanged": False, "error": str(exc.detail),
            })
            continue

        unchanged = target == source
        target_key = str(target).casefold()
        duplicate = target_key in targets
        targets.add(target_key)
        collision = target.exists() and not unchanged
        error = (
            "Multiple selected comics would be moved to the same destination filename."
            if duplicate else
            "A comic with this filename already exists in the destination folder."
            if collision else None
        )
        preview.append({
            "path": relative,
            "old_name": source.name,
            "series": series,
            "remembered_destination": remembered_path,
            "destination": destination_relative,
            "new_path": target_relative,
            "ok": not duplicate and not collision,
            "unchanged": unchanged,
            "error": error,
        })
    return preview

@router.post("/comics/move-preview")
def preview_comic_moves(request: MoveFilesRequest) -> dict[str, Any]:
    """Preview destinations without changing files or destination history."""
    return {"results": _build_move_preview(request.paths, request.destinations)}


def _move_file_without_overwrite(source: Path, destination: Path) -> None:
    """Move a regular archive without the overwrite race of os.rename.

    Source and destination are validated to be on the same filesystem. Creating
    the destination hard link is atomic and fails if any path already exists.
    The source name is removed only after that link succeeds.
    """
    os.link(source, destination, follow_symlinks=False)
    try:
        os.unlink(source)
    except OSError:
        try:
            os.unlink(destination)
        except OSError:
            logger.exception("Unable to remove a staged destination link after source unlink failed")
        raise


def _rollback_move_link(source: Path, destination: Path) -> None:
    """Restore the original name without overwriting a path created meanwhile."""
    os.link(destination, source, follow_symlinks=False)
    os.unlink(destination)


@router.post("/comics/move")
def move_comics(request: MoveFilesRequest) -> dict[str, Any]:
    """Move selected archives as one rollback-protected filesystem operation."""
    with archive_write_lock():
        preview = _build_move_preview(request.paths, request.destinations)
        if any(not item["ok"] for item in preview):
            return {"moved": [], "results": preview, "ok": False}

        operations: list[tuple[Path, Path, dict[str, Any]]] = []
        for item in preview:
            source = safe_mapped_path(item["path"])
            destination = safe_mapped_path(item["new_path"], must_exist=False)
            if source != destination:
                if destination.exists():
                    raise HTTPException(status_code=409, detail=f"Destination already exists: {destination.name}")
                operations.append((source, destination, item))

        completed: list[tuple[Path, Path, dict[str, Any]]] = []
        try:
            for source, destination, item in operations:
                _move_file_without_overwrite(source, destination)
                completed.append((source, destination, item))
        except OSError as exc:
            rollback_failed = False
            for source, destination, _item in reversed(completed):
                try:
                    if destination.exists() and not source.exists():
                        _rollback_move_link(source, destination)
                except OSError:
                    rollback_failed = True
            detail = (
                "A destination filename appeared during the move. Completed changes were rolled back where possible."
                if isinstance(exc, FileExistsError)
                else "Move failed. Completed changes were rolled back where possible."
            )
            if rollback_failed:
                detail += " One or more rollback operations also failed. Check the library paths."
            status_code = 409 if isinstance(exc, FileExistsError) else 500
            if not isinstance(exc, FileExistsError):
                detail += " Check that the mapped filesystem supports hard links and that both folders are writable."
            raise HTTPException(status_code=status_code, detail=detail) from exc

        root = configured_root()
        moved = [
            {"old_path": source.relative_to(root).as_posix(), "path": destination.relative_to(root).as_posix()}
            for source, destination, _item in completed
        ]
        if completed:
            try:
                # Include unchanged rows when deciding whether one series had
                # conflicting destinations in this batch. They are part of the
                # user's complete destination choice, even though no rename ran.
                record_move_destinations(
                    (str(item.get("series") or ""), str(item["destination"]))
                    for item in preview
                    if item.get("series") and item.get("destination")
                )
            except Exception:
                # The archive move is already committed. A history failure must
                # not turn a successful filesystem operation into a false error.
                logger.exception("Unable to update remembered comic move destinations")
        return {
            "moved": moved,
            "unchanged": [item["path"] for item in preview if item["unchanged"]],
            "results": preview,
            "ok": True,
        }


def _cover_cache_identity(comic_path: Path) -> tuple[str, str]:
    """Build a cache key and HTTP validator that change when the archive is replaced or edited."""
    file_info = comic_path.stat()
    fingerprint = (
        f"{comic_path}:{file_info.st_dev}:{file_info.st_ino}:"
        f"{file_info.st_size}:{file_info.st_mtime_ns}:{file_info.st_ctime_ns}"
    )
    digest = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
    return digest, f'"{digest}"'


def _cover_response(content: bytes, request: Request, etag: str) -> Response:
    headers = {
        "Cache-Control": "private, no-cache, must-revalidate",
        "ETag": etag,
        "X-Content-Type-Options": "nosniff",
    }
    supplied = request.headers.get("if-none-match", "")
    matches = any(
        candidate.strip() == "*" or candidate.strip().removeprefix("W/") == etag
        for candidate in supplied.split(",")
    )
    if matches:
        return Response(status_code=304, headers=headers)
    return Response(content=content, media_type="image/jpeg", headers=headers)


@router.get("/comics/cover-preview")
def get_cover_preview(request: Request, path: str = Query(..., min_length=1)) -> Response:
    """Serve a bounded JPEG thumbnail with revalidation when the archive changes."""
    comic_path = safe_mapped_path(path)
    if not comic_path.is_file() or comic_path.suffix.casefold() not in COMIC_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Select a CBZ or CBR file")
    try:
        cache_key, etag = _cover_cache_identity(comic_path)
        preview = cache_store.get_bytes("cover_thumbnail", cache_key)
        if preview is None:
            with comic_path.open("rb") as stream:
                preview = extract_cover_preview(stream, comic_path.name)
            cache_store.put_bytes("cover_thumbnail", cache_key, preview)
    except (ArchiveInspectionError, OSError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _cover_response(preview, request, etag)


@router.get("/comics/cover-lightbox")
def get_cover_lightbox(request: Request, path: str = Query(..., min_length=1)) -> Response:
    """Serve a cached, higher-resolution JPEG cover with archive-aware revalidation."""
    comic_path = safe_mapped_path(path)
    if not comic_path.is_file() or comic_path.suffix.casefold() not in COMIC_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Select a CBZ or CBR file")
    try:
        cache_key, etag = _cover_cache_identity(comic_path)
        cover = cache_store.get_bytes("cover_lightbox", cache_key)
        if cover is None:
            with comic_path.open("rb") as stream:
                cover = extract_cover_lightbox(stream, comic_path.name)
            cache_store.put_bytes("cover_lightbox", cache_key, cover)
    except (ArchiveInspectionError, OSError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _cover_response(cover, request, etag)
