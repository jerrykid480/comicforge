"""Mapped-folder browsing, inspection, and safe metadata updates."""

from __future__ import annotations

import hashlib
import json
import os
import stat
from pathlib import Path, PurePosixPath
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field, field_validator

from archive_manager.services.archive_inspector import ArchiveInspectionError, extract_cover_preview, extract_cover_lightbox, extract_page_preview, inspect_double_page_candidates, inspect_cbr, inspect_cbz
from archive_manager.services.discovery_store import DiscoveryStore
from archive_manager.api.cache import cache_store
from archive_manager.api.progress import stream_with_progress
from archive_manager.services.series_grouping import group_inspected_comics
from archive_manager.services.mapped_paths import configured_root, safe_mapped_path
from archive_manager.services.comic_inspection import inspect_mapped_comics as inspect_mapped_comics_service
from archive_manager.services.metadata_save import delete_comicinfo, save_comic_metadata, archive_write_lock
from archive_manager.services.metadata_contract import metadata_field_contract
from archive_manager.services.cbz_writer import CBZWriteError, repair_cbz_multiple_comicinfo
from archive_manager.services.legacy_metadata import migrate_cbz_legacy_metadata
from archive_manager.api.limits import MAX_BULK_COMIC_ITEMS
from archive_manager.services.app_contract import DEFAULT_ISSUE_PADDING, DEFAULT_VOLUME_PADDING, RENAME_FORMAT_MAX_LENGTH, validate_rename_padding
from archive_manager.services.file_fingerprint import file_fingerprint
from archive_manager.services.rename import _rename_target, _build_rename_preview, rename_comics as _rename_comics
from archive_manager.services.move import _build_move_preview, move_comics as _move_comics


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


class RenameFilesRequest(BaseModel):
    paths: list[str] = Field(min_length=1, max_length=MAX_BULK_COMIC_ITEMS)
    format: str = Field(min_length=1, max_length=RENAME_FORMAT_MAX_LENGTH)
    issue_padding: int = Field(default=DEFAULT_ISSUE_PADDING, ge=0, le=5)
    volume_padding: int = Field(default=DEFAULT_VOLUME_PADDING, ge=0, le=5)
    filename_overrides: dict[str, str] = Field(default_factory=dict, max_length=MAX_BULK_COMIC_ITEMS)

    @field_validator("issue_padding", "volume_padding")
    @classmethod
    def validate_padding(cls, value: int) -> int:
        return validate_rename_padding(value)


class RenameExampleRequest(BaseModel):
    format: str = Field(min_length=1, max_length=RENAME_FORMAT_MAX_LENGTH)
    issue_padding: int = Field(default=DEFAULT_ISSUE_PADDING, ge=0, le=5)
    volume_padding: int = Field(default=DEFAULT_VOLUME_PADDING, ge=0, le=5)

    @field_validator("issue_padding", "volume_padding")
    @classmethod
    def validate_padding(cls, value: int) -> int:
        return validate_rename_padding(value)


class MoveFilesRequest(BaseModel):
    paths: list[str] = Field(min_length=1, max_length=MAX_BULK_COMIC_ITEMS)
    destinations: dict[str, str] = Field(default_factory=dict)




@router.get("/comics/metadata-fields")
def get_metadata_fields() -> dict[str, Any]:
    """Return the canonical ComicForge metadata field contract."""
    return metadata_field_contract()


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
    """Inspect selected mapped archives without uploading them."""
    return inspect_mapped_comics_service(request.paths)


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


class DetectDoublePagesRequest(BaseModel):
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
    cover_entry: str | None = Form(default=None),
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
            cover_entry=cover_entry,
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


@router.post("/comics/rename-example")
def preview_rename_example(request: RenameExampleRequest) -> dict[str, str]:
    """Render the Settings sample with the production filename formatter."""
    sample_metadata = {
        "series": "Batman", "official_series": "Batman: The Dark Knight Returns", "year": "2024", "volume": "1",
        "issue_number": "12", "title": "The Dark Knight Returns", "publisher": "DC Comics",
    }
    return {"example": _rename_target(Path("sample.cbz"), request.format, sample_metadata,
                                      request.issue_padding, request.volume_padding)}


@router.post("/comics/rename-preview")
def preview_comic_renames(request: RenameFilesRequest) -> dict[str, Any]:
    return {"results": _build_rename_preview(
        request.paths, request.format, request.issue_padding,
        request.volume_padding, request.filename_overrides,
    )}


@router.post("/comics/rename")
def rename_comics(request: RenameFilesRequest) -> dict[str, Any]:
    return _rename_comics(
        request.paths, request.format, request.issue_padding,
        request.volume_padding, request.filename_overrides,
    )


@router.post("/comics/move-preview")
def preview_comic_moves(request: MoveFilesRequest) -> dict[str, Any]:
    return {"results": _build_move_preview(request.paths, request.destinations)}


@router.post("/comics/move")
def move_comics(request: MoveFilesRequest) -> dict[str, Any]:
    return _move_comics(request.paths, request.destinations)


def _cover_cache_identity(comic_path: Path) -> tuple[str, str]:
    """Build a cache key and HTTP validator that change when the archive is replaced or edited."""
    fingerprint = f"{comic_path}:{file_fingerprint(comic_path)}"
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



def _page_preview_response(path: str, page_index: int, *, lightbox: bool) -> Response:
    """Generate an uncached page preview from the mapped archive on demand."""
    comic_path = safe_mapped_path(path)
    if not comic_path.is_file() or comic_path.suffix.casefold() not in COMIC_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Select a CBZ or CBR file")
    try:
        with comic_path.open("rb") as stream:
            preview = extract_page_preview(
                stream, comic_path.name, page_index, lightbox=lightbox,
            )
    except (ArchiveInspectionError, OSError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return Response(
        content=preview,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/comics/page-preview")
def get_page_preview(
    path: str = Query(..., min_length=1),
    page_index: int = Query(..., ge=0),
) -> Response:
    """Generate a small page thumbnail without retaining it in a disk cache."""
    return _page_preview_response(path, page_index, lightbox=False)


@router.get("/comics/page-lightbox")
def get_page_lightbox(
    path: str = Query(..., min_length=1),
    page_index: int = Query(..., ge=0),
) -> Response:
    """Generate a larger page preview only when the user opens its lightbox."""
    return _page_preview_response(path, page_index, lightbox=True)


@router.post("/comics/detect-double-pages")
def detect_double_pages(request: DetectDoublePagesRequest) -> dict[str, Any]:
    """Scan page dimensions on demand and return ComicInfo Page updates."""
    comic_path = safe_mapped_path(request.path)
    if not comic_path.is_file() or comic_path.suffix.casefold() not in COMIC_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Select a CBZ or CBR file")
    try:
        with comic_path.open("rb") as stream:
            return inspect_double_page_candidates(stream, comic_path.name)
    except (ArchiveInspectionError, OSError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
