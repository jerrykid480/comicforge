"""Mapped-folder browsing, inspection, and safe metadata updates."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from comicsmith.services.archive_inspector import ArchiveInspectionError, extract_cover_preview, inspect_cbr, inspect_cbz
from comicsmith.api.cache import cache_store
from comicsmith.services.series_grouping import group_inspected_comics
from comicsmith.services.comicvine_notes import extract_comicvine_issue_ids, extract_comicvine_volume_ids
from comicsmith.services.identification_history import record_confirmation
from comicsmith.services.cbz_writer import (
    CBZWriteError,
    stage_cbz_metadata_update,
    stage_cbr_as_cbz_metadata_update,
    validate_cbz_integrity,
)

router = APIRouter(prefix="/api", tags=["comics"])
COMIC_EXTENSIONS = {".cbz", ".cbr"}
MAX_DIRECTORY_ITEMS = 1000


class InspectMappedRequest(BaseModel):
    paths: list[str] = Field(min_length=1, max_length=100)


class InspectFolderRequest(BaseModel):
    path: str = "."
    recursive: bool = False


class SaveMetadataRequest(BaseModel):
    path: str = Field(min_length=1)
    updates: dict[str, object | None] = Field(min_length=1)
    series_year: str | None = Field(default=None, max_length=8)


class RenameFilesRequest(BaseModel):
    paths: list[str] = Field(min_length=1, max_length=100)
    format: str = Field(min_length=1, max_length=240)
    issue_padding: int = Field(default=3, ge=0, le=5)
    volume_padding: int = Field(default=2, ge=0, le=5)


RENAME_FIELDS = {"series", "year", "volume", "issue", "title", "publisher"}
_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/|?*]')


def _configured_root() -> Path:
    raw_root = os.environ.get("COMICSMITH_COMICS_DIR", "/comics")
    root = Path(raw_root)
    try:
        if root.is_symlink() or not root.exists() or not root.is_dir():
            raise HTTPException(status_code=503, detail="The mapped comics directory is unavailable")
        return root.resolve(strict=True)
    except OSError as exc:
        raise HTTPException(status_code=503, detail="The mapped comics directory is unavailable") from exc


def _safe_path(relative_path: str, *, must_exist: bool = True) -> Path:
    root = _configured_root()
    candidate = PurePosixPath(relative_path or ".")
    if candidate.is_absolute() or any(part in {"..", ""} for part in candidate.parts):
        raise HTTPException(status_code=400, detail="Invalid mapped-directory path")

    current = root
    try:
        for part in candidate.parts:
            if part == ".":
                continue
            current = current / part
            if current.is_symlink():
                raise HTTPException(status_code=403, detail="Symbolic links are not browsable")
        resolved = current.resolve(strict=must_exist)
        resolved.relative_to(root)
    except HTTPException:
        raise
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=404, detail="Mapped path was not found") from exc
    return resolved


@router.get("/files")
def browse_mapped_files(path: str = Query(default=".")) -> dict[str, Any]:
    """List folders and CBZ/CBR files beneath the configured comics mount."""
    directory = _safe_path(path)
    if not directory.is_dir():
        raise HTTPException(status_code=400, detail="Selected path is not a directory")

    entries: list[dict[str, Any]] = []
    try:
        with os.scandir(directory) as iterator:
            for entry in iterator:
                if entry.name.startswith(".") or entry.is_symlink():
                    continue
                try:
                    if entry.is_dir(follow_symlinks=False):
                        entries.append({"name": entry.name, "path": str((Path(path) / entry.name).as_posix()), "kind": "directory"})
                    elif entry.is_file(follow_symlinks=False) and Path(entry.name).suffix.casefold() in COMIC_EXTENSIONS:
                        info = entry.stat(follow_symlinks=False)
                        entries.append({"name": entry.name, "path": str((Path(path) / entry.name).as_posix()), "kind": "file", "size_bytes": info.st_size})
                except OSError:
                    continue
    except OSError as exc:
        raise HTTPException(status_code=403, detail="Unable to read this mapped directory") from exc

    entries.sort(key=lambda item: (item["kind"] != "directory", item["name"].casefold()))
    truncated = len(entries) > MAX_DIRECTORY_ITEMS
    return {"path": "." if path in {"", "."} else path, "parent": str(PurePosixPath(path).parent) if path not in {"", "."} else None, "entries": entries[:MAX_DIRECTORY_ITEMS], "truncated": truncated}


@router.post("/comics/inspect-mapped")
def inspect_mapped_comics(request: InspectMappedRequest) -> dict[str, Any]:
    """Inspect selected files directly from the mapped folder without uploading them."""
    results = []
    for relative_path in request.paths:
        try:
            comic_path = _safe_path(relative_path)
            if not comic_path.is_file() or comic_path.suffix.casefold() not in COMIC_EXTENSIONS:
                raise HTTPException(status_code=400, detail="Select a CBZ or CBR file")
            if not stat.S_ISREG(comic_path.stat().st_mode):
                raise HTTPException(status_code=400, detail="Selected comic is not a regular file")
            inspector = inspect_cbz if comic_path.suffix.casefold() == ".cbz" else inspect_cbr
            with comic_path.open("rb") as stream:
                result = inspector(stream, comic_path.name)
            result["path"] = relative_path
            result["file_size_bytes"] = comic_path.stat().st_size
            results.append({"path": relative_path, "ok": True, "inspection": result})
        except (HTTPException, ArchiveInspectionError, OSError) as exc:
            detail = exc.detail if isinstance(exc, HTTPException) else str(exc)
            results.append({"path": relative_path, "ok": False, "error": detail})
    return {"results": results}


@router.post("/comics/inspect-folder")
def inspect_mapped_folder(request: InspectFolderRequest) -> dict[str, Any]:
    """Inspect comics in a selected folder, optionally including its subfolders."""
    directory = _safe_path(request.path)
    if not directory.is_dir():
        raise HTTPException(status_code=400, detail="Selected path is not a directory")

    root = _configured_root()
    selected_paths: list[str] = []
    if request.recursive:
        candidates = []
        for current, directories, filenames in os.walk(directory, topdown=True, followlinks=False):
            current_path = Path(current)
            directories[:] = sorted(
                [name for name in directories if not name.startswith(".") and not (current_path / name).is_symlink()],
                key=str.casefold,
            )
            candidates.extend(
                current_path / filename
                for filename in sorted(filenames, key=str.casefold)
                if not filename.startswith(".")
                and not (current_path / filename).is_symlink()
                and (current_path / filename).suffix.casefold() in COMIC_EXTENSIONS
            )
            if len(candidates) > 100:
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
        if len(selected_paths) > 100:
            break

    if not selected_paths:
        return {"results": [], "total_found": 0, "truncated": False, "series_grouping": group_inspected_comics([])}

    limited_paths = sorted(selected_paths[:100], key=str.casefold)
    result = inspect_mapped_comics(InspectMappedRequest(paths=limited_paths))
    result["total_found"] = len(selected_paths)
    result["truncated"] = len(selected_paths) > 100
    result["series_grouping"] = group_inspected_comics(result["results"])
    return result


@router.post("/comics/save-metadata")
def save_mapped_comic_metadata(request: SaveMetadataRequest) -> dict[str, Any]:
    """Save metadata to CBZ, converting CBR to CBZ and removing CBR after validation."""
    comic_path = _safe_path(request.path)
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

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".comicsmith-update-", suffix=".cbz", dir=comic_path.parent,
    )
    os.close(descriptor)
    staged_path = Path(temporary_name)
    staged_path.unlink()
    rollback_path: Path | None = None
    installed_conversion_path = False
    try:
        original_stat = comic_path.stat()
        if not converting_cbr:
            backup_descriptor, backup_name = tempfile.mkstemp(
                prefix=".comicsmith-rollback-", suffix=".cbz", dir=comic_path.parent,
            )
            os.close(backup_descriptor)
            backup_path = Path(backup_name)
            try:
                shutil.copy2(comic_path, backup_path)
                rollback_path = backup_path
            except Exception:
                backup_path.unlink(missing_ok=True)
                raise
        if converting_cbr:
            stage_cbr_as_cbz_metadata_update(comic_path, staged_path, request.updates)
        else:
            stage_cbz_metadata_update(comic_path, staged_path, request.updates)
        os.chmod(staged_path, stat.S_IMODE(original_stat.st_mode))
        if hasattr(os, "chown") and os.geteuid() == 0:
            os.chown(staged_path, original_stat.st_uid, original_stat.st_gid)

        # Validate staged output before installation, then validate the final path
        # after installation. A failed final check must not consume the source CBR
        # or leave a failed CBZ metadata update in place.
        inspection = validate_cbz_integrity(staged_path)
        if inspection.get("metadata") is None:
            raise CBZWriteError("Staged CBZ does not contain readable ComicInfo metadata")

        staged_size = staged_path.stat().st_size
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
            if inspection.get("metadata") is None:
                raise CBZWriteError("Installed CBZ does not contain readable ComicInfo metadata")
            comic_path.unlink()
            installed_conversion_path = False
        else:
            os.replace(staged_path, comic_path)
            saved_path = comic_path
            try:
                inspection = validate_cbz_integrity(saved_path)
                if inspection.get("metadata") is None:
                    raise CBZWriteError("Installed CBZ does not contain readable ComicInfo metadata")
            except Exception:
                if rollback_path is not None and rollback_path.exists():
                    os.replace(rollback_path, comic_path)
                    rollback_path = None
                raise

        if rollback_path is not None:
            rollback_path.unlink(missing_ok=True)
            rollback_path = None
        relative_saved_path = saved_path.relative_to(_configured_root()).as_posix()
        inspection["path"] = relative_saved_path
        inspection["file_size_bytes"] = staged_size
        saved_metadata = inspection.get("metadata") or {}
        saved_notes = str(saved_metadata.get("notes") or "")
        saved_issue_ids = extract_comicvine_issue_ids(saved_notes)
        saved_volume_ids = extract_comicvine_volume_ids(saved_notes)
        if saved_issue_ids and saved_volume_ids:
            record_confirmation(
                volume_id=saved_volume_ids[-1],
                issue_id=saved_issue_ids[-1],
                series_name=saved_metadata.get("series"),
                publisher=saved_metadata.get("publisher"),
                series_start_year=request.series_year or saved_metadata.get("series_year"),
                issue_number=saved_metadata.get("issue_number") or saved_metadata.get("number"),
                issue_year=saved_metadata.get("year"),
                file_path=relative_saved_path,
            )
        return {
            "path": relative_saved_path,
            "converted_from_cbr": converting_cbr,
            "original_cbr_deleted": converting_cbr,
            "ok": True,
            "inspection": inspection,
        }
    except HTTPException:
        staged_path.unlink(missing_ok=True)
        if installed_conversion_path:
            destination_path.unlink(missing_ok=True)
        if rollback_path is not None:
            rollback_path.unlink(missing_ok=True)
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


def _build_rename_preview(
    paths: list[str],
    template: str,
    issue_padding: int = 3,
    volume_padding: int = 2,
) -> list[dict[str, Any]]:
    preview: list[dict[str, Any]] = []
    destinations: set[str] = set()
    for relative in paths:
        source = _safe_path(relative)
        if not source.is_file() or source.suffix.casefold() not in COMIC_EXTENSIONS:
            raise HTTPException(status_code=400, detail=f"{relative} is not a supported comic archive.")
        inspector = inspect_cbz if source.suffix.casefold() == ".cbz" else inspect_cbr
        try:
            with source.open("rb") as stream:
                inspection = inspector(stream, source.name)
        except (ArchiveInspectionError, OSError) as exc:
            preview.append({"path": relative, "ok": False, "error": str(exc)})
            continue
        new_name = _rename_target(source, template, inspection.get("metadata"), issue_padding, volume_padding)
        destination = source.with_name(new_name)
        target_relative = destination.relative_to(_configured_root()).as_posix()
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
    return {"results": _build_rename_preview(request.paths, request.format, request.issue_padding, request.volume_padding)}


@router.post("/comics/rename")
def rename_comics(request: RenameFilesRequest) -> dict[str, Any]:
    """Rename selected archives after rechecking all destinations for conflicts."""
    preview = _build_rename_preview(request.paths, request.format, request.issue_padding, request.volume_padding)
    failures = [item for item in preview if not item["ok"]]
    if failures:
        return {"renamed": [], "results": preview, "ok": False}
    operations: list[tuple[Path, Path]] = []
    for item in preview:
        source = _safe_path(item["path"])
        destination = _safe_path(item["new_path"], must_exist=False)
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
        {"old_path": old.relative_to(_configured_root()).as_posix(),
         "path": new.relative_to(_configured_root()).as_posix()}
        for old, new in completed
    ]
    return {"renamed": renamed, "results": preview, "ok": True}


@router.get("/comics/cover-preview")
def get_cover_preview(path: str = Query(..., min_length=1)) -> Response:
    """Serve a bounded JPEG thumbnail from a comic archive without writing to disk."""
    comic_path = _safe_path(path)
    if not comic_path.is_file() or comic_path.suffix.casefold() not in COMIC_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Select a CBZ or CBR file")
    try:
        file_info = comic_path.stat()
        fingerprint = f"{comic_path}:{file_info.st_size}:{file_info.st_mtime_ns}"
        cache_key = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
        preview = cache_store.get_bytes("cover_thumbnail", cache_key)
        if preview is None:
            with comic_path.open("rb") as stream:
                preview = extract_cover_preview(stream, comic_path.name)
            cache_store.put_bytes("cover_thumbnail", cache_key, preview)
    except (ArchiveInspectionError, OSError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return Response(content=preview, media_type="image/jpeg", headers={
        "Cache-Control": "private, max-age=86400",
        "X-Content-Type-Options": "nosniff",
    })
