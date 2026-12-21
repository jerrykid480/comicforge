"""ComicVine search and saved-ID resolution endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from comicsmith.api.cache import cache_store
from comicsmith.services.candidate_ranking import infer_publication_format, rank_volume_candidates
from comicsmith.services.comicvine import ComicVineClient, ComicVineError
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


@router.get("/status")
def comicvine_status() -> dict[str, Any]:
    import os
    return {
        "provider": "ComicVine",
        "configured": bool(os.environ.get("COMIC_VINE_API_KEY", "").strip()),
        "credential_source": "container environment",
    }


@router.post("/search")
def search_volumes(request: VolumeSearchRequest) -> dict[str, Any]:
    try:
        client = ComicVineClient(cache=cache_store)
        payload = client.search_volumes(request.query, limit=request.limit, offset=request.offset)
        raw_candidates = payload.get("results")
        candidates = [item for item in raw_candidates if isinstance(item, dict)] if isinstance(raw_candidates, list) else []
        saved_ids = extract_comicvine_issue_ids(request.notes)
        saved_volume_ids = extract_comicvine_volume_ids(request.notes)
        provenance = parse_comicvine_note_entries(request.notes)
        resolved_saved = None
        previous_volume_id = None
        warnings: list[str] = []

        # Prefer the most recent explicit Volume ID from InkTag/ComicTagger
        # provenance, while independently resolving its Issue ID when present.
        latest_entry = provenance[-1] if provenance else None
        issue_id = latest_entry.issue_id if latest_entry and latest_entry.issue_id else (saved_ids[-1] if saved_ids else None)
        volume_id = latest_entry.volume_id if latest_entry and latest_entry.volume_id else (saved_volume_ids[-1] if saved_volume_ids else None)

        if volume_id:
            try:
                volume_payload = client.get_volume(volume_id)
                volume = volume_payload.get("results")
                if isinstance(volume, dict):
                    previous_volume_id = int(volume.get("id") or volume_id)
                    if not any(item.get("id") == previous_volume_id for item in candidates):
                        candidates.append(volume)
                else:
                    warnings.append(f"Saved ComicVine volume ID {volume_id} did not resolve to a volume.")
            except ComicVineError as exc:
                warnings.append(f"Saved ComicVine volume ID {volume_id} could not be verified: {exc}")

        if issue_id:
            try:
                resolved_saved = client.resolve_saved_issue(issue_id)
                issue_volume = resolved_saved.get("volume")
                if isinstance(issue_volume, dict) and issue_volume.get("id") is not None:
                    issue_volume_id = int(issue_volume["id"])
                    if previous_volume_id is None:
                        previous_volume_id = issue_volume_id
                    elif previous_volume_id != issue_volume_id:
                        warnings.append(
                            f"Saved Volume ID {previous_volume_id} differs from the parent volume "
                            f"{issue_volume_id} returned by saved Issue ID {issue_id}."
                        )
                    if not any(item.get("id") == issue_volume_id for item in candidates):
                        candidates.append(issue_volume)
            except ComicVineError as exc:
                warnings.append(f"Saved ComicVine issue ID {issue_id} could not be verified: {exc}")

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
            "total_results": payload.get("number_of_total_results"),
            "page_results": payload.get("number_of_page_results"),
            "offset": payload.get("offset", request.offset),
            "saved_issue_ids": list(saved_ids),
            "saved_volume_ids": list(saved_volume_ids),
            "saved_provenance": [
                {
                    "application": entry.application,
                    "version": entry.version,
                    "tagged_at": entry.tagged_at,
                    "issue_id": entry.issue_id,
                    "volume_id": entry.volume_id,
                }
                for entry in provenance
            ],
            "saved_issue_resolution": resolved_saved,
            "warnings": warnings,
            "scores_are_probabilities": False,
            "candidates": [
                {
                    "volume": item.volume,
                    "score": item.score,
                    "format": infer_publication_format(item.volume)[0],
                    "evidence": [e.__dict__ if hasattr(e, "__dict__") else {
                        "code": e.code, "status": e.status, "score": e.score,
                        "observed": e.observed, "candidate": e.candidate,
                        "explanation": e.explanation,
                    } for e in item.evidence],
                    "contained_issue_coverage": None,
                    "coverage_status": "unknown",
                }
                for item in ranked
            ],
        }
    except ComicVineError as exc:
        if "not configured" in str(exc).casefold():
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        raise HTTPException(status_code=502, detail=str(exc)) from exc
