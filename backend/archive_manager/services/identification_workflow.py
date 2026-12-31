"""Shared ComicVine identification decisions and metadata proposal rules."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from archive_manager import __version__
from archive_manager.product_identity import PRODUCT_NAME
from archive_manager.services.comicinfo_schema import COMICINFO_SCHEMA_VERSION
from archive_manager.services.identification_matching import (
    normalize_issue_number,
    select_issue_candidate,
    select_series_candidate,
    select_series_from_cross_volume_issues,
)


def build_provenance_note(issue_id: int, volume_id: int) -> str:
    """Build the single ComicForge provenance record for an accepted match."""
    timestamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
    return (
        f"Tagged with {PRODUCT_NAME} {__version__} using info from Comic Vine on {timestamp}. "
        f"[Volume ID {volume_id}] [Issue ID {issue_id}] "
        f"[ComicInfo Schema v{COMICINFO_SCHEMA_VERSION}]"
    )


def build_identified_metadata(
    existing: dict[str, Any],
    volume: dict[str, Any],
    issue: dict[str, Any],
    enriched: dict[str, Any] | None = None,
    match_to_official_series: bool = False,
) -> dict[str, str]:
    """Build the same proposed ComicInfo fields for manual and Auto Run saves.

    The selected ComicVine volume name is proposed in Series by default. When
    match_to_official_series is enabled, Series is left untouched and the matched
    name is proposed in OfficialSeries instead. Notes are replaced, not merged.
    """
    publisher = volume.get("publisher")
    if isinstance(publisher, dict):
        publisher = publisher.get("name")
    fallback = {
        "series": volume.get("name"),
        "issue_number": issue.get("issue_number"),
        "title": issue.get("name"),
        "publisher": publisher,
        "count": volume.get("count_of_issues"),
        "year": str(issue.get("cover_date") or "")[:4],
        "summary": issue.get("deck") or issue.get("description"),
        "web": issue.get("site_detail_url"),
    }
    values: dict[str, str] = {}
    for source in (fallback, enriched or {}):
        for key, value in source.items():
            if value is not None and str(value).strip():
                values[key] = str(value).strip()
    matched_series = str(volume.get("name") or "").strip()
    if matched_series:
        if match_to_official_series:
            values.pop("series", None)
            values["official_series"] = matched_series
        else:
            values["series"] = matched_series

    matched_issue_number = values.get("issue_number")
    if matched_issue_number:
        if match_to_official_series:
            values.pop("issue_number", None)
            values["official_issue"] = matched_issue_number
        else:
            values["issue_number"] = matched_issue_number
    values["notes"] = build_provenance_note(int(issue["id"]), int(volume["id"]))
    return values


def select_series(
    candidates: list[dict[str, Any]], payload: dict[str, Any],
) -> dict[str, Any]:
    """Shared conservative series selection decision."""
    return select_series_candidate(candidates, payload)


def select_issue(
    candidates: list[dict[str, Any]],
    requested_number: str,
    preferred_saved_issue_id: int | None,
    collected_range_hint: bool,
) -> dict[str, Any] | None:
    """Shared conservative issue selection decision."""
    return select_issue_candidate(
        candidates, requested_number, preferred_saved_issue_id, collected_range_hint,
    )


def cross_volume_search_candidates(
    candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return the bounded, title-qualified series set for cross-volume issue checks."""
    eligible: list[dict[str, Any]] = []
    for candidate in candidates:
        evidence = candidate.get("evidence") or []
        title = next((item for item in evidence if item.get("code") == "series_title"), None)
        publisher_conflict = any(
            item.get("code") == "publisher" and item.get("status") == "conflict"
            for item in evidence
        )
        if title and title.get("status") in {"exact", "close"} and not publisher_conflict:
            eligible.append(candidate)
    return eligible[:20]



def resolve_cross_volume_identification(
    candidates: list[dict[str, Any]],
    issue_number: str,
    year: str | None,
    collected_issue_range: str | None,
    comic_path: str | None,
    search_issues: Any,
) -> dict[str, Any]:
    """Qualify candidate runs, perform one bounded issue batch, and select conservatively.

    The injected search callable keeps provider/API dependencies outside this
    workflow module while giving manual identification and Auto Run one path.
    """
    possible: list[dict[str, Any]] = []
    volume_ids: list[int] = []
    for candidate in cross_volume_search_candidates(candidates):
        raw_id = str((candidate.get("volume") or {}).get("id") or "").rsplit("-", 1)[-1]
        try:
            volume_id = int(raw_id)
        except (TypeError, ValueError):
            continue
        if volume_id <= 0 or volume_id in volume_ids:
            continue
        possible.append(candidate)
        volume_ids.append(volume_id)
        if len(possible) == 20:
            break
    payload = None
    selection = None
    if volume_ids and issue_number and year:
        payload = search_issues(
            volume_ids=volume_ids,
            selection_volumes=possible,
            issue_number=issue_number,
            year=year,
            collected_issue_range=collected_issue_range,
            comic_path=comic_path,
            limit=100,
            max_pages=5,
        )
        selection = payload.get("cross_volume_selection") or select_cross_volume_series(
            possible, payload.get("candidates") or [], issue_number, year,
        )
    return {
        "possible_volumes": possible,
        "issue_payload": payload,
        "selection": selection,
    }


def select_cross_volume_series(
    possible_volumes: list[dict[str, Any]],
    issue_candidates: list[dict[str, Any]],
    requested_issue_number: str,
    issue_year: str | None,
) -> dict[str, Any] | None:
    """Shared cross-volume decision, preserving ambiguity rather than guessing."""
    return select_series_from_cross_volume_issues(
        possible_volumes, issue_candidates, requested_issue_number, issue_year,
    )


def describe_issue_selection(
    candidates: list[dict[str, Any]],
    selected: dict[str, Any] | None,
    requested_number: str,
    preferred_saved_issue_id: int | None,
    collected_range_hint: bool,
) -> str | None:
    """Return the evidence explanation for a selected issue, for the review UI."""
    if selected is None:
        return None
    selected_id = (selected.get("issue") or {}).get("id")
    if preferred_saved_issue_id and str(selected_id) == str(preferred_saved_issue_id):
        return "the verified saved ComicVine issue ID"
    evidence = selected.get("evidence") or []
    if collected_range_hint:
        range_match = any(
            item.get("code") == "contained_issue_range" and item.get("status") == "exact"
            for item in evidence
        )
        count_match = any(
            item.get("code") == "contained_issue_count" and item.get("status") == "match"
            for item in evidence
        )
        cover_match = (selected.get("cover_verification") or {}).get("status") == "match"
        if range_match and cover_match:
            return "the collected-issue range and matching cover"
        if range_match:
            return "the collected-issue range"
        if count_match and cover_match:
            return "the collected-issue count and matching cover"
    exact = [
        item for item in candidates
        if normalize_issue_number((item.get("issue") or {}).get("issue_number"))
        == normalize_issue_number(requested_number)
    ]
    cover_matches = [
        item for item in exact
        if (item.get("cover_verification") or {}).get("status") == "match"
    ]
    if (selected in cover_matches and len(cover_matches) == 1):
        return "the unique exact issue-number match and cover"
    if requested_number and len(exact) == 1:
        return "the unique exact issue-number match"
    return "the strongest available saved-ID, collection, issue-number, and cover evidence"
