"""ComicVine search and saved-ID resolution endpoints."""
from __future__ import annotations

import os
import re
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request as UrlRequest, urlopen

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from comicsmith.api.cache import cache_store
from comicsmith.services.candidate_ranking import infer_publication_format, rank_volume_candidates
from comicsmith.services.archive_inspector import extract_cover_preview
from comicsmith.services.cover_hash import compute_cover_hashes, compute_cover_hash_variants, hamming_distance
from comicsmith.api.files import _safe_path
from comicsmith.services.comicvine import ComicVineClient, ComicVineError, comicvine_usage
from comicsmith.services.filename_parser import parse_comic_filename
from comicsmith.services.identification_history import find_series as find_identified_series, mark_series_used, update_series_start_year
from comicsmith.services.collected_edition_numbering import parse_collected_issue_range
from comicsmith.services.collection_candidate_evidence import (
    CollectionCandidate, compare_collection_candidate, extract_collection_issue_count, extract_contained_issue_range,
)
from comicsmith.services.comicvine_notes import (
    extract_comicvine_issue_ids, extract_comicvine_volume_ids, parse_comicvine_note_entries,
)

router = APIRouter(prefix="/api/providers/comicvine", tags=["metadata providers"])


class VolumeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    publisher: str | None = Field(default=None, max_length=120)
    year: str | None = Field(default=None, max_length=8)
    series_year: str | None = Field(default=None, max_length=8)
    notes: str | None = Field(default=None, max_length=20_000)
    comic_path: str | None = Field(default=None, max_length=2_000)
    issue_number: str | None = Field(default=None, max_length=32)
    limit: int = Field(default=100, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=400)
    force_search: bool = False
    max_pages: int = Field(default=5, ge=1, le=5)


class IssueMetadataRequest(BaseModel):
    issue_id: int = Field(ge=1, le=2_147_483_647)


_COMICINFO_CREDIT_ROLES = {
    "writer": ("writer",),
    "co writer": ("writer",),
    "penciler": ("penciller",),
    "penciller": ("penciller",),
    "pencils": ("penciller",),
    "artist": ("penciller", "inker"),
    "inker": ("inker",),
    "inks": ("inker",),
    "colorist": ("colorist",),
    "colourist": ("colorist",),
    "colorer": ("colorist",),
    "letterer": ("letterer",),
    "letters": ("letterer",),
    "editor": ("editor",),
    "cover": ("cover_artist",),
    "cover artist": ("cover_artist",),
    "cover penciler": ("cover_artist",),
    "cover penciller": ("cover_artist",),
    "cover inker": ("cover_artist",),
    "cover colorist": ("cover_artist",),
    "cover colourist": ("cover_artist",),
}


def _credit_name(person: Any) -> str | None:
    if not isinstance(person, dict):
        return None
    name = person.get("name")
    return str(name).strip() if name and str(name).strip() else None


def _comicvine_issue_to_comicinfo(issue: dict[str, Any]) -> dict[str, str]:
    """Map ComicVine issue/volume/person-credit data to ComicInfo v2.0 field keys."""
    metadata: dict[str, str] = {}
    volume = issue.get("volume") if isinstance(issue.get("volume"), dict) else {}
    publisher = volume.get("publisher")
    publisher_name = publisher.get("name") if isinstance(publisher, dict) else publisher
    values = {
        "series": volume.get("name"),
        "issue_number": issue.get("issue_number"),
        "title": issue.get("name"),
        "publisher": publisher_name,
        "summary": issue.get("deck") or issue.get("description"),
        "web": issue.get("site_detail_url"),
    }
    date = str(issue.get("cover_date") or "")
    if len(date) >= 4 and date[:4].isdigit():
        values["year"] = date[:4]
    if len(date) >= 7 and date[5:7].isdigit():
        values["month"] = str(int(date[5:7]))
    if len(date) >= 10 and date[8:10].isdigit():
        values["day"] = str(int(date[8:10]))
    for field, value in values.items():
        if value is not None and str(value).strip():
            metadata[field] = str(value).strip()

    credits: dict[str, list[str]] = {}
    raw_credits = issue.get("person_credits")
    if isinstance(raw_credits, list):
        for credit in raw_credits:
            if not isinstance(credit, dict):
                continue
            role = credit.get("role")
            if isinstance(role, dict):
                role = role.get("name")
            name = _credit_name(credit)
            if not name:
                continue
            # ComicVine may return comma-separated roles for one person.
            for raw_role in str(role or "").split(","):
                normalized_role = " ".join(raw_role.casefold().replace("_", " ").replace("-", " ").split())
                fields = _COMICINFO_CREDIT_ROLES.get(normalized_role, ())
                for field in fields:
                    if name not in credits.setdefault(field, []):
                        credits[field].append(name)
    for field, names in credits.items():
        metadata[field] = ", ".join(names)

    for source_key, target_key in (
        ("character_credits", "characters"),
        ("team_credits", "teams"),
        ("location_credits", "locations"),
    ):
        records = issue.get(source_key)
        names = []
        if isinstance(records, list):
            for record in records:
                name = _credit_name(record)
                if name and name not in names:
                    names.append(name)
        if names:
            metadata[target_key] = ", ".join(names)

    story_arcs = issue.get("story_arc_credits")
    if isinstance(story_arcs, list):
        arc_names = []
        for record in story_arcs:
            name = _credit_name(record)
            if name and name not in arc_names:
                arc_names.append(name)
        if arc_names:
            metadata["story_arc"] = ", ".join(arc_names)
    if "story_arc" not in metadata:
        story_arc = issue.get("story_arc")
        if isinstance(story_arc, dict):
            story_arc = story_arc.get("name")
        if story_arc and str(story_arc).strip():
            metadata["story_arc"] = str(story_arc).strip()
    return metadata


class VolumeIssueSearchRequest(BaseModel):
    volume_id: int | None = Field(default=None, ge=1, le=2_147_483_647)
    volume_ids: list[int] | None = Field(default=None, min_length=1, max_length=20)
    issue_number: str | None = Field(default=None, max_length=32)
    year: str | None = Field(default=None, max_length=8)
    collected_issue_range: str | None = Field(default=None, max_length=32)
    limit: int = Field(default=100, ge=1, le=100)
    max_pages: int = Field(default=5, ge=1, le=5)
    comic_path: str | None = Field(default=None, max_length=2_000)


def _candidate(item: Any) -> bool:
    return isinstance(item, dict) and item.get("id") is not None


def _normalize_issue_number(value: Any) -> str:
    """Compare numeric issue values without treating filename padding as significant."""
    raw = str(value or "").strip().casefold()
    match = re.fullmatch(r"0*(\d+)(?:\.(\d+))?([a-z]{0,3})", raw)
    if not match:
        return raw
    whole, fraction, suffix = match.groups()
    normalized = str(int(whole))
    if fraction is not None:
        normalized += "." + fraction
    return normalized + suffix


_COMICVINE_IMAGE_HOSTS = {"comicvine.gamespot.com", "static.comicvine.com", "comicvine1.cbsistatic.com"}


def _issue_cover_image_urls(issue: dict[str, Any]) -> list[str]:
    """Return trusted primary and associated ComicVine image URLs, without duplicates."""
    urls: list[str] = []
    image = issue.get("image")
    if isinstance(image, dict):
        for key in ("original_url", "medium_url", "small_url"):
            value = image.get(key)
            if isinstance(value, str):
                urls.append(value)
    associated = issue.get("associated_images")
    if isinstance(associated, list):
        for item in associated:
            if isinstance(item, dict) and isinstance(item.get("original_url"), str):
                urls.append(item["original_url"])
    trusted: list[str] = []
    for value in urls:
        parsed = urlparse(value)
        host = (parsed.hostname or "").casefold()
        if parsed.scheme == "https" and host in _COMICVINE_IMAGE_HOSTS and value not in trusted:
            trusted.append(value)
    return trusted[:12]


def _compare_issue_cover(local_hashes, issue: dict[str, Any]) -> dict[str, Any]:
    """Compare local pages against the primary cover and up to eleven associated images."""
    if not isinstance(local_hashes, (list, tuple)):
        local_hashes = [local_hashes]
    local_hashes = [item for item in local_hashes if item is not None]
    if not local_hashes:
        return {"status": "unavailable", "reason": "No readable local comic pages were available."}
    image_urls = _issue_cover_image_urls(issue)
    if not image_urls:
        return {"status": "unavailable", "reason": "ComicVine did not provide trusted issue cover images."}
    comparisons = []
    failures = 0
    for image_index, image_url in enumerate(image_urls):
        try:
            request = UrlRequest(image_url, headers={"User-Agent": "ComicSmith/1.1", "Accept": "image/*"})
            with urlopen(request, timeout=12) as response:
                final_host = (urlparse(response.geturl()).hostname or "").casefold()
                if final_host not in _COMICVINE_IMAGE_HOSTS:
                    failures += 1
                    continue
                remote_cover = response.read(8 * 1024 * 1024 + 1)
            if not remote_cover or len(remote_cover) > 8 * 1024 * 1024:
                failures += 1
                continue
            remote_hash = compute_cover_hashes(remote_cover)
            for page_index, local_hash in enumerate(local_hashes):
                phash_distance = hamming_distance(local_hash.perceptual_hash, remote_hash.perceptual_hash)
                dhash_distance = hamming_distance(local_hash.difference_hash, remote_hash.difference_hash)
                comparisons.append((phash_distance + dhash_distance, image_index, page_index, phash_distance, dhash_distance))
        except Exception:
            failures += 1
    if not comparisons:
        return {"status": "unavailable", "reason": "ComicVine cover images could not be downloaded or compared."}
    _, image_index, page_index, phash_distance, dhash_distance = min(comparisons)
    details = {
        "perceptual_distance": phash_distance,
        "difference_distance": dhash_distance,
        "matched_local_page_index": page_index,
        "matched_image_index": image_index,
        "local_pages_compared": len(local_hashes),
        "provider_images_compared": len(image_urls) - failures,
    }
    if any(item[3] <= 12 and item[4] <= 20 for item in comparisons):
        return {"status": "match", "reason": "A primary or associated ComicVine image matches one of the first three local comic pages.", **details}
    if failures == 0 and all(item[3] >= 22 and item[4] >= 26 for item in comparisons):
        return {"status": "mismatch", "reason": "All available ComicVine issue images differ from the first three local comic pages.", **details}
    return {"status": "inconclusive", "reason": "Cover similarity is inconclusive across the available ComicVine images.", **details}

def _local_comic_page_hashes(comic_path: str):
    """Hash the preferred cover and up to two following pages for identification."""
    path = _safe_path(comic_path)
    hashes = []
    with path.open("rb") as stream:
        for page_index in range(3):
            try:
                preview = extract_cover_preview(stream, path.name, page_index=page_index)
                hashes.extend(compute_cover_hash_variants(preview))
            except Exception:
                if page_index == 0:
                    raise
                break
    return hashes


def _verify_saved_issue_cover(comic_path: str, saved_issue: dict[str, Any]) -> dict[str, Any]:
    """Compare the saved ComicVine cover against multiple local archive pages."""
    try:
        return _compare_issue_cover(_local_comic_page_hashes(comic_path), saved_issue)
    except Exception as exc:
        return {"status": "unavailable", "reason": f"Cover verification could not be completed: {type(exc).__name__}."}


def _comicvine_resource_id(value: Any, resource_prefix: str) -> int | None:
    """Normalize ComicVine numeric IDs and prefixed resource IDs."""
    if isinstance(value, bool) or value is None:
        return None
    raw = str(value).strip()
    prefix = f"{resource_prefix}-"
    if raw.startswith(prefix):
        raw = raw[len(prefix):]
    try:
        parsed = int(raw)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


@router.post("/issue-metadata")
def get_issue_metadata(request: IssueMetadataRequest) -> dict[str, Any]:
    """Fetch full ComicVine issue credits and return mapped ComicInfo fields."""
    try:
        client = ComicVineClient(cache=cache_store)
        payload = client.get_issue(request.issue_id)
        issue = payload.get("results")
        if not isinstance(issue, dict):
            raise HTTPException(status_code=404, detail="ComicVine issue was not found.")
        volume = issue.get("volume") if isinstance(issue.get("volume"), dict) else {}
        cover_date = str(issue.get("cover_date") or "")
        return {
            "provider": "ComicVine",
            "issue_id": request.issue_id,
            "series_year": str(volume.get("start_year") or "") or None,
            "issue_year": cover_date[:4] if len(cover_date) >= 4 and cover_date[:4].isdigit() else None,
            "metadata": _comicvine_issue_to_comicinfo(issue),
            "usage": comicvine_usage(),
        }
    except ComicVineError as exc:
        if "not configured" in str(exc).casefold():
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/status")
def comicvine_status() -> dict[str, Any]:
    return {
        "provider": "ComicVine",
        "configured": bool(os.environ.get("COMIC_VINE_API_KEY", "").strip()),
        "credential_source": "container environment",
        "usage": comicvine_usage(),
    }


def _search_relevant_volumes(client, request, previous_volume_id):
    """Fetch at most five pages, stopping when a page loses title relevance."""
    candidates = []
    total_results = None
    pages_fetched = 0
    stopped_for_irrelevance = False
    page_size = request.limit
    for page in range(request.max_pages):
        offset = request.offset + page * page_size
        if offset > 400:
            break
        payload = client.search_volumes(request.query, limit=page_size, offset=offset)
        pages_fetched += 1
        if total_results is None:
            total_results = payload.get("number_of_total_results")
        raw = payload.get("results")
        page_items = [item for item in raw if _candidate(item)] if isinstance(raw, list) else []
        page_ranked = rank_volume_candidates(
            page_items, series=request.query, publisher=request.publisher,
            year=request.series_year, previous_volume_id=previous_volume_id,
        )
        relevant = [
            item for item in page_ranked
            if any(e.code == "series_title" and e.status in ("exact", "close", "partial")
                   for e in item.evidence)
        ]
        # ComicVine search relevance is not consistently ordered across pages.
        # Do not stop on an irrelevant page: a matching series run can appear
        # later in the result set. Keep only title-supported candidates while
        # continuing through the bounded page window.
        relevant_ids = {item.volume.get("id") for item in relevant}
        for item in page_items:
            if item.get("id") in relevant_ids and not any(
                existing.get("id") == item.get("id") for existing in candidates
            ):
                candidates.append(item)
        if len(page_items) < page_size:
            break
        if isinstance(total_results, int) and offset + len(page_items) >= total_results:
            break
    return candidates, {
        "total_results": total_results,
        "page_results": len(candidates),
        "offset": request.offset,
        "pages_fetched": pages_fetched,
        "max_pages": request.max_pages,
        "pagination_stopped_for_irrelevance": stopped_for_irrelevance,
    }



@router.post("/issues")
def search_volume_issues(request: VolumeIssueSearchRequest) -> dict[str, Any]:
    """Find issue records within a user-selected ComicVine volume."""
    try:
        client = ComicVineClient(cache=cache_store)
        requested_volume_ids = sorted(set(request.volume_ids or ([request.volume_id] if request.volume_id else [])))
        if not requested_volume_ids:
            raise HTTPException(status_code=422, detail="At least one ComicVine volume ID is required.")
        if len(requested_volume_ids) > 20:
            raise HTTPException(status_code=422, detail="A maximum of 20 ComicVine volume IDs can be searched at once.")
        matches: list[dict[str, Any]] = []
        total_results = None
        pages_fetched = 0
        excluded_wrong_volume = 0
        excluded_missing_volume = 0
        target = _normalize_issue_number(request.issue_number) if request.issue_number else ""
        wanted_year = (request.year or "").strip()
        pagination_stopped_for_unique_match = False
        for page in range(request.max_pages):
            offset = page * request.limit
            if len(requested_volume_ids) == 1:
                payload = client.list_volume_issues(
                    requested_volume_ids[0], limit=request.limit, offset=offset,
                )
            else:
                payload = client.list_issues_for_volumes(
                    requested_volume_ids, issue_number=request.issue_number,
                    limit=request.limit, offset=offset,
                )
            pages_fetched += 1
            if total_results is None:
                total_results = payload.get("number_of_total_results")
            raw = payload.get("results")
            page_items = [item for item in raw if _candidate(item)] if isinstance(raw, list) else []
            page_matches = []
            for issue in page_items:
                parent = issue.get("volume")
                parent_id = _comicvine_resource_id(
                    parent.get("id") if isinstance(parent, dict) else None, "4050",
                )
                if parent_id is None:
                    excluded_missing_volume += 1
                    continue
                if parent_id not in requested_volume_ids:
                    excluded_wrong_volume += 1
                    continue
                page_matches.append(issue)
            matches.extend(page_matches)

            # A requested issue number needs only enough pages to establish one
            # unambiguous exact candidate. If multiple exact candidates exist,
            # keep paging so year evidence can distinguish them or the user can
            # choose manually. With no requested number, fetch the full list for
            # collected-edition and publication browsing.
            if target:
                exact_so_far = [
                    item for item in matches
                    if _normalize_issue_number(item.get("issue_number")) == target
                ]
                # Do not stop at the first apparently unique match. ComicVine's
                # issue listing is paginated, and duplicate issue numbers can
                # occur later in the same volume. Continue through the bounded
                # page window before declaring the result unique.

            if len(page_items) < request.limit:
                break
            if isinstance(total_results, int) and offset + len(page_items) >= total_results:
                break

        local_cover_hashes = None
        if request.comic_path:
            try:
                local_cover_hashes = _local_comic_page_hashes(request.comic_path)
            except Exception:
                local_cover_hashes = None

        ranked = []
        for issue in matches:
            number = str(issue.get("issue_number") or "").strip()
            cover_date = str(issue.get("cover_date") or "")
            issue_year = cover_date[:4] if len(cover_date) >= 4 else ""
            score = 0
            evidence = []
            if target:
                exact = _normalize_issue_number(number) == target
                score += 60 if exact else -10
                evidence.append({
                    "code": "issue_number", "status": "exact" if exact else "different",
                    "score": 60 if exact else -10, "observed": request.issue_number,
                    "candidate": number, "explanation": "Issue number matches exactly." if exact else "Issue number differs.",
                })
            if wanted_year:
                if issue_year == wanted_year:
                    score += 20
                    evidence.append({"code":"cover_year","status":"match","score":20,"observed":wanted_year,"candidate":issue_year,"explanation":"Issue cover year matches."})
                elif issue_year:
                    score -= 5
                    evidence.append({"code":"cover_year","status":"conflict","score":-5,"observed":wanted_year,"candidate":issue_year,"explanation":"Issue cover year differs."})
                else:
                    evidence.append({"code":"cover_year","status":"unknown","score":0,"observed":wanted_year,"candidate":None,"explanation":"Provider did not supply a cover date."})
            requested_collection_range = parse_collected_issue_range(request.collected_issue_range)
            if requested_collection_range:
                provider_description = " ".join(
                    str(issue.get(key) or "") for key in ("name", "deck", "description")
                )
                provider_collection_range = extract_contained_issue_range(provider_description)
                provider_collection_count = (
                    extract_collection_issue_count(provider_description)
                    if provider_collection_range is None else None
                )
                collection_result = compare_collection_candidate(
                    collected_issue_range=requested_collection_range,
                    candidate=CollectionCandidate(
                        provider_issue_number=number or None,
                        contained_issue_range=provider_collection_range,
                        contained_issue_count=provider_collection_count,
                    ),
                )
                score += collection_result.score
                evidence.extend({
                    "code": item.code,
                    "status": item.status,
                    "score": item.score,
                    "observed": item.observed,
                    "candidate": item.candidate,
                    "explanation": item.explanation,
                } for item in collection_result.evidence)
            is_exact_target = bool(target) and _normalize_issue_number(number) == target
            cover_check = _compare_issue_cover(local_cover_hashes, issue) if local_cover_hashes and is_exact_target else {
                "status": "unavailable", "reason": "Cover comparison is only run for exact issue-number candidates.",
            }
            if cover_check["status"] == "match":
                score += 100
            elif cover_check["status"] == "mismatch":
                score -= 20
            evidence.append({
                "code": "cover_similarity", "status": cover_check["status"],
                "score": 100 if cover_check["status"] == "match" else -20 if cover_check["status"] == "mismatch" else 0,
                "observed": "local archive cover", "candidate": issue.get("id"),
                "explanation": cover_check["reason"],
            })
            ranked.append({"issue": issue, "score": score, "evidence": evidence,
                           "cover_verification": cover_check})
        ranked.sort(key=lambda item: (item["score"], str(item["issue"].get("issue_number") or "")), reverse=True)
        exact_matches = [
            item for item in ranked
            if target and _normalize_issue_number(item["issue"].get("issue_number")) == target
        ]
        # When an issue number is supplied, do not pad the result with other
        # issues from the selected volume. Without a number, keep the full list
        # available for collected-edition browsing.
        candidates = exact_matches if target else ranked
        return {
            "provider": "ComicVine",
            "volume_id": requested_volume_ids[0] if len(requested_volume_ids) == 1 else None,
            "volume_ids": requested_volume_ids,
            "total_results": total_results, "pages_fetched": pages_fetched,
            "excluded_wrong_volume": excluded_wrong_volume,
            "excluded_missing_volume": excluded_missing_volume,
            "exact_match_count": len(exact_matches),
            "pagination_stopped_for_unique_match": pagination_stopped_for_unique_match,
            "candidates": candidates, "usage": comicvine_usage(),
            "scores_are_probabilities": False,
        }
    except ComicVineError as exc:
        if "not configured" in str(exc).casefold():
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/search")
def search_volumes(request: VolumeSearchRequest) -> dict[str, Any]:
    try:
        client = ComicVineClient(cache=cache_store)
        saved_ids = extract_comicvine_issue_ids(request.notes)
        saved_volume_ids = extract_comicvine_volume_ids(request.notes)
        provenance = parse_comicvine_note_entries(request.notes)

        latest_entry = provenance[-1] if provenance else None
        issue_id = latest_entry.issue_id if latest_entry and latest_entry.issue_id else (saved_ids[-1] if saved_ids else None)
        volume_id = latest_entry.volume_id if latest_entry and latest_entry.volume_id else (saved_volume_ids[-1] if saved_volume_ids else None)

        warnings: list[str] = []
        candidates: list[dict[str, Any]] = []
        resolved_saved = None
        saved_volume = None
        saved_id_verification = {
            "status": "not_present" if not (issue_id or volume_id) else "unverified",
            "verified": False,
            "reason": "No saved ComicVine identifier was available." if not (issue_id or volume_id)
                      else "The saved identifier has not passed identity verification.",
        }
        saved_issue_volume_id = None

        # Resolve saved identifiers first, but do not let them bypass the
        # normal search until their series and issue identity agree with the
        # comic's local metadata.
        if issue_id:
            try:
                resolved_saved = client.resolve_saved_issue(issue_id, include_volume_details=False)
                issue_volume = resolved_saved.get("volume")
                if _candidate(issue_volume):
                    saved_issue_volume_id = int(issue_volume["id"])
            except ComicVineError as exc:
                warnings.append(f"Saved ComicVine issue ID {issue_id} could not be verified: {exc}")

        # The issue endpoint already embeds its parent volume (normally ID and
        # name). Use that data for the common saved-Issue-ID path instead of
        # issuing a second /volume request. Publisher/start-year evidence is
        # checked when present, but missing embedded fields remain unknown.
        issue_volume = resolved_saved.get("volume") if isinstance(resolved_saved, dict) else None
        if _candidate(issue_volume) and issue_volume.get("name"):
            saved_volume = issue_volume

        # A standalone saved Volume ID still needs one volume lookup. If the
        # issue response lacks a usable parent volume, enrich it only as a
        # fallback. A matching Issue ID plus embedded parent needs no extra
        # request, even when a separate Volume ID is also saved.
        selected_volume_id = volume_id or saved_issue_volume_id
        needs_volume_lookup = bool(selected_volume_id) and (
            saved_volume is None or (not issue_id and volume_id is not None)
        )
        if needs_volume_lookup:
            try:
                volume_payload = client.get_volume(selected_volume_id)
                resolved_volume = volume_payload.get("results")
                if _candidate(resolved_volume):
                    saved_volume = resolved_volume
                else:
                    warnings.append(f"Saved ComicVine volume ID {selected_volume_id} did not resolve to a volume.")
            except ComicVineError as exc:
                warnings.append(f"Saved ComicVine volume ID {selected_volume_id} could not be verified: {exc}")

        verification_reasons: list[str] = []
        saved_cover_verification = None
        if saved_volume:
            title_evidence = rank_volume_candidates(
                [saved_volume], series=request.query, publisher=request.publisher,
            )[0].evidence
            title_match = next((item for item in title_evidence if item.code == "series_title"), None)
            publisher_match = next((item for item in title_evidence if item.code == "publisher"), None)
            if not title_match or title_match.status not in ("exact", "close"):
                verification_reasons.append("Saved volume title does not strongly match the comic's series.")
            if publisher_match and publisher_match.status == "conflict":
                verification_reasons.append("Saved volume publisher conflicts with the comic's publisher.")

            saved_issue = resolved_saved.get("issue") if isinstance(resolved_saved, dict) else None
            if volume_id and saved_issue_volume_id and volume_id != saved_issue_volume_id:
                verification_reasons.append("Saved Volume ID conflicts with the parent volume of the saved Issue ID.")
            if request.issue_number and isinstance(saved_issue, dict):
                if _normalize_issue_number(saved_issue.get("issue_number")) != _normalize_issue_number(request.issue_number):
                    verification_reasons.append("Saved issue number does not match the comic's issue number.")
            if request.year and isinstance(saved_issue, dict):
                saved_cover_date = str(saved_issue.get("cover_date") or "")
                saved_issue_year = saved_cover_date[:4] if len(saved_cover_date) >= 4 else ""
                if saved_issue_year and saved_issue_year != str(request.year).strip():
                    verification_reasons.append("Saved issue cover year conflicts with the comic's year.")

            if request.comic_path:
                if isinstance(saved_issue, dict):
                    saved_cover_verification = _verify_saved_issue_cover(request.comic_path, saved_issue)
                else:
                    saved_cover_verification = {
                        "status": "unavailable",
                        "reason": "A saved issue ID is required to verify the comic cover.",
                    }
                if saved_cover_verification["status"] != "match":
                    verification_reasons.append(saved_cover_verification["reason"])

            if not verification_reasons:
                saved_id_verification = {
                    "status": "verified",
                    "verified": True,
                    "reason": "Saved ComicVine identity agrees with the supplied series, publisher, and available issue details.",
                }
                candidates.append(saved_volume)
            else:
                saved_id_verification = {
                    "status": "mismatch",
                    "verified": False,
                    "reason": " ".join(verification_reasons),
                }
                warnings.extend(verification_reasons)
        elif issue_id or volume_id:
            saved_id_verification = {
                "status": "unverified",
                "verified": False,
                "reason": "The saved ComicVine identifier could not be resolved to a verifiable volume.",
            }

        # Only a verified saved identity may skip broad search or influence
        # ranking. A failed or forced verification runs a clean search with
        # no saved-ID score bonus and does not retain the suspect volume.
        saved_id_was_verified = bool(saved_id_verification["verified"])
        # Verification validates the stored ID, but it never replaces a fresh search.
        verified_saved_id = False
        search_info = None
        filename_metadata = parse_comic_filename(request.comic_path or "")
        filename_series = str(filename_metadata.get("series") or "").strip()
        filename_issue_number = str(filename_metadata.get("issue_number") or "").strip()
        cover_failed = bool(
            request.comic_path
            and (issue_id or volume_id)
            and saved_cover_verification
            and saved_cover_verification.get("status") != "match"
        )
        ranked_search_candidates: dict[int, Any] = {}
        filename_candidate_ids: set[int] = set()
        # A saved ID is a useful candidate, not permission to skip discovery.
        # Keep it in the ranking while still searching for newer series runs.
        if saved_id_was_verified and saved_volume:
            saved_ranked = rank_volume_candidates(
                [saved_volume], series=request.query, publisher=request.publisher,
                year=request.series_year, previous_volume_id=int(saved_volume["id"]),
            )[0]
            ranked_search_candidates[int(saved_volume["id"])] = saved_ranked
        # The broad search below must run even when an ID was verified.

        # Persistent confirmations survive cache expiry and can recover a previously
        # selected series volume even when this archive has no ComicInfo IDs yet.
        history_matches = []
        if not verified_saved_id:
            for history in find_identified_series(request.query, request.publisher):
                try:
                    payload = client.get_volume(int(history["volume_id"]))
                    volume = payload.get("results")
                    if not _candidate(volume):
                        continue
                    title_evidence = rank_volume_candidates(
                        [volume], series=request.query, publisher=request.publisher,
                        year=request.series_year,
                    )[0].evidence
                    title_match = next((item for item in title_evidence if item.code == "series_title"), None)
                    publisher_match = next((item for item in title_evidence if item.code == "publisher"), None)
                    if not title_match or title_match.status not in ("exact", "close"):
                        continue
                    if publisher_match and publisher_match.status == "conflict":
                        continue
                    mark_series_used(history["volume_id"])
                    update_series_start_year(history["volume_id"], volume.get("start_year"))
                    history_matches.append(volume)
                except ComicVineError as exc:
                    warnings.append(f"Previously confirmed volume {history['volume_id']} could not be refreshed: {exc}")

        history_reused = False
        if request.force_search or not verified_saved_id:
            candidates = []
            search_requests = [request]
            # When saved identity is disproven by the cover, do not let the
            # potentially corrupt ComicInfo series name be the only search.
            if cover_failed and filename_series:
                normalized_primary = " ".join(request.query.casefold().split())
                normalized_filename = " ".join(filename_series.casefold().split())
                if normalized_filename and normalized_filename != normalized_primary:
                    search_requests.append(request.model_copy(update={
                        "query": filename_series,
                        "publisher": None,
                        "issue_number": filename_issue_number or request.issue_number,
                        "year": filename_metadata.get("year"),
                        "series_year": filename_metadata.get("series_year"),
                    }))
            search_infos = []
            for search_request in search_requests:
                searched, info = _search_relevant_volumes(client, search_request, None)
                search_infos.append(info)
                if cover_failed and filename_series and search_request.query == filename_series:
                    filename_candidate_ids.update(int(item["id"]) for item in searched if item.get("id") is not None)
                # Keep each clue's ranking tied to its own query and metadata.
                for ranked_item in rank_volume_candidates(
                    searched, series=search_request.query,
                    publisher=search_request.publisher, year=search_request.series_year,
                ):
                    volume_key = int(ranked_item.volume["id"])
                    current = ranked_search_candidates.get(volume_key)
                    if current is None or ranked_item.score > current.score:
                        ranked_search_candidates[volume_key] = ranked_item
            candidates = [item.volume for item in ranked_search_candidates.values()]
            search_info = {
                "total_results": sum(info.get("total_results") or 0 for info in search_infos),
                "page_results": len(candidates),
                "offset": request.offset,
                "pages_fetched": sum(info.get("pages_fetched", 0) for info in search_infos),
                "pagination_stopped_for_irrelevance": all(info.get("pagination_stopped_for_irrelevance", False) for info in search_infos),
                "search_queries": [item.query for item in search_requests],
            }
        known_ids = {int(item["id"]) for item in candidates if item.get("id") is not None}
        candidates.extend(item for item in history_matches if int(item["id"]) not in known_ids)
        if request.force_search or not verified_saved_id:
            for item in history_matches:
                volume_key = int(item["id"])
                if volume_key not in ranked_search_candidates:
                    ranked_search_candidates[volume_key] = rank_volume_candidates(
                        [item], series=request.query, publisher=request.publisher,
                        year=request.series_year,
                    )[0]

        previous_volume_id = int(saved_volume["id"]) if saved_id_was_verified and saved_volume else None

        if request.force_search or not verified_saved_id:
            ranked = list(ranked_search_candidates.values())
            # When the saved cover disproves the existing metadata, filename
            # matches lead the shortlist. ComicInfo matches remain available
            # as alternatives but cannot outrank independent filename evidence.
            ranked.sort(
                key=lambda item: (int(item.volume.get("id") in filename_candidate_ids), item.score),
                reverse=True,
            )
        else:
            ranked = rank_volume_candidates(
                candidates,
                series=request.query,
                publisher=request.publisher,
                year=request.series_year,
                previous_volume_id=previous_volume_id,
            )
        return {
            "provider": "ComicVine",
            "query": request.query,
            "total_results": search_info.get("total_results") if search_info else len(candidates),
            "page_results": search_info.get("page_results") if search_info else len(candidates),
            "offset": search_info.get("offset", request.offset) if search_info else 0,
            "pages_fetched": search_info.get("pages_fetched", 0) if search_info else 0,
            "pagination_stopped_for_irrelevance": search_info.get("pagination_stopped_for_irrelevance", False) if search_info else False,
            "search_skipped_for_verified_saved_id": bool(verified_saved_id and not request.force_search),
            "search_skipped_for_persistent_history": bool(history_reused),
            "saved_id_verification": saved_id_verification,
            "saved_issue_ids": list(saved_ids),
            "saved_volume_ids": list(saved_volume_ids),
            "saved_provenance": [
                {
                    "application": entry.application, "version": entry.version,
                    "tagged_at": entry.tagged_at, "issue_id": entry.issue_id,
                    "volume_id": entry.volume_id,
                }
                for entry in provenance
            ],
            "saved_issue_resolution": resolved_saved if saved_id_was_verified else None,
            "saved_cover_verification": saved_cover_verification if (issue_id or volume_id) else None,
            "saved_cover_requires_manual_review": bool(request.comic_path and (issue_id or volume_id) and (not saved_cover_verification or saved_cover_verification.get("status") != "match")),
            "filename_evidence": filename_metadata,
            "deep_search_triggered": cover_failed,
            "deep_search_queries": search_info.get("search_queries", []) if search_info else [],
            "filename_candidate_ids": sorted(filename_candidate_ids) if cover_failed and filename_series else [],
            "warnings": warnings,
            "scores_are_probabilities": False,
            "usage": comicvine_usage(),
            "candidates": [
                {
                    "volume": item.volume, "score": item.score,
                    "format": infer_publication_format(item.volume)[0],
                    "evidence": [
                        e.__dict__ if hasattr(e, "__dict__") else {
                            "code": e.code, "status": e.status, "score": e.score,
                            "observed": e.observed, "candidate": e.candidate,
                            "explanation": e.explanation,
                        } for e in item.evidence
                    ],
                    "contained_issue_coverage": None, "coverage_status": "unknown",
                }
                for item in ranked
            ],
        }
    except ComicVineError as exc:
        if "not configured" in str(exc).casefold():
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        raise HTTPException(status_code=502, detail=str(exc)) from exc
