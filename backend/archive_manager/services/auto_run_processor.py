"""Backend Auto Run pipeline, kept in parity with the established frontend rules."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Callable

from fastapi import HTTPException

from archive_manager import __version__
from archive_manager.api.files import InspectMappedRequest, inspect_mapped_comics
from archive_manager.api.providers import (
    IssueMetadataRequest, VolumeIssueSearchRequest, VolumeSearchRequest,
    _build_volume_search_query, get_issue_metadata, search_volume_issues, search_volumes,
)
from archive_manager.product_identity import PRODUCT_NAME
from archive_manager.services.comicinfo_schema import COMICINFO_SCHEMA_VERSION
from archive_manager.services.comicinfo_xml import FIELD_TAGS
from archive_manager.services.identification_matching import (
    select_issue_candidate, select_series_candidate,
    select_series_from_cross_volume_issues,
)
from archive_manager.services.metadata_save import save_comic_metadata, archive_write_lock
from archive_manager.services.mapped_paths import safe_mapped_path
from archive_manager.services.file_fingerprint import file_fingerprint
from archive_manager.services.app_settings import settings_store


def _filename(path: str) -> str:
    return re.split(r"[\\/]", path)[-1]


def _numeric_id(value: Any) -> int | None:
    try:
        return int(str(value or "").rsplit("-", 1)[-1])
    except (TypeError, ValueError):
        return None


def _normalize_notes(notes: Any, product_name: str) -> str:
    escaped = re.escape(product_name)
    pattern = re.compile(
        rf"(\b(?:Tagged\s+(?:with|by|metadata)|Scraped\s+(?:with|by|metadata))"
        rf"\s+(?:with\s+|by\s+)?{escaped})(?:\s+\S+)?"
        rf"(\s+using\s+info\s+from\s+Comic\s*Vine\s+on\s+)"
        r"\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}",
        re.I,
    )
    return pattern.sub(r"\1<version>\2<timestamp>", str(notes or ""))


def _build_notes(issue_id: int, volume_id: int) -> str:
    timestamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
    return (
        f"Tagged with {PRODUCT_NAME} {__version__} using info from Comic Vine on {timestamp}. "
        f"[Volume ID {volume_id}] [Issue ID {issue_id}] "
        f"[ComicInfo Schema v{COMICINFO_SCHEMA_VERSION}]"
    )


def _replace_generated_notes(notes: str, provenance: str) -> str:
    generated = re.compile(
        rf"Tagged\s+with\s+{re.escape(PRODUCT_NAME)}\s+\S+\s+using\s+info"
        r"\s+from\s+Comic\s+Vine\s+on\s+\d{4}-\d{2}-\d{2}\s+"
        r"\d{2}:\d{2}:\d{2}\.\s+\[Volume ID\s+\d+\]\s+"
        r"\[Issue ID\s+\d+\]\s+\[ComicInfo Schema v[^\]]+\]",
        re.I,
    )
    if generated.search(notes):
        return generated.sub(provenance, notes).strip()
    return "\n".join(part for part in (notes.strip(), provenance) if part)


def _proposed_metadata(
    existing: dict[str, Any], volume: dict[str, Any], issue: dict[str, Any],
    enriched: dict[str, Any],
) -> dict[str, str]:
    publisher = volume.get("publisher")
    if isinstance(publisher, dict):
        publisher = publisher.get("name")
    fallback = {
        "series": volume.get("name") if not str(existing.get("series") or "").strip() else None,
        "issue_number": issue.get("issue_number"),
        "title": issue.get("name"),
        "publisher": publisher,
        "count": volume.get("count_of_issues"),
        "year": str(issue.get("cover_date") or "")[:4],
        "summary": issue.get("deck") or issue.get("description"),
        "web": issue.get("site_detail_url"),
    }
    values: dict[str, str] = {}
    for source in (fallback, enriched):
        for key, value in source.items():
            if value is not None and str(value).strip():
                values[key] = str(value).strip()
    provenance = _build_notes(int(issue["id"]), int(volume["id"]))
    values["notes"] = _replace_generated_notes(str(existing.get("notes") or ""), provenance)
    return values


def _compare_metadata(
    baseline: dict[str, Any], proposed: dict[str, str], series_year: Any,
) -> tuple[dict[str, Any], str | None]:
    # Build the complete final metadata object that the XML writer will use.
    # Existing populated values are retained unless verified/enriched metadata
    # supplies a replacement. Blank values are omitted so they cannot erase data.
    updates: dict[str, Any] = {}
    for field in (*FIELD_TAGS, "pages"):
        current = baseline.get(field)
        proposed_value = proposed.get(field)
        value = proposed_value if proposed_value is not None and str(proposed_value).strip() else current
        if isinstance(value, str):
            if value.strip():
                updates[field] = value.strip()
        elif value is not None:
            updates[field] = value
    year = str(series_year or "").strip() or None
    return updates, year


def process_auto_run_item(
    job: dict[str, Any], item: dict[str, Any],
    progress_callback: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Identify and optionally save one archive using the existing provider pipeline."""
    path = item["path"]
    archive_path = safe_mapped_path(path)
    if not archive_path.is_file():
        return {"status": "failed", "error": "The comic archive is no longer available."}
    queued_fingerprint = item.get("file_fingerprint")
    activity: list[str] = []

    def log(message: str) -> None:
        activity.append(message)
        if progress_callback is not None:
            progress_callback(message)

    # Keep inspection and fingerprint capture in one archive-write critical
    # section. Otherwise a manual save could replace the archive between the
    # inspection read and stat, pairing stale metadata with a new fingerprint.
    with archive_write_lock():
        # Validate the queued archive state only after acquiring the same lock
        # used by manual metadata saves. This closes the gap where a manual save
        # could occur after an earlier stat but before this critical section.
        if queued_fingerprint:
            locked_fingerprint = file_fingerprint(archive_path)
            if locked_fingerprint != queued_fingerprint:
                return {
                    "status": "failed",
                    "error": "The comic changed after Auto Run was queued. No changes were made.",
                }
        inspection_result = inspect_mapped_comics(InspectMappedRequest(paths=[path]))
        inspected = inspection_result.get("results", [{}])[0]
        if not inspected.get("ok"):
            return {"status": "failed", "error": inspected.get("error") or "Comic inspection failed.",
                    "result": {"activity": activity}}
        inspection = inspected["inspection"]
        # Inspection may perform the existing legacy-metadata migration. Treat
        # that application-owned migration as the new baseline for later checks.
        processing_fingerprint = file_fingerprint(archive_path)
    baseline = inspection.get("metadata") or {}
    snapshot = item.get("snapshot") or {}
    existing = snapshot.get("startingMetadata")
    if existing is None:
        existing = baseline
    series_year = snapshot.get("startingSeriesYear")
    if series_year is None:
        series_year = existing.get("series_year")
    base_name = re.sub(r"\.(?:cbz|cbr)$", "", _filename(path), flags=re.I)
    query = str(existing.get("series") or "").strip() or base_name
    raw_issue = str(existing.get("issue_number") or "").strip()
    collected_range = bool(re.fullmatch(r"\d+(?:\.\d+)?\s*-\s*\d+(?:\.\d+)?", raw_issue))
    issue_number = "" if collected_range else raw_issue
    issue_year = str(existing.get("year") or "").strip()
    log(f"Searching ComicVine for series: {query}")

    job_options = job.get("options") or {}
    include_title_in_query = job_options.get("include_title_in_query")
    if not isinstance(include_title_in_query, bool):
        settings, _ = settings_store.read()
        include_title_in_query = settings.get("comicvine_search_include_title", True) is not False
    provider_query = _build_volume_search_query(
        query,
        existing.get("title") if include_title_in_query else None,
        existing.get("year") if existing.get("title") else None,
    )
    search_payload = search_volumes(VolumeSearchRequest(
        query=query, provider_query=provider_query,
        publisher=existing.get("publisher"), year=existing.get("year"),
        series_year=series_year, title=existing.get("title"), writer=existing.get("writer"),
        format=existing.get("format"), notes=existing.get("notes"), comic_path=path,
        issue_number=issue_number or None, force_search=False, use_filename_parser=False,
        max_pages=5,
    ))
    candidates = search_payload.get("candidates") or []
    for warning in search_payload.get("warnings") or []:
        log("Warning: " + str(warning))
    if not candidates:
        return {"status": "unmatched", "result": {"activity": activity + ["No ComicVine series candidates were returned."]}}

    selection = select_series_candidate(candidates, search_payload)
    volume = (selection.get("candidate") or {}).get("volume")
    if volume:
        log(f"Selected series {volume.get('name')} using {selection['reason']}.")
    elif issue_number and issue_year:
        possible = []
        for candidate in candidates:
            evidence = candidate.get("evidence") or []
            title = next((entry for entry in evidence if entry.get("code") == "series_title"), None)
            publisher_conflict = any(
                entry.get("code") == "publisher" and entry.get("status") == "conflict"
                for entry in evidence
            )
            if title and title.get("status") in {"exact", "close"} and not publisher_conflict:
                possible.append(candidate)
        possible = possible[:20]
        if possible:
            log(f"Series ranking is ambiguous. Checking issue and cover across {len(possible)} likely series runs.")
            cross_payload = search_volume_issues(VolumeIssueSearchRequest(
                volume_ids=[int(candidate["volume"]["id"]) for candidate in possible],
                issue_number=issue_number, year=issue_year,
                collected_issue_range=raw_issue if collected_range else None,
                comic_path=path, limit=100, max_pages=5,
            ))
            cross = select_series_from_cross_volume_issues(
                possible, cross_payload.get("candidates") or [], issue_number, issue_year,
            )
            if cross:
                volume = cross["volume"]
                log(f"Selected {volume.get('name')} using cross-series issue and cover evidence.")
    if not volume:
        log("Series match is ambiguous or lacks sufficient evidence. No changes were made.")
        return {"status": "unmatched", "result": {"activity": activity}}

    saved_resolution = search_payload.get("saved_issue_resolution") or {}
    saved_issue = saved_resolution.get("issue") or {}
    saved_volume = saved_resolution.get("volume") or {}
    preferred_saved_id = (
        int(saved_issue["id"])
        if search_payload.get("saved_id_verification", {}).get("verified")
        and saved_issue.get("id")
        and _numeric_id(saved_volume.get("id") or (saved_issue.get("volume") or {}).get("id")) == _numeric_id(volume.get("id"))
        else None
    )
    log(f"Loading the complete issue list for {volume.get('name')}.")
    issue_payload = search_volume_issues(VolumeIssueSearchRequest(
        volume_id=int(volume["id"]), issue_number=issue_number or None,
        collected_issue_range=raw_issue if collected_range else None,
        comic_path=path, limit=100, max_pages=100,
    ))
    issue_candidates = issue_payload.get("candidates") or []
    if issue_payload.get("pagination_complete") is False:
        log("ComicVine reached its result limit before the full issue list was retrieved.")
    log(f"Loaded {len(issue_candidates)} verified issue record(s).")
    chosen = select_issue_candidate(issue_candidates, issue_number, preferred_saved_id, collected_range)
    if not chosen or not chosen.get("issue"):
        log("No single issue has sufficiently strong saved-ID, collection, cover, or issue-number evidence. No changes were made.")
        return {"status": "unmatched", "result": {"activity": activity}}

    issue = chosen["issue"]
    log(f"Selected issue #{issue.get('issue_number', '?')} ({issue.get('id')}).")
    log("Retrieving full issue metadata and creator credits.")
    enriched: dict[str, Any] = {}
    try:
        metadata_payload = get_issue_metadata(IssueMetadataRequest(
            issue_id=int(issue["id"]), existing_metadata=existing,
        ))
        enriched = metadata_payload.get("metadata") or {}
    except Exception as exc:
        log("Creator enrichment was unavailable. Continuing with verified issue metadata: " + str(exc))

    proposed = _proposed_metadata(existing, volume, issue, enriched)
    updates, proposed_series_year = _compare_metadata(
        baseline, proposed,
        series_year or volume.get("start_year") or baseline.get("series_year"),
    )
    has_metadata_xml = inspection.get("metadata_source") == "ComicInfo.xml"
    filename_derived_fields = set(inspection.get("filename_derived_fields") or [])
    needs_filename_fields_saved = bool(filename_derived_fields.intersection(updates))
    metadata_changed = any(
        (
            _normalize_notes(baseline.get(field), PRODUCT_NAME)
            if field == "notes" else str(baseline.get(field) or "").strip()
        ) != (
            _normalize_notes(value, PRODUCT_NAME)
            if field == "notes" else str(value or "").strip()
        )
        for field, value in updates.items()
    )
    if not updates or (has_metadata_xml and not metadata_changed and not needs_filename_fields_saved):
        log("No meaningful metadata differences were found. The archive was left untouched.")
        return {"status": "unchanged", "result": {"activity": activity}}
    log(f"Found {len(updates)} metadata field change(s).")
    options = job.get("options") or {}
    if options.get("dry_run"):
        log("Dry Run: changes identified, no archive writes were performed.")
        return {"status": "unchanged", "result": {"outcome": "changes", "activity": activity,
                                                     "proposed_updates": updates,
                                                     "series_year": proposed_series_year}}
    with archive_write_lock():
        current_fingerprint = file_fingerprint(archive_path)
        if current_fingerprint != processing_fingerprint:
            return {"status": "failed", "error": "The comic changed while Auto Run was identifying it. No changes were made.",
                    "result": {"activity": activity}}
        log("Saving metadata to the comic archive.")
        try:
            saved = save_comic_metadata(path, updates, proposed_series_year)
        except HTTPException:
            raise
    if not saved.get("inspection"):
        raise RuntimeError("Save completed without returning the updated inspection.")
    log("Metadata saved and archive verification completed.")
    return {"status": "saved", "result": {
        "activity": activity, "path": saved.get("path", path),
        "inspection": saved.get("inspection"), "converted_from_cbr": saved.get("converted_from_cbr", False),
    }}
