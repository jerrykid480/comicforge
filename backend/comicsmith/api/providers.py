"""ComicVine search and saved-ID resolution endpoints."""
from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from comicsmith.api.cache import cache_store
from comicsmith.services.candidate_ranking import infer_publication_format, rank_volume_candidates
from comicsmith.services.comicvine import ComicVineClient, ComicVineError, comicvine_usage
from comicsmith.services.comicvine_notes import (
    extract_comicvine_issue_ids, extract_comicvine_volume_ids, parse_comicvine_note_entries,
)

router = APIRouter(prefix="/api/providers/comicvine", tags=["metadata providers"])


class VolumeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    publisher: str | None = Field(default=None, max_length=120)
    year: str | None = Field(default=None, max_length=8)
    notes: str | None = Field(default=None, max_length=20_000)
    limit: int = Field(default=100, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=400)
    force_search: bool = False
    max_pages: int = Field(default=5, ge=1, le=5)


def _candidate(item: Any) -> bool:
    return isinstance(item, dict) and item.get("id") is not None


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
            year=request.year, previous_volume_id=previous_volume_id,
        )
        relevant = [
            item for item in page_ranked
            if any(e.code == "series_title" and e.status in ("exact", "close", "partial")
                   for e in item.evidence)
        ]
        if page_items and not relevant:
            stopped_for_irrelevance = True
            break
        for item in page_items:
            if not any(existing.get("id") == item.get("id") for existing in candidates):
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
        previous_volume_id = None

        # Resolve the most specific saved reference first. Its parent volume
        # avoids a separate lookup when the Notes record already has an Issue ID.
        if issue_id:
            try:
                resolved_saved = client.resolve_saved_issue(issue_id, include_volume_details=False)
                issue_volume = resolved_saved.get("volume")
                if _candidate(issue_volume):
                    previous_volume_id = int(issue_volume["id"])
                    if volume_id and previous_volume_id != volume_id:
                        warnings.append(
                            f"Saved Volume ID {volume_id} differs from the parent volume "
                            f"{previous_volume_id} returned by saved Issue ID {issue_id}."
                        )
            except ComicVineError as exc:
                warnings.append(f"Saved ComicVine issue ID {issue_id} could not be verified: {exc}")

        # Prefer the explicit Volume ID, otherwise the Issue ID's parent.
        # Only one full volume request is made.
        selected_volume_id = volume_id or previous_volume_id
        if selected_volume_id:
            try:
                volume_payload = client.get_volume(selected_volume_id)
                volume = volume_payload.get("results")
                if _candidate(volume):
                    previous_volume_id = int(volume["id"])
                    candidates.append(volume)
                else:
                    warnings.append(f"Saved ComicVine volume ID {selected_volume_id} did not resolve to a volume.")
            except ComicVineError as exc:
                warnings.append(f"Saved ComicVine volume ID {selected_volume_id} could not be verified: {exc}")

        # A verified saved volume is the best starting point. Avoid broad
        # search unless the caller explicitly requests cross-checking.
        search_info = None
        if request.force_search or not candidates:
            searched, search_info = _search_relevant_volumes(client, request, previous_volume_id)
            for item in searched:
                if not any(existing.get("id") == item.get("id") for existing in candidates):
                    candidates.append(item)

        ranked = rank_volume_candidates(
            candidates,
            series=request.query,
            publisher=request.publisher,
            year=request.year,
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
            "search_skipped_for_verified_saved_id": bool(candidates and not request.force_search),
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
            "saved_issue_resolution": resolved_saved,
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
