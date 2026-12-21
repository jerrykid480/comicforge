"""Small server-side ComicVine API client with cache and conservative retries."""
from __future__ import annotations

import hashlib
import json
import os
import random
import time
import threading
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://comicvine.gamespot.com/api"
VOLUME_FIELDS = "id,name,aliases,start_year,publisher,count_of_issues,first_issue,last_issue,deck,description,image,site_detail_url"
ISSUE_FIELDS = "id,name,issue_number,cover_date,volume,deck,description,image,site_detail_url"

_REQUEST_LOCK = threading.Lock()
_LAST_REQUEST_AT = 0.0


class ComicVineError(RuntimeError):
    """Provider request, authentication, or response error."""


class ComicVineClient:
    def __init__(self, api_key: str | None = None, cache: Any = None, *,
                 timeout: float = 20.0, min_interval: float = 1.0, opener=urlopen):
        self.api_key = (api_key or os.environ.get("COMIC_VINE_API_KEY", "")).strip()
        if not self.api_key:
            raise ComicVineError("ComicVine API key is not configured. Set COMIC_VINE_API_KEY in the container settings.")
        self.cache = cache
        self.timeout = timeout
        self.min_interval = max(0.0, min_interval)
        self.opener = opener

    @staticmethod
    def _key(value: Any) -> str:
        raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(raw.encode()).hexdigest()

    def _request(self, endpoint: str, params: dict[str, Any], cache_category: str | None = None) -> Any:
        cache_key = self._key([endpoint, params])
        if self.cache and cache_category:
            cached = self.cache.get_json(cache_category, cache_key)
            if cached is not None:
                return cached

        query = dict(params, api_key=self.api_key, format="json")
        url = f"{BASE_URL}/{endpoint.strip('/')}/?{urlencode(query)}"
        for attempt in range(3):
            global _LAST_REQUEST_AT
            with _REQUEST_LOCK:
                wait = self.min_interval - (time.monotonic() - _LAST_REQUEST_AT)
                if wait > 0:
                    time.sleep(wait)
                _LAST_REQUEST_AT = time.monotonic()
            request = Request(url, headers={"User-Agent": "ComicSmith/0.1 (metadata client)", "Accept": "application/json"})
            try:
                with self.opener(request, timeout=self.timeout) as response:
                    payload = json.loads(response.read(8 * 1024 * 1024 + 1))
                if not isinstance(payload, dict) or payload.get("status_code") != 1:
                    code = payload.get("status_code") if isinstance(payload, dict) else None
                    raise ComicVineError(f"ComicVine returned an API error (status {code}).")
                if cache_category and self.cache:
                    self.cache.put_json(cache_category, cache_key, payload)
                return payload
            except HTTPError as exc:
                if exc.code in (420, 429, 500, 502, 503, 504) and attempt < 2:
                    retry_after = exc.headers.get("Retry-After")
                    try:
                        delay = min(30.0, max(1.0, float(retry_after))) if retry_after else (2 ** attempt) + random.random()
                    except ValueError:
                        delay = (2 ** attempt) + random.random()
                    time.sleep(delay)
                    continue
                if exc.code in (401, 403):
                    raise ComicVineError("ComicVine rejected the API key or access.") from exc
                raise ComicVineError(f"ComicVine request failed with HTTP {exc.code}.") from exc
            except (URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
                if attempt < 2:
                    time.sleep((2 ** attempt) + random.random())
                    continue
                raise ComicVineError(f"Unable to contact ComicVine: {type(exc).__name__}.") from exc
        raise ComicVineError("ComicVine request failed after retries.")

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

    def resolve_saved_issue(self, issue_id: int) -> dict[str, Any]:
        """Resolve saved issue ID and enrich its volume, without assuming validity."""
        issue_payload = self.get_issue(issue_id)
        issue = issue_payload.get("results")
        if not isinstance(issue, dict):
            raise ComicVineError("Saved ComicVine issue ID did not resolve to an issue.")
        volume = issue.get("volume")
        volume_id = volume.get("id") if isinstance(volume, dict) else None
        if volume_id:
            try:
                volume_payload = self.get_volume(int(volume_id))
                resolved_volume = volume_payload.get("results")
                if isinstance(resolved_volume, dict):
                    return {"issue": issue, "volume": resolved_volume}
            except ComicVineError:
                pass
        return {"issue": issue, "volume": volume if isinstance(volume, dict) else None}
