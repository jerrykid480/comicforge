"""Destination preview and rollback-safe mapped-folder move operations."""

from __future__ import annotations

import logging
import os
import stat
from pathlib import Path
from typing import Any

from archive_manager.services.application_errors import ApplicationError
from archive_manager.services.archive_inspector import ArchiveInspectionError, inspect_cbr, inspect_cbz
from archive_manager.services.mapped_paths import configured_root, safe_mapped_path
from archive_manager.services.move_history import get_move_destinations, record_move_destinations, normalize_move_series

logger = logging.getLogger(__name__)
COMIC_EXTENSIONS = {".cbz", ".cbr"}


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
            raise ApplicationError(status_code=400, detail=f"{relative} is not a supported comic archive.")
        if not stat.S_ISREG(source.stat().st_mode):
            raise ApplicationError(status_code=400, detail=f"{relative} is not a regular comic archive.")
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
                raise ApplicationError(status_code=400, detail="Destination must be an existing folder.")
            if source.stat().st_dev != destination_dir.stat().st_dev:
                raise ApplicationError(
                    status_code=400,
                    detail="Source and destination are on different filesystems. Move requires both folders to share a filesystem.",
                )
            target = destination_dir / source.name
            target_relative = target.relative_to(configured_root()).as_posix()
            safe_mapped_path(target_relative, must_exist=False)
        except ApplicationError as exc:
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
                    raise ApplicationError(status_code=409, detail=f"Destination already exists: {destination.name}")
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
            raise ApplicationError(status_code=status_code, detail=detail) from exc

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
