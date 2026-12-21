"""Grand Comics Database issue lookup endpoints."""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from comicsmith.api.cache import cache_store
from comicsmith.services.gcd import GCDClient, GCDError, get_gcd_auth_status, set_gcd_auth_status

router = APIRouter(prefix="/api/providers/gcd", tags=["metadata providers"])


class GCDIssueRequest(BaseModel):
    reference: str = Field(min_length=1, max_length=500)


@router.get("/status")
def gcd_status() -> dict[str, Any]:
    """Return the authentication result cached during container startup."""
    return get_gcd_auth_status()


def _parse_gcd_issue_reference(reference: str) -> int:
    """Accept a numeric GCD issue ID or a comics.org issue URL."""
    value = reference.strip()
    if value.isdigit():
        issue_id = int(value)
    else:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in {"comics.org", "www.comics.org"}:
            raise HTTPException(status_code=422, detail="Enter a GCD issue ID or a URL from https://www.comics.org/issue/ID/.")
        match = re.fullmatch(r"/issue/(\d+)/?", parsed.path)
        if not match:
            raise HTTPException(status_code=422, detail="The URL must point directly to a GCD issue page, such as https://www.comics.org/issue/1234567/.")
        issue_id = int(match.group(1))
    if issue_id <= 0:
        raise HTTPException(status_code=422, detail="GCD issue ID must be a positive number.")
    return issue_id


@router.post("/issue")
def fetch_gcd_issue(request: GCDIssueRequest) -> dict[str, Any]:
    """Fetch one manually selected GCD issue by ID or canonical issue URL."""
    client = GCDClient(cache=cache_store)
    auth_status = get_gcd_auth_status()
    if not client.configured or not auth_status.get("enabled"):
        raise HTTPException(status_code=503, detail=auth_status.get("message", "GCD is disabled until credentials are verified at container startup."))
    issue_id = _parse_gcd_issue_reference(request.reference)
    try:
        candidate = client.fetch_issue(issue_id)
        return {
            "provider": "GCD",
            "candidate": candidate,
            "attribution": "Data from Grand Comics Database (GCD), https://www.comics.org/, licensed CC BY-SA 4.0.",
        }
    except GCDError as exc:
        message = str(exc).casefold()
        status = 429 if "rate limit" in message else (503 if "authentication" in message else 502)
        if status == 503:
            set_gcd_auth_status({"provider": "GCD", "configured": True, "authenticated": False, "enabled": False, "message": str(exc)})
        raise HTTPException(status_code=status, detail=str(exc)) from exc

