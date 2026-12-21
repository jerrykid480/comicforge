"""ComicVine search and saved-ID resolution endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from comicsmith.api.cache import cache_store
from comicsmith.services.candidate_ranking import infer_publication_format, rank_volume_candidates
from comicsmith.services.comicvine import ComicVineClient, ComicVineError
from comicsmith.services.comicvine_notes import extract_comicvine_issue_ids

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
        resolved_saved = None
        previous_volume_id = None
        warnings: list[str] = []

        # Resolve only the first stored issue ID initially. Preserve all IDs
        # in Notes and report failures without discarding normal search results.
        if saved_ids:
            try:
                resolved_saved = client.resolve_saved_issue(saved_ids[0])
                volume = resolved_saved.get("volume")
                if isinstance(volume, dict) and volume.get("id") is not None:
                    previous_volume_id = int(volume["id"])
                    if not any(item.get("id") == previous_volume_id for item in candidates):
                        candidates.append(volume)
            except ComicVineError as exc:
                warnings.append(f"Saved ComicVine issue ID {saved_ids[0]} could not be verified: {exc}")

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
