"""Rate-limited ComicVine client with persistent caching and request coalescing."""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from archive_manager import __version__
from archive_manager.product_identity import PRODUCT_NAME
from .comicvine_rate_limiter import PersistentComicVineRateLimiter, get_comicvine_rate_limiter
from .storage_paths import StoragePaths

BASE_URL = "https://comicvine.gamespot.com/api"
VOLUME_FIELDS = "id,name,aliases,start_year,publisher,count_of_issues,first_issue,last_issue,deck,description,image,site_detail_url"
ISSUE_FIELDS = "id,name,issue_number,cover_date,associated_images,volume,deck,description,image,site_detail_url,person_credits,character_credits,team_credits,location_credits,story_arc,story_arc_credits"

_REQUEST_LOCK = threading.Lock()
_BACKOFF_UNTIL = 0.0
_INFLIGHT_LOCK = threading.Lock()
_INFLIGHT: dict[str, dict[str, Any]] = {}
_PROGRESS_CALLBACK: ContextVar[Any] = ContextVar("comicvine_progress_callback", default=None)
_METRICS_LOCK = threading.Lock()
_METRICS: dict[str, Any] = {
    "requests": 0, "cache_hits": 0, "coalesced_requests": 0,
    "retries": 0, "rate_limit_responses": 0, "errors": 0,
    "last_request_at": None,
}


class ComicVineError(RuntimeError):
    """Provider request, authentication, or response error."""


def comicvine_usage() -> dict[str, Any]:
    """Return process-lifetime request counters without exposing credentials."""
    with _METRICS_LOCK:
        return dict(_METRICS)


def _metric(name: str, amount: int = 1) -> None:
    with _METRICS_LOCK:
        _METRICS[name] = int(_METRICS.get(name, 0)) + amount


def _record_request() -> None:
    with _METRICS_LOCK:
        _METRICS["requests"] += 1
        _METRICS["last_request_at"] = datetime.now(timezone.utc).isoformat()


@contextmanager
def comicvine_progress_callback(callback: Any):
    """Temporarily attach provider wait reporting to the current workflow."""
    token = _PROGRESS_CALLBACK.set(callback)
    try:
        yield
    finally:
        _PROGRESS_CALLBACK.reset(token)


def _report_rate_limit_wait(details: dict[str, object]) -> None:
    callback = _PROGRESS_CALLBACK.get()
    if callback is None:
        return
    seconds = max(1, int(float(details.get("wait_seconds", 0)) + 0.999))
    resource = str(details.get("resource", "resource"))
    callback(
        f"ComicVine {resource} request budget reached. Pausing for approximately "
        f"{seconds} seconds. The workflow will resume automatically."
    )


def comicvine_request_budget() -> dict[str, object]:
    """Return the configured credential's rolling request budget."""
    api_key = os.environ.get("COMIC_VINE_API_KEY", "").strip()
    limiter = get_comicvine_rate_limiter(StoragePaths().settings_database)
    return {
        "hourly_limit": limiter.HOURLY_LIMIT,
        "window_seconds": int(limiter.HOURLY_WINDOW),
        "by_resource": limiter.usage(api_key) if api_key else {},
    }


def comicvine_rate_limit_status() -> dict[str, object] | None:
    """Return the active in-process quota wait for the status endpoint."""
    limiter = get_comicvine_rate_limiter(StoragePaths().settings_database)
    return limiter.status(auto_run_only=True)


class ComicVineClient:
    def __init__(self, api_key: str | None = None, cache: Any = None, *,
                 timeout: float = 20.0, min_interval: float = 1.0, opener=urlopen,
                 rate_limiter: PersistentComicVineRateLimiter | None = None):
        self.api_key = (api_key or os.environ.get("COMIC_VINE_API_KEY", "")).strip()
        if not self.api_key:
            raise ComicVineError("ComicVine API key is not configured. Set COMIC_VINE_API_KEY in the container settings.")
        self.cache = cache
        self.timeout = timeout
        # min_interval=0 remains a supported test hook for isolated client tests.
        # Production clients use the persistent endpoint-scoped request budget.
        self.min_interval = max(0.0, min_interval)
        self.rate_limiter = rate_limiter if rate_limiter is not None else (
            None if self.min_interval == 0 else get_comicvine_rate_limiter(StoragePaths().settings_database)
        )
        self.opener = opener

    @staticmethod
    def _key(value: Any) -> str:
        raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(raw.encode()).hexdigest()

    def _cached(self, category: str | None, key: str) -> Any | None:
        if self.cache is None or category is None:
            return None
        cached = self.cache.get_json(category, key)
        if cached is not None:
            _metric("cache_hits")
        return cached

    def _request(self, endpoint: str, params: dict[str, Any], cache_category: str | None = None) -> Any:
        global _BACKOFF_UNTIL
        cache_key = self._key([endpoint, params])
        # Keep requests from clients with different credentials isolated.
        flight_key = self._key([cache_key, self.api_key])
        cached = self._cached(cache_category, cache_key)
        if cached is not None:
            return cached

        # Coalesce identical concurrent misses so only one provider request is made.
        with _INFLIGHT_LOCK:
            flight = _INFLIGHT.get(flight_key)
            leader = flight is None
            if leader:
                flight = {"event": threading.Event(), "result": None, "error": None}
                _INFLIGHT[flight_key] = flight
            else:
                _metric("coalesced_requests")

        if not leader:
            if not flight["event"].wait(self.timeout * 3 + 45):
                raise ComicVineError("Timed out waiting for an identical ComicVine request.")
            if flight["error"] is not None:
                raise ComicVineError(str(flight["error"]))
            return flight["result"]

        try:
            # A preceding request may have populated the cache before this
            # thread acquired the in-flight slot.
            cached = self._cached(cache_category, cache_key)
            if cached is not None:
                flight["result"] = cached
                return cached

            query = dict(params, api_key=self.api_key, format="json")
            url = f"{BASE_URL}/{endpoint.strip('/')}/?{urlencode(query)}"
            for attempt in range(3):
                if self.rate_limiter is not None:
                    wait_callback = _report_rate_limit_wait if _PROGRESS_CALLBACK.get() is not None else None
                    self.rate_limiter.acquire(endpoint, self.api_key, on_wait=wait_callback)
                with _REQUEST_LOCK:
                    backoff_wait = max(_BACKOFF_UNTIL - time.monotonic(), 0.0)
                if backoff_wait > 0:
                    time.sleep(backoff_wait)
                request = Request(url, headers={
                    "User-Agent": f"{PRODUCT_NAME}/{__version__} (metadata client)",
                    "Accept": "application/json",
                })
                try:
                    _record_request()
                    with self.opener(request, timeout=self.timeout) as response:
                        raw = response.read(8 * 1024 * 1024 + 1)
                    if len(raw) > 8 * 1024 * 1024:
                        raise ComicVineError("ComicVine response exceeded the 8 MiB safety limit.")
                    payload = json.loads(raw)
                    if not isinstance(payload, dict) or payload.get("status_code") != 1:
                        code = payload.get("status_code") if isinstance(payload, dict) else None
                        message = str(payload.get("error", "")) if isinstance(payload, dict) else ""
                        rate_limited = "rate limit" in message.casefold() or "too many requests" in message.casefold()
                        if rate_limited:
                            _metric("rate_limit_responses")
                            if attempt < 2:
                                _metric("retries")
                                delay = min(60.0, 2 ** (attempt + 1) + random.random())
                                with _REQUEST_LOCK:
                                    _BACKOFF_UNTIL = max(_BACKOFF_UNTIL, time.monotonic() + delay)
                                continue
                        raise ComicVineError(f"ComicVine returned an API error (status {code}).")
                    if cache_category and self.cache:
                        self.cache.put_json(cache_category, cache_key, payload)
                    flight["result"] = payload
                    return payload
                except HTTPError as exc:
                    if exc.code in (420, 429):
                        _metric("rate_limit_responses")
                    if exc.code in (420, 429, 500, 502, 503, 504) and attempt < 2:
                        _metric("retries")
                        retry_after = exc.headers.get("Retry-After")
                        try:
                            delay = min(60.0, max(1.0, float(retry_after))) if retry_after else (2 ** attempt) + random.random()
                        except (TypeError, ValueError):
                            delay = (2 ** attempt) + random.random()
                        with _REQUEST_LOCK:
                            _BACKOFF_UNTIL = max(_BACKOFF_UNTIL, time.monotonic() + delay)
                        continue
                    if exc.code in (401, 403):
                        raise ComicVineError("ComicVine rejected the API key or access.") from exc
                    raise ComicVineError(f"ComicVine request failed with HTTP {exc.code}.") from exc
                except (URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
                    if attempt < 2:
                        _metric("retries")
                        time.sleep((2 ** attempt) + random.random())
                        continue
                    raise ComicVineError(f"Unable to contact ComicVine: {type(exc).__name__}.") from exc
            raise ComicVineError("ComicVine request failed after retries.")
        except Exception as exc:
            flight["error"] = exc
            _metric("errors")
            raise
        finally:
            with _INFLIGHT_LOCK:
                flight["event"].set()
                _INFLIGHT.pop(flight_key, None)

    def search_volumes(self, query: str, *, limit: int = 100, offset: int = 0) -> dict[str, Any]:
        query = " ".join(query.split())
        if not query:
            raise ValueError("A series search query is required")
        limit = max(1, min(int(limit), 100))
        offset = max(0, min(int(offset), 400))
        return self._request("search", {
            "query": query, "resources": "volume", "limit": limit, "offset": offset,
            "field_list": VOLUME_FIELDS,
        }, "series_search")

    def list_volume_issues(
        self, volume_id: int | list[int] | tuple[int, ...], *,
        issue_number: str | None = None, year: str | int | None = None,
        limit: int = 100, offset: int = 0,
    ) -> dict[str, Any]:
        """List issues for one or more volumes with optional issue/year filters.

        ComicVine accepts pipe-separated volume IDs in one filter.
        Comma-separated filters are combined with AND semantics.
        """
        volume_ids = [volume_id] if isinstance(volume_id, int) else list(volume_id)
        normalized_ids = sorted(set(int(value) for value in volume_ids))
        if not normalized_ids or any(not 0 < value <= 2_147_483_647 for value in normalized_ids):
            raise ValueError("Invalid ComicVine volume ID")
        filters = ["volume:" + "|".join(str(value) for value in normalized_ids)]
        if issue_number is not None:
            number = str(issue_number).strip()
            if not number or any(char in number for char in ",|"):
                raise ValueError("Invalid ComicVine issue number filter")
            if not re.search(r"[./⁄¼½¾⅐⅑⅒⅓⅔⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞]", number):
                number = re.sub(r"^0+(?=\d)", "", number)
                filters.append(f"issue_number:{number}")
        if year is not None:
            year_text = str(year).strip()
            if not re.fullmatch(r"(?:19|20)\d{2}", year_text):
                raise ValueError("Invalid ComicVine issue year filter")
            year_value = int(year_text)
            filters.append(f"cover_date:{year_value}-1-1|{year_value + 1}-12-31")
        limit = max(1, min(int(limit), 100))
        # ComicVine pages are 100 records at most. Permit the full 10,000-record
        # API window so a selected volume can be loaded across all result pages.
        offset = max(0, min(int(offset), 9_900))
        return self._request("issues/", {
            "filter": ",".join(filters),
            "limit": limit,
            "offset": offset,
            "field_list": ISSUE_FIELDS,
        }, "issue_metadata")

    def search_issues_by_number(
        self, issue_number: str, *, year: str | int | None = None,
        limit: int = 100, offset: int = 0,
    ) -> dict[str, Any]:
        """Search one issue number across all ComicVine series in a single request."""
        number = str(issue_number).strip()
        if not number or any(char in number for char in ",|"):
            raise ValueError("Invalid ComicVine issue number filter")
        # ComicVine's issue-number filter does not reliably match leading zeros.
        number = re.sub(r"^0+(?=\d)", "", number)
        filters = ["issue_number:" + number]
        if year is not None:
            year_text = str(year).strip()
            if not re.fullmatch(r"(?:19|20)\d{2}", year_text):
                raise ValueError("Invalid ComicVine issue year filter")
            year_value = int(year_text)
            filters.append(f"cover_date:{year_value - 1}-01-01|{year_value + 1}-12-31")
        limit = max(1, min(int(limit), 100))
        offset = max(0, min(int(offset), 400))
        return self._request("issues/", {
            "filter": ",".join(filters),
            "limit": limit,
            "offset": offset,
            "field_list": ISSUE_FIELDS,
        }, "issue_metadata")
    def get_volume(self, volume_id: int) -> dict[str, Any]:
        if not 0 < int(volume_id) <= 2_147_483_647:
            raise ValueError("Invalid ComicVine volume ID")
        return self._request(f"volume/4050-{int(volume_id)}", {
            "field_list": VOLUME_FIELDS,
        }, "series_metadata")

    def get_issue(self, issue_id: int) -> dict[str, Any]:
        if not 0 < int(issue_id) <= 2_147_483_647:
            raise ValueError("Invalid ComicVine issue ID")
        return self._request(f"issue/4000-{int(issue_id)}", {
            "field_list": ISSUE_FIELDS,
        }, "issue_metadata")

    def resolve_saved_issue(self, issue_id: int, *, include_volume_details: bool = True) -> dict[str, Any]:
        """Resolve an issue ID and optionally enrich its parent volume."""
        issue_payload = self.get_issue(issue_id)
        issue = issue_payload.get("results")
        if not isinstance(issue, dict):
            raise ComicVineError("Saved ComicVine issue ID did not resolve to an issue.")
        volume = issue.get("volume")
        volume_id = volume.get("id") if isinstance(volume, dict) else None
        if include_volume_details and volume_id:
            try:
                volume_payload = self.get_volume(int(volume_id))
                resolved_volume = volume_payload.get("results")
                if isinstance(resolved_volume, dict):
                    return {"issue": issue, "volume": resolved_volume}
            except ComicVineError:
                # Keep the issue and embedded parent reference if optional enrichment fails.
                pass
        return {"issue": issue, "volume": volume if isinstance(volume, dict) else None}
