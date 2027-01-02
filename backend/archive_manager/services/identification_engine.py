"""ComicVine identification orchestration, independent of HTTP routing."""
from __future__ import annotations

import hashlib
import json
import os
import re
from decimal import Decimal
from typing import Any

from archive_manager.services.application_errors import ApplicationError
from pydantic import BaseModel, Field

from archive_manager.services.cache import cache_store
from archive_manager.services.file_fingerprint import file_fingerprint
from archive_manager.services.candidate_ranking import (
    composite_series_title_match, infer_confirmed_publisher, infer_publication_format, rank_volume_candidates,
)
from archive_manager.services.archive_inspector import extract_cover_image_bytes
from archive_manager.services.cover_hash import (
    CoverHashes, compute_cover_hashes, compute_cover_hash_variant_details,
)
from archive_manager.services.cover_matching import (
    LazyLocalCoverVariants, LocalCoverVariant, compare_cover_variants, issue_cover_urls,
)
from archive_manager.services.mapped_paths import safe_mapped_path
from archive_manager.services.comicvine import (
    ComicVineClient, ComicVineError, comicvine_rate_limit_status,
    comicvine_request_usage, comicvine_usage,
)
from archive_manager.services.filename_parser import parse_comic_filename, parse_comic_filename_candidates
from archive_manager.services.text_matching import normalize_issue_number as _normalize_issue_number
from archive_manager.services.identification_history import find_series as find_identified_series, mark_series_used, record_confirmation, update_series_start_year
from archive_manager.services.collected_edition_numbering import parse_collected_issue_range
from archive_manager.services.collection_candidate_evidence import (
    CollectionCandidate, compare_collection_candidate, extract_collection_issue_count, extract_contained_issue_range,
)
from archive_manager.services.comicvine_notes import (
    extract_comicvine_issue_ids, extract_comicvine_volume_ids, parse_comicvine_note_entries,
)
from archive_manager.services.app_settings import settings_store
from archive_manager.services.identification_workflow import (
    build_identified_metadata, cross_volume_search_candidates, describe_issue_selection,
    resolve_cross_volume_identification, select_cross_volume_series, select_issue, select_series,
)



class VolumeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    publisher: str | None = Field(default=None, max_length=120)
    year: str | None = Field(default=None, max_length=8)
    series_year: str | None = Field(default=None, max_length=8)
    format: str | None = Field(default=None, max_length=40)
    title: str | None = Field(default=None, max_length=300)
    writer: str | None = Field(default=None, max_length=1000)
    notes: str | None = Field(default=None, max_length=20_000)
    comic_path: str | None = Field(default=None, max_length=2_000)
    issue_number: str | None = Field(default=None, max_length=32)
    limit: int = Field(default=100, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=400)
    force_search: bool = False
    provider_query: str | None = Field(default=None, min_length=1, max_length=600)
    use_filename_parser: bool = False
    max_pages: int = Field(default=5, ge=1, le=5)


class CrossVolumeIdentificationRequest(BaseModel):
    candidates: list[dict[str, Any]] = Field(min_length=1, max_length=100)
    issue_number: str = Field(min_length=1, max_length=32)
    year: str = Field(min_length=1, max_length=8)
    collected_issue_range: str | None = Field(default=None, max_length=32)
    comic_path: str | None = Field(default=None, max_length=2_000)


class IssueMetadataRequest(BaseModel):
    issue_id: int = Field(ge=1, le=2_147_483_647)
    existing_metadata: dict[str, Any] | None = None
    selected_volume: dict[str, Any] | None = None
    selected_issue: dict[str, Any] | None = None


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


def _comicvine_issue_to_comicinfo(
    issue: dict[str, Any], existing_metadata: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Map ComicVine data while retaining a supported customized Series name."""
    metadata: dict[str, str] = {}
    volume = issue.get("volume") if isinstance(issue.get("volume"), dict) else {}
    publisher = volume.get("publisher")
    publisher_name = publisher.get("name") if isinstance(publisher, dict) else publisher
    series_name = volume.get("name")
    existing = existing_metadata if isinstance(existing_metadata, dict) else {}
    existing_series = str(existing.get("series") or "").strip()
    if str(existing.get("official_series") or "").strip() and existing_series:
        # The custom search identity must not replace the user-facing Series.
        series_name = existing_series
    elif existing_series and composite_series_title_match(
        existing_series, str(existing.get("title") or ""), str(existing.get("format") or ""),
        volume.get("start_year"), str(series_name or ""), volume.get("start_year"),
    ):
        series_name = existing_series
    values = {
        "series": series_name,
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
    max_pages: int = Field(default=100, ge=1, le=100)
    comic_path: str | None = Field(default=None, max_length=2_000)
    preferred_saved_issue_id: int | None = Field(default=None, ge=1, le=2_147_483_647)
    selection_volumes: list[dict[str, Any]] | None = Field(default=None, max_length=20)


def _candidate(item: Any) -> bool:
    return isinstance(item, dict) and item.get("id") is not None


def _issue_number_sort_key(value: Any) -> tuple[int, Decimal, str]:
    """Sort numeric issue numbers naturally, followed by nonnumeric labels."""
    raw = str(value or "").strip().casefold()
    match = re.fullmatch(r"(\d+)(?:\.(\d+))?([a-z]{0,3})", raw)
    if not match:
        return (1, Decimal(0), raw)
    whole, fraction, suffix = match.groups()
    number = Decimal(whole + ("." + fraction if fraction else ""))
    return (0, number, suffix)


def _issue_cover_image_urls(issue: dict[str, Any]) -> list[str]:
    """Return unique, trusted resolutions of the primary ComicVine issue image."""
    return issue_cover_urls(issue)


def _compare_issue_cover(local_variants, issue: dict[str, Any]) -> dict[str, Any]:
    """Compare local archive page variants using the shared two-pass matcher."""
    if isinstance(local_variants, LazyLocalCoverVariants):
        return compare_cover_variants(local_variants, issue, cache_store)
    if not isinstance(local_variants, (list, tuple)):
        local_variants = [local_variants]
    variants = [
        item if isinstance(item, LocalCoverVariant)
        else LocalCoverVariant(page_index=index, transformation="original", hashes=item)
        for index, item in enumerate(local_variants)
        if item is not None
    ]
    return compare_cover_variants(variants, issue, cache_store)


LOCAL_COVER_FINGERPRINT_CACHE_VERSION = "local-cover-fingerprint-v3"
LOCAL_COVER_FINGERPRINT_CACHE_CATEGORY = "local_cover_fingerprint"


def _local_cover_fingerprint_cache_key(path, signature: str) -> str:
    identity = os.path.normcase(str(path.resolve()))
    payload = json.dumps(
        [LOCAL_COVER_FINGERPRINT_CACHE_VERSION, identity, signature],
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _serialize_local_cover_fingerprint(
    variants: list[LocalCoverVariant], *, complete: bool,
) -> dict[str, Any]:
    return {
        "version": LOCAL_COVER_FINGERPRINT_CACHE_VERSION,
        "complete": complete,
        "variants": [
            {
                "page_index": item.page_index,
                "transformation": item.transformation,
                "hashes": {
                    "average_hash": item.hashes.average_hash,
                    "difference_hash": item.hashes.difference_hash,
                    "perceptual_hash": item.hashes.perceptual_hash,
                },
            }
            for item in variants
        ],
    }


def _restore_local_cover_fingerprint(payload: Any) -> tuple[list[LocalCoverVariant], bool] | None:
    if not isinstance(payload, dict) or payload.get("version") != LOCAL_COVER_FINGERPRINT_CACHE_VERSION:
        return None
    raw_variants = payload.get("variants")
    if not isinstance(raw_variants, list) or not raw_variants:
        return None
    complete = payload.get("complete")
    if not isinstance(complete, bool):
        return None
    variants = []
    for item in raw_variants:
        if not isinstance(item, dict):
            return None
        page_index = item.get("page_index")
        transformation = item.get("transformation")
        raw_hashes = item.get("hashes")
        if (
            isinstance(page_index, bool) or not isinstance(page_index, int) or page_index < 0
            or not isinstance(transformation, str) or not transformation
            or not isinstance(raw_hashes, dict)
        ):
            return None
        values = [raw_hashes.get(name) for name in ("average_hash", "difference_hash", "perceptual_hash")]
        if any(isinstance(value, bool) or not isinstance(value, int) or value < 0 or value >= 2**64 for value in values):
            return None
        variants.append(LocalCoverVariant(
            page_index=page_index,
            transformation=transformation,
            hashes=CoverHashes(
                average_hash=values[0],
                difference_hash=values[1],
                perceptual_hash=values[2],
            ),
        ))
    if not complete and (
        len(variants) != 1 or variants[0].transformation != "original"
    ):
        return None
    return variants, complete


def _local_comic_page_hashes(comic_path: str) -> list[LocalCoverVariant] | LazyLocalCoverVariants:
    """Return a cached original hash and defer expensive transformations until needed."""
    path = safe_mapped_path(comic_path)
    signature = file_fingerprint(path)
    cache_key = _local_cover_fingerprint_cache_key(path, signature)

    try:
        restored = _restore_local_cover_fingerprint(
            cache_store.get_json(LOCAL_COVER_FINGERPRINT_CACHE_CATEGORY, cache_key)
        )
    except Exception:
        # Fingerprint caching is optional; a cache failure must not block identification.
        restored = None
    if restored is not None:
        cached, complete = restored
        try:
            if signature == file_fingerprint(path):
                if complete:
                    return cached
                original = cached[0]
                def expand_cached() -> list[LocalCoverVariant]:
                    if signature != file_fingerprint(path):
                        raise OSError("Comic archive changed before cover variants were expanded")
                    with path.open("rb") as stream:
                        page_index, preview_bytes = extract_cover_image_bytes(
                            stream, path.name, page_index=0, with_page_index=True,
                        )
                    if signature != file_fingerprint(path):
                        raise OSError("Comic archive changed while cover variants were expanded")
                    additional = compute_cover_hash_variant_details(
                        preview_bytes, include_original=False,
                    )
                    expanded = [original] + [
                        LocalCoverVariant(page_index=page_index, transformation=name, hashes=hashes)
                        for name, hashes in additional
                    ]
                    try:
                        if signature == file_fingerprint(path):
                            cache_store.put_json(
                                LOCAL_COVER_FINGERPRINT_CACHE_CATEGORY,
                                cache_key,
                                _serialize_local_cover_fingerprint(expanded, complete=True),
                            )
                    except Exception:
                        pass
                    return expanded
                return LazyLocalCoverVariants(original=original, expand=expand_cached)
        except OSError:
            pass
        signature = file_fingerprint(path)
        cache_key = _local_cover_fingerprint_cache_key(path, signature)

    with path.open("rb") as stream:
        archive_page_index, preview = extract_cover_image_bytes(
            stream, path.name, page_index=0, with_page_index=True,
        )
    original = LocalCoverVariant(
        page_index=archive_page_index,
        transformation="original",
        hashes=compute_cover_hashes(preview),
    )
    try:
        if signature == file_fingerprint(path):
            cache_store.put_json(
                LOCAL_COVER_FINGERPRINT_CACHE_CATEGORY,
                cache_key,
                _serialize_local_cover_fingerprint([original], complete=False),
            )
    except Exception:
        pass

    def expand() -> list[LocalCoverVariant]:
        additional = compute_cover_hash_variant_details(preview, include_original=False)
        variants = [original] + [
            LocalCoverVariant(
                page_index=archive_page_index,
                transformation=transformation,
                hashes=hashes,
            )
            for transformation, hashes in additional
        ]
        try:
            if signature == file_fingerprint(path):
                cache_store.put_json(
                    LOCAL_COVER_FINGERPRINT_CACHE_CATEGORY,
                    cache_key,
                    _serialize_local_cover_fingerprint(variants, complete=True),
                )
        except Exception:
            # Hashes remain valid for this operation when persistent caching is unavailable.
            pass
        return variants

    return LazyLocalCoverVariants(original=original, expand=expand)


def _verify_saved_issue_cover(comic_path: str, saved_issue: dict[str, Any]) -> dict[str, Any]:
    """Compare the saved ComicVine cover against the ComicInfo-selected local cover."""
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


def get_issue_metadata(request: IssueMetadataRequest) -> dict[str, Any]:
    """Fetch issue enrichment and build the shared identified-metadata proposal."""
    has_manual_selection = bool(request.selected_volume and request.selected_issue)
    if bool(request.selected_volume) != bool(request.selected_issue):
        raise ApplicationError(status_code=422, detail="Selected volume and issue must be supplied together.")
    if has_manual_selection:
        selected_issue_id = _comicvine_resource_id(request.selected_issue.get("id"), "4000")
        selected_volume_id = _comicvine_resource_id(request.selected_volume.get("id"), "4050")
        selected_issue_volume = request.selected_issue.get("volume")
        selected_issue_volume_id = _comicvine_resource_id(
            selected_issue_volume.get("id") if isinstance(selected_issue_volume, dict) else None,
            "4050",
        )
        if selected_issue_id != request.issue_id:
            raise ApplicationError(status_code=422, detail="The selected ComicVine issue does not match the requested issue ID.")
        if selected_volume_id is None:
            raise ApplicationError(status_code=422, detail="The selected ComicVine volume must have a valid ID.")
        if selected_issue_volume_id and selected_volume_id != selected_issue_volume_id:
            raise ApplicationError(status_code=422, detail="The selected issue does not belong to the selected ComicVine volume.")
        selected_publisher = request.selected_volume.get("publisher")
        if isinstance(selected_publisher, dict):
            selected_publisher = selected_publisher.get("name")
        record_confirmation(
            volume_id=selected_volume_id,
            series_name=request.selected_volume.get("name"),
            publisher=selected_publisher,
            series_start_year=request.selected_volume.get("start_year"),
        )

    try:
        client = ComicVineClient(cache=cache_store)
        payload = client.get_issue(request.issue_id)
        issue = payload.get("results")
        if not isinstance(issue, dict):
            if not has_manual_selection:
                raise ApplicationError(status_code=404, detail="ComicVine issue was not found.")
            issue = request.selected_issue
            enriched = {}
            enrichment_error = "ComicVine did not return the selected issue details."
        else:
            enriched = _comicvine_issue_to_comicinfo(issue, request.existing_metadata)
            enrichment_error = None
        volume = request.selected_volume or (issue.get("volume") if isinstance(issue.get("volume"), dict) else {})
        metadata = (
            build_identified_metadata(
                request.existing_metadata or {}, volume, request.selected_issue, enriched,
                match_to_official_series=settings_store.read()[0].get("comicvine_match_to_official_series", False) is True,
            )
            if has_manual_selection else enriched
        )
        cover_date = str(issue.get("cover_date") or "")
        result = {
            "provider": "ComicVine",
            "issue_id": request.issue_id,
            "series_year": str(volume.get("start_year") or "") or None,
            "issue_year": cover_date[:4] if len(cover_date) >= 4 and cover_date[:4].isdigit() else None,
            "metadata": metadata,
            "usage": comicvine_usage(),
        }
        if enrichment_error:
            result["enrichment_error"] = enrichment_error
        return result
    except ComicVineError as exc:
        if has_manual_selection:
            return {
                "provider": "ComicVine",
                "issue_id": request.issue_id,
                "series_year": str(request.selected_volume.get("start_year") or "") or None,
                "issue_year": str(request.selected_issue.get("cover_date") or "")[:4] or None,
                "metadata": build_identified_metadata(
                    request.existing_metadata or {},
                    request.selected_volume,
                    request.selected_issue,
                    {},
                    match_to_official_series=settings_store.read()[0].get("comicvine_match_to_official_series", False) is True,
                ),
                "enrichment_error": str(exc),
                "usage": comicvine_usage(),
            }
        if "not configured" in str(exc).casefold():
            raise ApplicationError(status_code=503, detail=str(exc)) from exc
        raise ApplicationError(status_code=502, detail=str(exc)) from exc


def comicvine_status() -> dict[str, Any]:
    return {
        "provider": "ComicVine",
        "configured": bool(os.environ.get("COMIC_VINE_API_KEY", "").strip()),
        "credential_source": "container environment",
        "usage": comicvine_usage(),
        "request_budget": {
            "hourly_limit": 200,
            "window_seconds": 3600,
            "by_resource": comicvine_request_usage(),
        },
        "rate_limit_wait": comicvine_rate_limit_status(),
    }


def _build_volume_search_query(
    series: str,
    title: str | None = None,
    year: str | int | None = None,
) -> str:
    """Build a ComicVine provider query from series, optional title, and year."""
    parts = [" ".join(str(series or "").split())]
    normalized_series = " ".join(parts[0].casefold().split())
    normalized_title = " ".join(str(title or "").split())
    if normalized_title and normalized_title.casefold() not in normalized_series:
        parts.append(normalized_title)
    normalized_year = str(year or "").strip()
    if re.fullmatch(r"(?:19|20)\d{2}", normalized_year) and normalized_year not in parts[0]:
        parts.append(normalized_year)
    return " ".join(part for part in parts if part)


def _search_relevant_volumes(
    client, request, previous_volume_id, publication_format=None, series_year=None,
    title=None, writer=None,
):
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
        query = request.provider_query or _build_volume_search_query(
            request.query, request.title, request.year if request.title else None,
        )
        payload = client.search_volumes(query, limit=page_size, offset=offset)
        pages_fetched += 1
        if total_results is None:
            total_results = payload.get("number_of_total_results")
        raw = payload.get("results")
        page_items = [item for item in raw if _candidate(item)] if isinstance(raw, list) else []
        page_ranked = rank_volume_candidates(
            page_items, series=request.query, publisher=request.publisher,
            year=series_year or request.series_year, previous_volume_id=previous_volume_id,
            publication_format=publication_format, title=title, writer=writer,
        )
        relevant = [
            item for item in page_ranked
            if any(e.code == "series_title" and e.status in ("exact", "close", "partial", "composite")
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




def identify_cross_volume(request: CrossVolumeIdentificationRequest) -> dict[str, Any]:
    """Run the shared bounded cross-volume qualification, search, and selection."""
    result = resolve_cross_volume_identification(
        request.candidates,
        request.issue_number,
        request.year,
        request.collected_issue_range,
        request.comic_path,
        lambda **values: search_volume_issues(VolumeIssueSearchRequest(**values)),
    )
    return {
        "candidate_count": len(result["possible_volumes"]),
        "cross_volume_selection": result["selection"],
        "searched": result["issue_payload"] is not None,
    }



def search_volume_issues(request: VolumeIssueSearchRequest) -> dict[str, Any]:
    """Find issue records within a user-selected ComicVine volume."""
    try:
        client = ComicVineClient(cache=cache_store)
        requested_volume_ids = sorted(set(request.volume_ids or ([request.volume_id] if request.volume_id else [])))
        if not requested_volume_ids:
            raise ApplicationError(status_code=422, detail="At least one ComicVine volume ID is required.")
        if len(requested_volume_ids) > 20:
            raise ApplicationError(status_code=422, detail="A maximum of 20 ComicVine volume IDs can be searched at once.")
        if len(requested_volume_ids) > 1 and (not request.issue_number or not request.year):
            raise ApplicationError(status_code=422, detail="An issue number and publication year are required for a cross-series batch search.")
        if any(value <= 0 or value > 2_147_483_647 for value in requested_volume_ids):
            raise ApplicationError(status_code=422, detail="ComicVine volume IDs must be positive numeric IDs.")
        single_volume = len(requested_volume_ids) == 1
        matches: list[dict[str, Any]] = []
        provider_results_fetched = 0
        pages_fetched = 0
        excluded_wrong_volume = 0
        excluded_missing_volume = 0
        target = _normalize_issue_number(request.issue_number) if request.issue_number else ""
        wanted_year = "" if single_volume else (request.year or "").strip()
        pagination_stopped_for_unique_match = False
        pagination_complete = False
        total_results = None
        for page in range(request.max_pages):
            offset = page * request.limit
            # Stage Two retrieves the complete selected volume. Issue number,
            # year, filename, and cover are identification evidence, not API
            # filters. Cross-volume batch identification retains its narrow query.
            payload = client.list_volume_issues(
                requested_volume_ids,
                issue_number=None if single_volume else request.issue_number,
                year=None if single_volume or request.collected_issue_range else request.year,
                limit=request.limit,
                offset=offset,
            )
            pages_fetched += 1
            if total_results is None:
                reported_total = payload.get("number_of_total_results")
                total_results = reported_total if isinstance(reported_total, int) else None
            raw = payload.get("results")
            raw_count = len(raw) if isinstance(raw, list) else 0
            provider_results_fetched += raw_count
            page_items = [item for item in raw if _candidate(item)] if isinstance(raw, list) else []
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
                matches.append(issue)
            if raw_count < request.limit:
                pagination_complete = True
                break
            if isinstance(total_results, int) and offset + raw_count >= total_results:
                pagination_complete = True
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
                # ComicVine's deck is its short summary. Include all known
                # descriptive fields because collection contents are often
                # stated in the summary rather than the long description.
                provider_description = " ".join(
                    str(issue.get(key) or "")
                    for key in ("name", "deck", "summary", "description")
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
            has_collection_support = any(
                (item.code == "contained_issue_range" and item.status == "exact")
                or (item.code == "contained_issue_count" and item.status == "match")
                for item in collection_result.evidence
            ) if requested_collection_range else False
            should_compare_cover = is_exact_target or has_collection_support
            cover_check = _compare_issue_cover(local_cover_hashes, issue) if local_cover_hashes and should_compare_cover else {
                "status": "unavailable",
                "reason": "Cover comparison requires an exact publication-number or collection-content match.",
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
        if single_volume:
            # Keep the complete manual list in natural issue-number order. The
            # automatic matcher evaluates number, saved ID, and cover evidence separately.
            ranked.sort(key=lambda item: (
                _issue_number_sort_key(item["issue"].get("issue_number")),
                -item["score"],
            ))
        else:
            ranked.sort(key=lambda item: (item["score"], str(item["issue"].get("issue_number") or "")), reverse=True)
        exact_matches = [
            item for item in ranked
            if target and _normalize_issue_number(item["issue"].get("issue_number")) == target
        ]
        # A selected volume always returns its complete issue list. For batch
        # identification across several possible volumes, retain exact-number
        # filtering so unrelated publications do not overwhelm the comparison.
        candidates = ranked if single_volume or not target else exact_matches
        automatic_selection = (
            select_issue(
                candidates, request.issue_number or "", request.preferred_saved_issue_id,
                bool(request.collected_issue_range),
            )
            if single_volume else None
        )
        cross_volume_selection = None
        if not single_volume and request.selection_volumes:
            allowed_volumes = []
            for item in request.selection_volumes:
                volume = item.get("volume")
                if (
                    isinstance(volume, dict)
                    and _comicvine_resource_id(volume.get("id"), "4050") in requested_volume_ids
                ):
                    allowed_volumes.append(item)
            cross_volume_selection = select_cross_volume_series(
                allowed_volumes, candidates, request.issue_number or "", request.year,
            )
        return {
            "provider": "ComicVine",
            "volume_id": requested_volume_ids[0] if len(requested_volume_ids) == 1 else None,
            "volume_ids": requested_volume_ids,
            "total_results": total_results, "provider_results_fetched": provider_results_fetched,
            "pages_fetched": pages_fetched,
            "pagination_complete": pagination_complete,
            "excluded_wrong_volume": excluded_wrong_volume,
            "excluded_missing_volume": excluded_missing_volume,
            "exact_match_count": len(exact_matches),
            "pagination_stopped_for_unique_match": pagination_stopped_for_unique_match,
            "automatic_selection": automatic_selection,
            "automatic_selection_reason": describe_issue_selection(
                candidates, automatic_selection, request.issue_number or "",
                request.preferred_saved_issue_id, bool(request.collected_issue_range),
            ) if single_volume else None,
            "cross_volume_selection": cross_volume_selection,
            "candidates": candidates, "usage": comicvine_usage(),
            "scores_are_probabilities": False,
        }
    except ComicVineError as exc:
        if "not configured" in str(exc).casefold():
            raise ApplicationError(status_code=503, detail=str(exc)) from exc
        raise ApplicationError(status_code=502, detail=str(exc)) from exc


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
            saved_volume is None
            or (not issue_id and volume_id is not None)
            or (
                volume_id is not None
                and saved_issue_volume_id is not None
                and volume_id != saved_issue_volume_id
            )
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

        filename_metadata = parse_comic_filename(request.comic_path or "")
        filename_readings = parse_comic_filename_candidates(request.comic_path or "")
        filename_series = str(filename_metadata.get("series") or "").strip()
        filename_issue_number = str(filename_metadata.get("issue_number") or "").strip()
        filename_name = (request.comic_path or "").replace("\\", "/").rsplit("/", 1)[-1]
        filename_stem = re.sub(r"\.(?:cbz|cbr)$", "", filename_name, flags=re.IGNORECASE)
        normalized_query = " ".join(request.query.casefold().split())
        filename_query_candidates = {
            " ".join(value.casefold().split())
            for value in (
                filename_stem,
                f"{filename_stem} {request.title or ''}".strip(),
                f"{filename_stem} {filename_metadata.get('title', '')}".strip(),
                (
                    f"{filename_series} - {filename_metadata.get('title')}"
                    if filename_series and filename_metadata.get("title") else ""
                ),
                (
                    f"{filename_series} {filename_metadata.get('title')}"
                    if filename_series and filename_metadata.get("title") else ""
                ),
            )
            if value
        }
        filename_is_primary_fallback = bool(
            request.use_filename_parser and normalized_query in filename_query_candidates
        )
        effective_series = filename_series if filename_is_primary_fallback and filename_series else request.query
        effective_format = request.format or filename_metadata.get("format")
        effective_title = request.title or filename_metadata.get("title")
        effective_writer = request.writer
        effective_publisher = request.publisher or filename_metadata.get("publisher")
        effective_series_year = request.series_year or filename_metadata.get("series_year")
        effective_issue_year = request.year or filename_metadata.get("year")
        effective_issue_number = request.issue_number or filename_issue_number

        verification_reasons: list[str] = []
        saved_cover_verification = None
        if saved_volume:
            title_evidence = rank_volume_candidates(
                [saved_volume], series=effective_series, publisher=effective_publisher,
                year=effective_series_year, publication_format=effective_format, title=effective_title, writer=effective_writer,
            )[0].evidence
            title_match = next((item for item in title_evidence if item.code == "series_title"), None)
            publisher_match = next((item for item in title_evidence if item.code == "publisher"), None)
            if not title_match or title_match.status not in ("exact", "close", "composite"):
                verification_reasons.append("Saved volume title does not strongly match the comic's series.")
            if publisher_match and publisher_match.status == "conflict":
                verification_reasons.append("Saved volume publisher conflicts with the comic's publisher.")

            saved_issue = resolved_saved.get("issue") if isinstance(resolved_saved, dict) else None
            if volume_id and saved_issue_volume_id and volume_id != saved_issue_volume_id:
                verification_reasons.append("Saved Volume ID conflicts with the parent volume of the saved Issue ID.")
            if effective_issue_number and isinstance(saved_issue, dict):
                if _normalize_issue_number(saved_issue.get("issue_number")) != _normalize_issue_number(effective_issue_number):
                    verification_reasons.append("Saved issue number does not match the comic's issue number.")
            if effective_issue_year and isinstance(saved_issue, dict):
                saved_cover_date = str(saved_issue.get("cover_date") or "")
                saved_issue_year = saved_cover_date[:4] if len(saved_cover_date) >= 4 else ""
                wanted_issue_year = str(effective_issue_year).strip()
                if saved_issue_year and saved_issue_year != wanted_issue_year:
                    adjacent_year_match = (
                        re.fullmatch(r"(?:19|20)\d{2}", saved_issue_year) is not None
                        and re.fullmatch(r"(?:19|20)\d{2}", wanted_issue_year) is not None
                        and abs(int(saved_issue_year) - int(wanted_issue_year)) == 1
                    )
                    if not adjacent_year_match:
                        verification_reasons.append("Saved issue cover year conflicts with the comic's year.")

            if request.comic_path:
                if isinstance(saved_issue, dict):
                    saved_cover_verification = _verify_saved_issue_cover(request.comic_path, saved_issue)
                else:
                    saved_cover_verification = {
                        "status": "unavailable",
                        "reason": "A saved issue ID is required to verify the comic cover.",
                    }
            else:
                saved_cover_verification = {
                    "status": "unavailable",
                    "reason": "The local comic path is unavailable, so the saved cover cannot be verified.",
                }
            if not isinstance(saved_issue, dict) or not request.comic_path or saved_cover_verification["status"] == "mismatch":
                verification_reasons.append(saved_cover_verification["reason"])
            elif saved_cover_verification["status"] not in ("match", "inconclusive", "unavailable"):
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

        # A failed saved ID is shown separately in manual review. Resolve full
        # volume details only when the embedded issue response lacks a cover,
        # keeping the verified-ID fast path free of an additional request.
        if saved_volume and not saved_id_verification["verified"]:
            saved_image = saved_volume.get("image")
            has_saved_cover = isinstance(saved_image, dict) and any(
                saved_image.get(key) for key in ("medium_url", "small_url", "thumb_url")
            )
            if not has_saved_cover:
                try:
                    volume_payload = client.get_volume(int(saved_volume["id"]))
                    detailed_volume = volume_payload.get("results")
                    if _candidate(detailed_volume):
                        saved_volume = detailed_volume
                except ComicVineError as exc:
                    warnings.append(f"Previously tagged volume cover details could not be refreshed: {exc}")

        # A verified saved identity is authoritative unless the user explicitly
        # forces a re-search. Do not spend API calls evaluating competing runs.
        saved_id_was_verified = bool(saved_id_verification["verified"])
        search_required = bool(request.force_search or not saved_id_was_verified)
        search_info = None
        cover_failed = bool(
            request.comic_path
            and (issue_id or volume_id)
            and saved_cover_verification
            and saved_cover_verification.get("status") == "mismatch"
        )
        ranked_search_candidates: dict[int, Any] = {}
        filename_candidate_ids: set[int] = set()
        # Keep a verified saved volume available when a forced re-search runs.
        # Without force_search, this is the sole candidate and no discovery runs.
        if saved_id_was_verified and saved_volume:
            saved_ranked = rank_volume_candidates(
                [saved_volume], series=effective_series, publisher=effective_publisher,
                year=effective_series_year, previous_volume_id=int(saved_volume["id"]),
                publication_format=effective_format, title=effective_title, writer=effective_writer,
            )[0]
            ranked_search_candidates[int(saved_volume["id"])] = saved_ranked
        # The broad search below must run even when an ID was verified.

        # Persistent confirmations survive cache expiry and can recover a previously
        # selected series volume even when this archive has no ComicInfo IDs yet.
        history_records = find_identified_series(effective_series, effective_publisher)
        effective_publisher_source = (
            "comic_metadata" if request.publisher
            else "filename" if filename_metadata.get("publisher")
            else "none"
        )
        inferred_publisher = None
        if not effective_publisher:
            inferred_publisher = infer_confirmed_publisher(history_records)
            if inferred_publisher:
                effective_publisher = inferred_publisher["publisher"]
                effective_publisher_source = "confirmed_history"
        publisher_context = {
            "publisher": effective_publisher,
            "source": effective_publisher_source,
            "confirmed_volume_count": (
                inferred_publisher["confirmed_volume_count"]
                if effective_publisher_source == "confirmed_history" else 0
            ),
            "is_preference_only": effective_publisher_source == "confirmed_history",
        }

        history_matches = []
        if search_required:
            for history in history_records:
                try:
                    payload = client.get_volume(int(history["volume_id"]))
                    volume = payload.get("results")
                    if not _candidate(volume):
                        continue
                    title_evidence = rank_volume_candidates(
                        [volume], series=effective_series, publisher=effective_publisher,
                        year=effective_series_year, publisher_source=effective_publisher_source,
                        publication_format=effective_format, title=effective_title, writer=effective_writer,
                    )[0].evidence
                    title_match = next((item for item in title_evidence if item.code == "series_title"), None)
                    publisher_match = next((item for item in title_evidence if item.code == "publisher"), None)
                    if not title_match or title_match.status not in ("exact", "close", "composite"):
                        continue
                    if publisher_match and publisher_match.status == "conflict":
                        continue
                    mark_series_used(history["volume_id"])
                    update_series_start_year(history["volume_id"], volume.get("start_year"))
                    history_matches.append(volume)
                except ComicVineError as exc:
                    warnings.append(f"Previously confirmed volume {history['volume_id']} could not be refreshed: {exc}")

        if search_required:
            candidates = []
            primary_search_request = request.model_copy(update={
                "query": effective_series,
                "publisher": effective_publisher,
                "issue_number": effective_issue_number or None,
                "year": request.year,
                "series_year": effective_series_year or None,
                "format": effective_format,
                "title": request.title,
                "provider_query": request.provider_query if not filename_is_primary_fallback else None,
            })
            search_specs = [(primary_search_request, effective_format, effective_title, effective_series_year)]
            normalized_query = " ".join(effective_series.casefold().split())
            normalized_format = " ".join(str(effective_format or "").casefold().split())
            if normalized_format in {"annual", "one-shot", "special"} and normalized_format not in normalized_query:
                special_request = primary_search_request.model_copy(update={
                    "query": f"{effective_series} {effective_format}", "format": None,
                    "provider_query": None,
                })
                search_specs.append((special_request, None, effective_title, effective_series_year))

            # Search each additional filename interpretation independently.
            if filename_is_primary_fallback:
                for reading in filename_readings[1:]:
                    reading_series = str(reading.get("series") or "").strip()
                    if not reading_series:
                        continue
                    reading_request = request.model_copy(update={
                        "query": reading_series,
                        "publisher": reading.get("publisher") or effective_publisher,
                        "issue_number": reading.get("issue_number") or filename_issue_number or request.issue_number,
                        "year": reading.get("year") or filename_metadata.get("year") or request.year,
                        "series_year": reading.get("series_year"),
                        "title": reading.get("title"),
                        "format": reading.get("format"),
                        "provider_query": None,
                    })
                    search_specs.append((reading_request, reading.get("format"), reading.get("title"), reading.get("series_year")))

            # When saved identity is disproven by the cover, retain the primary
            # filename reading as an independent search clue.
            if cover_failed and filename_is_primary_fallback and filename_series:
                normalized_filename = " ".join(filename_series.casefold().split())
                if normalized_filename and normalized_filename != normalized_query:
                    filename_request = request.model_copy(update={
                        "query": filename_series,
                        "publisher": filename_metadata.get("publisher") or effective_publisher,
                        "issue_number": filename_issue_number or request.issue_number,
                        "year": filename_metadata.get("year"),
                        "series_year": filename_metadata.get("series_year"),
                        "title": filename_metadata.get("title"),
                        "format": filename_metadata.get("format"),
                        "provider_query": None,
                    })
                    search_specs.append((filename_request, filename_metadata.get("format"), filename_metadata.get("title"), filename_metadata.get("series_year")))

            # Avoid duplicate API calls for equivalent interpretations.
            unique_specs = []
            seen_specs = set()
            for search_request, search_format, search_title, search_series_year in search_specs:
                key = (
                    search_request.query.casefold().strip(),
                    str(search_format or "").casefold().strip(),
                    str(search_title or "").casefold().strip(),
                    str(search_series_year or "").strip(),
                    str(search_request.provider_query or "").strip(),
                )
                if key not in seen_specs:
                    seen_specs.add(key)
                    unique_specs.append((search_request, search_format, search_title, search_series_year))

            search_infos = []
            for search_request, search_format, search_title, search_series_year in unique_specs:
                searched, info = _search_relevant_volumes(
                    client, search_request, None, publication_format=search_format,
                    series_year=search_series_year, title=search_title, writer=effective_writer,
                )
                search_infos.append(info)
                if cover_failed and filename_is_primary_fallback and filename_series and search_request.query == filename_series:
                    filename_candidate_ids.update(int(item["id"]) for item in searched if item.get("id") is not None)
                search_publisher = search_request.publisher
                search_publisher_source = "provided" if search_publisher else "none"
                if not search_publisher and search_request.query == effective_series:
                    search_publisher = effective_publisher
                    search_publisher_source = effective_publisher_source
                elif not search_publisher:
                    alternate_history = find_identified_series(search_request.query)
                    alternate_publisher = infer_confirmed_publisher(alternate_history)
                    if alternate_publisher:
                        search_publisher = alternate_publisher["publisher"]
                        search_publisher_source = "confirmed_history"
                for ranked_item in rank_volume_candidates(
                    searched, series=search_request.query, publisher=search_publisher,
                    year=search_series_year, publisher_source=search_publisher_source,
                    publication_format=search_format, title=search_title, writer=effective_writer,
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
                "search_queries": [
                    item[0].provider_query or _build_volume_search_query(
                        item[0].query, item[0].title,
                        item[0].year if item[0].title else None,
                    )
                    for item in unique_specs
                ],
            }
        known_ids = {int(item["id"]) for item in candidates if item.get("id") is not None}
        candidates.extend(item for item in history_matches if int(item["id"]) not in known_ids)
        if search_required:
            for item in history_matches:
                volume_key = int(item["id"])
                if volume_key not in ranked_search_candidates:
                    ranked_search_candidates[volume_key] = rank_volume_candidates(
                        [item], series=effective_series, publisher=effective_publisher,
                        year=effective_series_year, publisher_source=effective_publisher_source,
                        publication_format=effective_format, title=effective_title, writer=effective_writer,
                    )[0]

        previously_tagged_volume_id = (
            int(saved_volume["id"])
            if saved_volume and not saved_id_verification["verified"]
            else None
        )
        ranked = [
            item for item in ranked_search_candidates.values()
            if int(item.volume.get("id") or 0) != previously_tagged_volume_id
        ]
        # Candidate scores are the displayed ranking points. Keep every
        # ordinary suggestion in one descending score order, regardless of
        # which search interpretation discovered it. A failed saved ID is
        # shown separately for manual review, never duplicated in this list.
        ranked.sort(key=lambda item: item.score, reverse=True)
        candidate_results = [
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
        ]
        selection_context = {
            "search_skipped_for_verified_saved_id": bool(saved_id_was_verified and not request.force_search),
            "saved_id_verification": saved_id_verification,
            "saved_issue_resolution": resolved_saved if saved_id_was_verified else None,
            "deep_search_triggered": cover_failed,
            "filename_candidate_ids": sorted(filename_candidate_ids) if cover_failed and filename_is_primary_fallback and filename_series else [],
        }
        automatic_selection = select_series(candidate_results, selection_context)
        cross_volume_candidates = cross_volume_search_candidates(candidate_results)
        cross_volume_candidate_ids = [
            volume_id
            for candidate in cross_volume_candidates
            if (volume_id := _comicvine_resource_id(candidate.get("volume", {}).get("id"), "4050")) is not None
        ]
        return {
            "provider": "ComicVine",
            "automatic_selection": automatic_selection,
            "cross_volume_candidate_ids": cross_volume_candidate_ids,
            "query": effective_series,
            "publisher_context": publisher_context,
            "total_results": search_info.get("total_results") if search_info else len(candidates),
            "page_results": search_info.get("page_results") if search_info else len(candidates),
            "offset": search_info.get("offset", request.offset) if search_info else 0,
            "pages_fetched": search_info.get("pages_fetched", 0) if search_info else 0,
            "pagination_stopped_for_irrelevance": search_info.get("pagination_stopped_for_irrelevance", False) if search_info else False,
            "search_skipped_for_verified_saved_id": bool(saved_id_was_verified and not request.force_search),
            "search_skipped_for_persistent_history": False,
            "saved_id_verification": saved_id_verification,
            "previously_tagged_candidate": (
                {
                    "volume": saved_volume,
                    "saved_issue_id": issue_id,
                    "saved_volume_id": int(saved_volume["id"]),
                    "verification": saved_id_verification,
                    "cover_verification": saved_cover_verification,
                }
                if saved_volume and not saved_id_verification["verified"]
                else None
            ),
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
            "saved_cover_requires_manual_review": bool(
                request.comic_path and (issue_id or volume_id)
                and not saved_id_verification["verified"]
                and (not saved_cover_verification or saved_cover_verification.get("status") != "match")
            ),
            "filename_evidence": filename_metadata,
            "filename_readings": filename_readings if filename_is_primary_fallback else [],
            "deep_search_triggered": cover_failed,
            "deep_search_queries": search_info.get("search_queries", []) if search_info else [],
            "filename_candidate_ids": sorted(filename_candidate_ids) if cover_failed and filename_series else [],
            "warnings": warnings,
            "scores_are_probabilities": False,
            "usage": comicvine_usage(),
            "candidates": candidate_results,
        }
    except ComicVineError as exc:
        if "not configured" in str(exc).casefold():
            raise ApplicationError(status_code=503, detail=str(exc)) from exc
        raise ApplicationError(status_code=502, detail=str(exc)) from exc
