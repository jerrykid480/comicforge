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
    if query:
        if series and query.casefold().startswith(series.casefold()):
            # A manual query overrides the embedded title, including when the
            # user intentionally searches only the series name.
            title = query[len(series):].strip(" :,-")
        else:
            # A different manual phrase replaces the embedded series/title.
            series = query
            title = ""
    return series, title


@router.get("/status")
def gcd_status() -> dict[str, Any]:
    """Expose GCD search only after configured credentials are verified."""
    client = GCDClient(cache=cache_store)
    if not client.configured:
        return {"provider": "GCD", "configured": False, "authenticated": False, "enabled": False,
                "message": "Set GCD_USERNAME and GCD_PASSWORD in the container environment to enable GCD."}
    try:
        if not client.check_auth():
            return {"provider": "GCD", "configured": True, "authenticated": False, "enabled": False,
                    "message": "GCD credentials could not be verified by the API."}
        return {"provider": "GCD", "configured": True, "authenticated": True, "enabled": True}
    except GCDError as exc:
        return {"provider": "GCD", "configured": True, "authenticated": False, "enabled": False,
                "message": str(exc)}


@router.post("/search")
def search_gcd(request: GCDSearchRequest) -> dict[str, Any]:
    client = GCDClient(cache=cache_store)
    if not client.configured:
        raise HTTPException(status_code=503, detail="GCD search is disabled. Set GCD_USERNAME and GCD_PASSWORD in the container environment.")
    series, title = _split_query(request.query, request.series, request.title)
    if not series:
        raise HTTPException(status_code=422, detail="Enter a series name to search GCD.")
    try:
        candidates = client.search_everything(
            query=request.query or " ".join(part for part in (series, title) if part),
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
        message = str(exc).casefold()
        status = 429 if "rate limit" in message else (503 if "authentication" in message else 502)
        raise HTTPException(status_code=status, detail=str(exc)) from exc
