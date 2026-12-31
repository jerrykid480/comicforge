"""Durable Auto Run execution using the shared backend identification workflow."""
from __future__ import annotations

import re
from typing import Any, Callable


from archive_manager.services.identification_engine import (
    IssueMetadataRequest, VolumeIssueSearchRequest, VolumeSearchRequest,
    _build_volume_search_query, get_issue_metadata, search_volume_issues, search_volumes,
)
from archive_manager.services.application_errors import ApplicationError
from archive_manager.services.identification_workflow import (
    build_identified_metadata, resolve_cross_volume_identification, select_issue, select_series,
)
from archive_manager.services.metadata_comparison import build_metadata_updates, compare_metadata
from archive_manager.services.metadata_contract import FIELD_TAGS
from archive_manager.services.metadata_save import save_comic_metadata, archive_write_lock
from archive_manager.services.mapped_paths import safe_mapped_path
from archive_manager.services.file_fingerprint import file_fingerprint
from archive_manager.services.app_settings import settings_store
from archive_manager.services.comicvine import comicvine_progress_callback


def _filename(path: str) -> str:
    return re.split(r"[\\/]", path)[-1]


def _numeric_id(value: Any) -> int | None:
    try:
        return int(str(value or "").rsplit("-", 1)[-1])
    except (TypeError, ValueError):
        return None


def _process_auto_run_item(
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

    snapshot = item.get("snapshot") or {}
    baseline = snapshot.get("startingMetadata")
    if not isinstance(baseline, dict):
        return {"status": "failed", "error": "The Auto Run job is missing its inspected ComicRecord metadata. Reopen or re-add the comic."}
    inspection_context = snapshot.get("inspectionContext")
    if (
        not isinstance(inspection_context, dict)
        or "metadataSource" not in inspection_context
        or not isinstance(inspection_context.get("filenameDerivedFields"), list)
    ):
        return {"status": "failed", "error": "The Auto Run job is missing valid ComicRecord inspection context. Reopen or re-add the comic."}
    if not queued_fingerprint:
        return {"status": "failed", "error": "The Auto Run job is missing its original archive fingerprint. Reopen or re-add the comic."}

    # The ComicRecord snapshot is the metadata source of truth. The archive is
    # checked only for external changes, never inspected to rebuild metadata.
    with archive_write_lock():
        if file_fingerprint(archive_path) != queued_fingerprint:
            return {
                "status": "failed",
                "error": "The comic changed after Auto Run was queued. No changes were made.",
            }
    processing_fingerprint = queued_fingerprint
    existing = baseline
    series_year = snapshot.get("startingSeriesYear")
    base_name = re.sub(r"\.(?:cbz|cbr)$", "", _filename(path), flags=re.I)
    query = str(existing.get("official_series") or "").strip() or str(existing.get("series") or "").strip() or base_name
    raw_issue = str(existing.get("issue_number") or "").strip()
    official_issue = str(existing.get("official_issue") or "").strip()
    collected_range = bool(re.fullmatch(r"\d+(?:\.\d+)?\s*-\s*\d+(?:\.\d+)?", raw_issue))
    issue_number = official_issue or ("" if collected_range else raw_issue)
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

    selection = select_series(candidates, search_payload)
    volume = (selection.get("candidate") or {}).get("volume")
    if volume:
        log(f"Selected series {volume.get('name')} using {selection['reason']}.")
    elif issue_number and issue_year:
        cross_result = resolve_cross_volume_identification(
            candidates, issue_number, issue_year,
            raw_issue if collected_range else None, path,
            lambda **values: search_volume_issues(VolumeIssueSearchRequest(**values)),
        )
        possible = cross_result["possible_volumes"]
        if possible:
            log(f"Series ranking is ambiguous. Checking issue and cover across {len(possible)} likely series runs.")
        cross = cross_result["selection"]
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
        preferred_saved_issue_id=preferred_saved_id,
    ))
    issue_candidates = issue_payload.get("candidates") or []
    if issue_payload.get("pagination_complete") is False:
        log("ComicVine reached its result limit before the full issue list was retrieved.")
    log(f"Loaded {len(issue_candidates)} verified issue record(s).")
    chosen = issue_payload.get("automatic_selection") or select_issue(
        issue_candidates, issue_number, preferred_saved_id, collected_range,
    )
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
            selected_volume=volume, selected_issue=issue,
        ))
        enriched = metadata_payload.get("metadata") or {}
        if metadata_payload.get("enrichment_error"):
            log("Creator enrichment was unavailable. Continuing with verified issue metadata: "
                + str(metadata_payload["enrichment_error"]))
    except Exception as exc:
        log("Creator enrichment was unavailable. Continuing with verified issue metadata: " + str(exc))

    match_to_official_series = settings_store.read()[0].get("comicvine_match_to_official_series", False) is True
    proposed = build_identified_metadata(
        existing, volume, issue, enriched,
        match_to_official_series=match_to_official_series,
    )
    if enriched.get("notes"):
        proposed["notes"] = str(enriched["notes"]).strip()
    updates, proposed_series_year = build_metadata_updates(
        baseline, proposed,
        series_year if series_year is not None else volume.get("start_year"),
    )
    has_metadata_xml = inspection_context.get("metadataSource") == "ComicInfo.xml"
    comparison = compare_metadata(
        baseline, updates, set(inspection_context.get("filenameDerivedFields") or []),
    )
    needs_filename_fields_saved = comparison["needs_filename_fields_saved"]
    metadata_changed = comparison["has_changes"]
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
        complete_metadata: dict[str, object | None] = {
            field: baseline.get(field) for field in FIELD_TAGS
        }
        complete_metadata.update({
            field: value for field, value in updates.items() if field in FIELD_TAGS
        })
        complete_metadata["pages"] = baseline.get("pages")
        try:
            saved = save_comic_metadata(path, complete_metadata, proposed_series_year)
        except ApplicationError:
            raise
    if not saved.get("inspection"):
        raise RuntimeError("Save completed without returning the updated inspection.")
    log("Metadata saved and archive verification completed.")
    return {"status": "saved", "result": {
        "activity": activity, "path": saved.get("path", path),
        "inspection": saved.get("inspection"), "converted_from_cbr": saved.get("converted_from_cbr", False),
    }}


def process_auto_run_item(
    job: dict[str, Any], item: dict[str, Any],
    progress_callback: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Run one item while forwarding provider quota waits to job activity."""
    with comicvine_progress_callback(progress_callback):
        return _process_auto_run_item(job, item, progress_callback)
