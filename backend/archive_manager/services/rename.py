"""Filename preview and rollback-safe archive rename operations."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from archive_manager.services.application_errors import ApplicationError
from archive_manager.services.archive_inspector import ArchiveInspectionError, inspect_cbr, inspect_cbz
from archive_manager.services.mapped_paths import configured_root, safe_mapped_path

COMIC_EXTENSIONS = {".cbz", ".cbr"}
RENAME_FIELDS = {"series", "year", "volume", "issue", "title", "publisher"}
_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/|?*]')


def _pad_number(value: object, padding: int) -> str:
    if padding not in {0, 2, 3, 4, 5}:
        raise ApplicationError(status_code=400, detail="Number padding must be None or between 2 and 5 digits.")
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
        raise ApplicationError(status_code=400, detail="Use supported filename fields: {series}, {year}, {volume}, {issue}, {title}, {publisher}.")
    if re.search(r"\{[^{}]*\}", re.sub(r"\{(?:series|year|volume|issue|title|publisher)\}", "", template)):
        raise ApplicationError(status_code=400, detail="The filename format contains an unsupported field.")
    rendered = template
    for field, value in values.items():
        rendered = rendered.replace("{" + field + "}", value)
    rendered = re.sub(r"\s+", " ", rendered).strip(" .")
    rendered = _INVALID_FILENAME_CHARS.sub("", rendered).replace("\\", "")
    rendered = re.sub(r"[\x00-\x1f]", "", rendered).strip(" .")
    rendered = re.sub(r"[. ]+$", "", rendered)
    if not rendered:
        raise ApplicationError(status_code=422, detail="The filename format produced an empty name. Check the comic metadata.")
    if rendered in {".", ".."} or len(rendered) > 220:
        raise ApplicationError(status_code=422, detail="The generated filename is invalid or too long.")
    return rendered + source.suffix.lower()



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
        raise ApplicationError(status_code=400, detail="Filename overrides must refer to selected comic paths.")
    for relative in paths:
        source = safe_mapped_path(relative)
        if not source.is_file() or source.suffix.casefold() not in COMIC_EXTENSIONS:
            raise ApplicationError(status_code=400, detail=f"{relative} is not a supported comic archive.")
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



def preview_comic_renames(request: RenameFilesRequest) -> dict[str, Any]:
    """Build a metadata-based rename preview without changing any files."""
    return {"results": _build_rename_preview(request.paths, request.format, request.issue_padding, request.volume_padding, request.filename_overrides)}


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
                raise ApplicationError(status_code=409, detail=f"Destination already exists: {item['new_name']}")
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
            raise ApplicationError(status_code=500, detail="Rename failed. Completed changes were rolled back where possible.") from exc
        renamed = [
            {"old_path": old.relative_to(configured_root()).as_posix(),
             "path": new.relative_to(configured_root()).as_posix()}
            for old, new in completed
        ]
        return {"renamed": renamed, "results": preview, "ok": True}
