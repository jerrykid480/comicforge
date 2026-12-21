"""Grand Comics Database search endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from comicsmith.api.cache import cache_store
from comicsmith.services.gcd import GCDClient, GCDError, get_gcd_auth_status, set_gcd_auth_status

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
    """Return the authentication result cached during container startup."""
    return get_gcd_auth_status()


@router.post("/search")
def search_gcd(request: GCDSearchRequest) -> dict[str, Any]:
    client = GCDClient(cache=cache_store)
    auth_status = get_gcd_auth_status()
    if not client.configured or not auth_status.get("enabled"):
        raise HTTPException(status_code=503, detail=auth_status.get("message", "GCD search is disabled until credentials are verified at container startup."))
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
        if status == 503:
            set_gcd_auth_status({"provider": "GCD", "configured": True, "authenticated": False, "enabled": False, "message": str(exc)})
        raise HTTPException(status_code=status, detail=str(exc)) from exc
