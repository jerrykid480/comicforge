"""Conservative grouping of inspected comic files by series evidence.

Grouping is a convenience for batch workflows, not an identification decision.
ComicInfo, filename, and folder evidence remain separately visible so stale
embedded metadata cannot silently override a better filename signal.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import PurePosixPath
import re
from typing import Any

from archive_manager.services.candidate_ranking import normalize_title
from archive_manager.services.filename_parser import parse_comic_filename

_GENERIC_SERIES_RE = re.compile(r"^(?:scan|scanned|image|img|page|comic|untitled)(?:\s*[_-]?\s*[a-z0-9]+)?$", re.IGNORECASE)

_GENERIC_FOLDERS = {
    "comic", "comics", "comic books", "downloads", "library", "manga",
    "new", "new comics", "sorted", "unsorted", "to sort", "unknown",
}


def _folder_series(path: str) -> str | None:
    parts = list(PurePosixPath(path.replace("\\", "/")).parts[:-1])
    for part in reversed(parts):
        value = re.sub(r"\s+", " ", part).strip(" ._-")
        if not value or value.casefold() in _GENERIC_FOLDERS:
            continue
        if re.fullmatch(r"(?:19|20)\d{2}", value) or re.fullmatch(r"(?:v|vol(?:ume)?)\s*\d+", value, re.I):
            continue
        return value
    return None


def _nonempty(value: Any) -> str | None:
    text = str(value or "").strip()
    return text or None


def group_inspected_comics(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Group successful inspections by filename-first series evidence.

    A group is emitted only when at least two files share a normalized series
    key. Filename evidence takes precedence over ComicInfo when they conflict;
    ComicInfo and folder values are retained as corroborating or conflicting
    evidence rather than discarded.
    """
    records: list[dict[str, Any]] = []
    for result in results:
        if not result.get("ok") or not isinstance(result.get("inspection"), dict):
            continue
        inspection = result["inspection"]
        path = str(result.get("path") or inspection.get("path") or inspection.get("filename") or "")
        filename_data = parse_comic_filename(path)
        metadata = inspection.get("metadata") if isinstance(inspection.get("metadata"), dict) else {}
        comicinfo_series = _nonempty(metadata.get("series")) if inspection.get("metadata_source") == "ComicInfo.xml" else None
        filename_series = _nonempty(filename_data.get("series"))
        if filename_series and _GENERIC_SERIES_RE.fullmatch(filename_series.strip()):
            filename_series = None
        folder_series = _folder_series(path)

        # The filename is independent evidence and wins over plausible but
        # potentially stale ComicInfo. If absent, use embedded metadata, then folder.
        chosen = filename_series or comicinfo_series or folder_series
        if not chosen:
            continue
        sources = {
            "filename": filename_series,
            "comicinfo": comicinfo_series,
            "folder": folder_series,
        }
        conflicts = [
            {"source": source, "value": value}
            for source, value in sources.items()
            if value and normalize_title(value) != normalize_title(chosen)
        ]
        records.append({
            "path": path,
            "series": chosen,
            "key": normalize_title(chosen),
            "issue_number": _nonempty(filename_data.get("issue_number")) or _nonempty(metadata.get("issue_number")),
            "year": _nonempty(filename_data.get("year")) or _nonempty(metadata.get("year")),
            "sources": sources,
            "conflicts": conflicts,
        })

    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        if record["key"]:
            buckets[record["key"]].append(record)

    groups = []
    grouped_paths: set[str] = set()
    for key, members in buckets.items():
        if len(members) < 2:
            continue
        name_counts = Counter(member["series"] for member in members)
        display_name = sorted(name_counts, key=lambda name: (-name_counts[name], name.casefold()))[0]
        source_counts = {
            source: sum(1 for member in members if member["sources"][source])
            for source in ("filename", "comicinfo", "folder")
        }
        groups.append({
            "series": display_name,
            "normalized_series": key,
            "file_count": len(members),
            "evidence_counts": source_counts,
            "years": sorted({member["year"] for member in members if member["year"]}),
            "has_conflicting_metadata": any(member["conflicts"] for member in members),
            "files": members,
        })
        grouped_paths.update(member["path"] for member in members)

    groups.sort(key=lambda group: (-group["file_count"], group["series"].casefold()))
    ungrouped = [
        {"path": record["path"], "series": record["series"], "reason": "No second file shared this series key."}
        for record in records if record["path"] not in grouped_paths
    ]
    return {
        "groups": groups,
        "grouped_file_count": len(grouped_paths),
        "ungrouped": ungrouped,
        "unclassified_file_count": sum(
            1 for result in results
            if result.get("ok") and isinstance(result.get("inspection"), dict)
            and not any(record["path"] == str(result.get("path") or "") for record in records)
        ),
    }
