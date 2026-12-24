"""Automatic identification decision helpers shared by background workflows.

These functions intentionally mirror the existing frontend decision rules. Keep
thresholds and evidence precedence aligned with frontend/src/shared/identificationMatching.ts.
"""
from __future__ import annotations

import math
import re
from typing import Any


_MISSING = object()


def _js_number(value: Any = _MISSING) -> float:
    """Approximate JavaScript Number() for the scalar ID/score values used here."""
    if value is _MISSING:
        return math.nan
    if value is None:
        return 0.0
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, str) and not value.strip():
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return math.nan


def _same_number(left: Any, right: Any) -> bool:
    return _js_number(left) == _js_number(right)


def _evidence(candidate: dict[str, Any]) -> list[dict[str, Any]]:
    value = candidate.get("evidence")
    return value if isinstance(value, list) else []


def select_series_candidate(
    candidates: list[dict[str, Any]],
    payload: dict[str, Any],
    allow_composite: bool = False,
) -> dict[str, Any]:
    """Select a single unambiguous series candidate using existing frontend rules."""
    saved_resolution = payload.get("saved_issue_resolution") or {}
    saved_issue = saved_resolution.get("issue") or {}
    saved_volume = saved_resolution.get("volume") or {}
    saved_volume_id_raw = saved_volume.get("id", _MISSING)
    if saved_volume_id_raw is _MISSING or saved_volume_id_raw is None:
        saved_issue_volume = saved_issue.get("volume") or {}
        saved_volume_id_raw = saved_issue_volume.get("id", _MISSING)
    saved_volume_id = _js_number(saved_volume_id_raw)
    verification = payload.get("saved_id_verification") or {}
    if payload.get("search_skipped_for_verified_saved_id") and verification.get("verified"):
        saved = next(
            (
                candidate for candidate in candidates
                if _js_number((candidate.get("volume") or {}).get("id", _MISSING)) == saved_volume_id
            ),
            None,
        )
        if saved is not None:
            return {
                "candidate": saved,
                "reason": "verified saved ComicVine ID and cover",
            }

    filename_ids = {
        _js_number(value) for value in (payload.get("filename_candidate_ids") or [])
    }
    eligible: list[dict[str, Any]] = []
    for candidate in candidates:
        volume = candidate.get("volume") or {}
        if payload.get("deep_search_triggered") and (
            not filename_ids or _js_number(volume.get("id", _MISSING)) not in filename_ids
        ):
            continue
        evidence = _evidence(candidate)
        title = next((item for item in evidence if item.get("code") == "series_title"), None)
        title_status = title.get("status") if title else None
        title_supported = title_status in {"exact", "close"} or (
            allow_composite and title_status == "composite"
        )
        conflict = any(
            (item.get("code") == "publisher" and item.get("status") == "conflict")
            or (item.get("code") == "start_year" and item.get("status") == "conflict")
            for item in evidence
        )
        if title_supported and not conflict and _js_number(candidate.get("score", _MISSING)) >= 50:
            eligible.append(candidate)

    first = eligible[0] if eligible else None
    second = eligible[1] if len(eligible) > 1 else None
    if first is not None and (
        second is None
        or _js_number(first.get("score", _MISSING)) - _js_number(second.get("score", _MISSING)) >= 15
    ):
        return {
            "candidate": first,
            "reason": "clear title, publisher, and year evidence",
        }
    return {"candidate": None, "reason": "series candidates remain ambiguous"}


def normalize_issue_number(value: Any) -> str:
    raw = str(value if value is not None else "").strip().lower()
    match = re.match(r"^0*(\d+)(?:\.(\d+))?([a-z]{0,3})$", raw, flags=re.IGNORECASE)
    if not match:
        return raw
    integer = str(int(match.group(1)))
    decimal = f".{match.group(2)}" if match.group(2) is not None else ""
    suffix = match.group(3).lower()
    return integer + decimal + suffix


def select_issue_candidate(
    candidates: list[dict[str, Any]],
    requested_number: str,
    preferred_saved_issue_id: int | None,
    collected_range_hint: bool,
) -> dict[str, Any] | None:
    """Select an issue while preserving saved-ID, cover, and collection precedence."""
    saved_matches = (
        [
            candidate for candidate in candidates
            if _same_number(
                (candidate.get("issue") or {}).get("id", _MISSING),
                preferred_saved_issue_id,
            )
        ]
        if preferred_saved_issue_id
        else []
    )
    if len(saved_matches) == 1:
        return saved_matches[0]
    if len(saved_matches) > 1:
        return None

    requested = str(requested_number or "").strip()
    exact = (
        [
            candidate for candidate in candidates
            if normalize_issue_number((candidate.get("issue") or {}).get("issue_number"))
            == normalize_issue_number(requested_number)
        ]
        if requested
        else []
    )
    covers = [
        candidate for candidate in exact
        if (candidate.get("cover_verification") or {}).get("status") == "match"
    ]
    range_matches = (
        [
            candidate for candidate in candidates
            if any(
                item.get("code") == "contained_issue_range" and item.get("status") == "exact"
                for item in _evidence(candidate)
            )
        ]
        if collected_range_hint else []
    )
    count_matches = (
        [
            candidate for candidate in candidates
            if any(
                item.get("code") == "contained_issue_count" and item.get("status") == "match"
                for item in _evidence(candidate)
            )
        ]
        if collected_range_hint else []
    )
    range_covers = [
        candidate for candidate in range_matches
        if (candidate.get("cover_verification") or {}).get("status") == "match"
    ]
    count_covers = [
        candidate for candidate in count_matches
        if (candidate.get("cover_verification") or {}).get("status") == "match"
    ]
    if len(range_covers) == 1:
        return range_covers[0]
    if len(range_covers) > 1:
        return None
    if len(range_matches) == 1 and (
        (range_matches[0].get("cover_verification") or {}).get("status") != "mismatch"
    ):
        return range_matches[0]
    if len(range_matches) > 1:
        return None
    if len(count_covers) == 1:
        return count_covers[0]
    if len(covers) == 1:
        return covers[0]
    if len(covers) > 1:
        return None
    if requested and len(exact) == 1 and (
        (exact[0].get("cover_verification") or {}).get("status") != "mismatch"
    ):
        return exact[0]
    return None


def filename_publication_year(path: str | None) -> str | None:
    filename = re.split(r"[\\/]", str(path or ""))[-1]
    years = list(re.finditer(r"\b((?:19|20)\d{2})\b", filename))
    if not years:
        return None
    issue = re.search(
        r"#\s*-?\d+(?:\.\d+)?(?:-\d+)?[A-Za-z]{0,3}"
        r"|(?:^|[\s._-])\d{1,3}(?:\.\d+)?(?:-\d+)?[A-Za-z]{0,3}(?=\s*(?:\(|\[|\.))",
        filename,
        flags=re.IGNORECASE,
    )
    if issue is None:
        return years[-1].group(1)
    issue_index = issue.start()
    years_after_issue = [match for match in years if match.start() > issue_index]
    return years_after_issue[-1].group(1) if years_after_issue else None


def _volume_id_from_issue(issue: dict[str, Any]) -> float:
    raw = (issue.get("volume") or {}).get("id")
    # The TypeScript implementation applies String(id ?? "") before Number().
    value = "" if raw is None else str(raw)
    return _js_number(value.split("-")[-1])


def select_series_from_cross_volume_issues(
    possible_volumes: list[dict[str, Any]],
    issue_candidates: list[dict[str, Any]],
    requested_issue_number: str,
    issue_year: str | None,
) -> dict[str, Any] | None:
    """Resolve a series from issue matches across volumes without guessing ties."""
    volumes_by_id = {
        _js_number((candidate.get("volume") or {}).get("id", _MISSING)):
            (candidate.get("volume") or {})
        for candidate in possible_volumes
    }
    exact = [
        item for item in issue_candidates
        if normalize_issue_number((item.get("issue") or {}).get("issue_number"))
        == normalize_issue_number(requested_issue_number)
    ]
    year_matches = (
        [
            item for item in exact
            if str((item.get("issue") or {}).get("cover_date") or "")[:4] == issue_year
        ]
        if issue_year else exact
    )
    matches: list[dict[str, Any]] = []
    for item in exact:
        issue = item.get("issue") or {}
        volume_id = _volume_id_from_issue(issue)
        volume = volumes_by_id.get(volume_id)
        if volume is None:
            continue
        matches.append({
            "volume": volume,
            "candidates": [
                candidate for candidate in issue_candidates
                if _volume_id_from_issue(candidate.get("issue") or {}) == volume_id
            ],
            "issue": issue,
            "coverMatch": (item.get("cover_verification") or {}).get("status") == "match",
            "yearMatch": any(
                _same_number((match.get("issue") or {}).get("id", _MISSING), issue.get("id", _MISSING))
                for match in year_matches
            ),
        })

    cover_matches = [item for item in matches if item["coverMatch"]]
    dated_matches = [item for item in matches if item["yearMatch"]]
    if len(cover_matches) == 1:
        return cover_matches[0]
    if not cover_matches and len(dated_matches) == 1:
        return dated_matches[0]
    if not cover_matches and not issue_year and len(matches) == 1:
        return matches[0]
    return None
