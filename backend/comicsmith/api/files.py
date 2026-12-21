"""Mapped-folder browsing and read-only comic inspection endpoints."""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path, PurePosixPath
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from comicsmith.services.archive_inspector import ArchiveInspectionError, extract_cover_preview, inspect_cbr, inspect_cbz
from comicsmith.services.publication_identity import build_identification_evidence
from comicsmith.api.cache import cache_store

router = APIRouter(prefix="/api", tags=["comics"])
COMIC_EXTENSIONS = {".cbz", ".cbr"}
MAX_DIRECTORY_ITEMS = 1000


class InspectMappedRequest(BaseModel):
    paths: list[str] = Field(min_length=1, max_length=100)


class InspectFolderRequest(BaseModel):
    path: str = "."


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
    """List folders and CBZ/CBR files beneath the read-only /comics mount."""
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
    """Inspect selected files directly from the mapped folder without uploading or writing them."""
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
            result["identification_evidence"] = build_identification_evidence(
                comic_path.name,
                PurePosixPath(relative_path).parts[:-1],
                result.get("metadata") or {},
            ).to_dict()
            results.append({"path": relative_path, "ok": True, "inspection": result})
        except (HTTPException, ArchiveInspectionError, OSError) as exc:
            detail = exc.detail if isinstance(exc, HTTPException) else str(exc)
            results.append({"path": relative_path, "ok": False, "error": detail})
    return {"results": results}


@router.post("/comics/inspect-folder")
def inspect_mapped_folder(request: InspectFolderRequest) -> dict[str, Any]:
    """Inspect comics recursively beneath one user-selected mapped folder."""
    directory = _safe_path(request.path)
    if not directory.is_dir():
        raise HTTPException(status_code=400, detail="Selected path is not a directory")

    root = _configured_root()
    selected_paths: list[str] = []
    for current, directories, filenames in os.walk(directory, topdown=True, followlinks=False):
        current_path = Path(current)
        directories[:] = sorted(
            [name for name in directories if not name.startswith(".") and not (current_path / name).is_symlink()],
            key=str.casefold,
        )
        for filename in sorted(filenames, key=str.casefold):
            candidate = current_path / filename
            if filename.startswith(".") or candidate.is_symlink():
                continue
            if candidate.suffix.casefold() not in COMIC_EXTENSIONS:
                continue
            try:
                relative = candidate.resolve(strict=True).relative_to(root).as_posix()
            except (OSError, ValueError):
                continue
            selected_paths.append(relative)
            if len(selected_paths) > 100:
                break
        if len(selected_paths) > 100:
            break

    if not selected_paths:
        return {"results": [], "total_found": 0, "truncated": False}

    limited_paths = sorted(selected_paths[:100], key=str.casefold)
    result = inspect_mapped_comics(InspectMappedRequest(paths=limited_paths))
    result["total_found"] = len(selected_paths)
    result["truncated"] = len(selected_paths) > 100
    return result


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
