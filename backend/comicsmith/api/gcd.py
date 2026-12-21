"""Grand Comics Database search endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from comicsmith.api.cache import cache_store
from comicsmith.services.gcd import GCDClient, GCDError

router = APIRouter(prefix="/api/providers/gcd", tags=["metadata providers"])


class GCDSearchRequest(BaseModel):
    query: str = Field(default="", max_length=200)
    series: str = Field(default="", max_length=160)
    title: str = Field(default="", max_length=160)
    number: str = Field(default="", max_length=32)
    year: str = Field(default="", max_length=8)
    publisher: str = Field(default="", max_length=120)
    limit: int = Field(default=20, ge=1, le=50)


def _split_query(query: str, series: str, title: str) -> tuple[str, str]:
    query = " ".join(query.split()).strip()
    series = " ".join(series.split()).strip()
    title = " ".join(title.split()).strip()
    if series and query.casefold().startswith(series.casefold()):
        remainder = query[len(series):].strip(" :,-")
        if remainder:
            title = remainder
    elif query and not series:
        # The final word(s) are treated as an edition title only when the
        # caller supplied a separate title. Otherwise search the whole phrase
        # as a possible series name rather than guessing its segmentation.
        series = query
    return series, title


@router.post("/search")
def search_gcd(request: GCDSearchRequest) -> dict[str, Any]:
    series, title = _split_query(request.query, request.series, request.title)
    if not series:
        raise HTTPException(status_code=422, detail="Enter a series name to search GCD.")
    try:
        candidates = GCDClient(cache=cache_store).search_collected_editions(
            series=series, title=title, number=request.number, year=request.year,
            publisher=request.publisher, limit=request.limit,
        )
        return {
            "provider": "GCD",
            "query": request.query,
            "series_query": series,
            "title_query": title,
            "candidate_count": len(candidates),
            "candidates": candidates,
            "attribution": "Data from Grand Comics Database (GCD), https://www.comics.org/, licensed CC BY-SA 4.0.",
        }
    except GCDError as exc:
        status = 429 if "rate limit" in str(exc).casefold() else 502
        raise HTTPException(status_code=status, detail=str(exc)) from exc
