"""Authenticated Grand Comics Database client for collected-edition identification.

Credentials are supplied by container environment variables. Responses are cached
and requests are serialized to respect GCD registered-account rate limits.
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import re
import threading
import time
from typing import Any
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://www.comics.org/api"
USER_AGENT = "ComicSmith/0.1 (GCD catalog lookup)"
logger = logging.getLogger(__name__)
_TIMEOUT = 15.0
_MIN_REQUEST_INTERVAL = 2.5
_REQUEST_LOCK = threading.Lock()
_LAST_REQUEST_AT = 0.0


class _GCDIssueLinkParser(HTMLParser):
    """Collect issue links from GCD Everything search results."""
    def __init__(self) -> None:
        super().__init__()
        self.issue_ids: list[int] = []
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        href = dict(attrs).get("href") or ""
        match = re.search(r"/issue/(\d+)/", href)
        if match:
            issue_id = int(match.group(1))
            if issue_id not in self.issue_ids:
                self.issue_ids.append(issue_id)


class GCDError(RuntimeError):
    """GCD request or response error."""


_AUTH_STATUS_LOCK = threading.Lock()
_AUTH_STATUS: dict[str, Any] = {
    "provider": "GCD", "configured": False, "authenticated": False, "enabled": False,
    "message": "GCD credentials have not been checked yet.",
}


def get_gcd_auth_status() -> dict[str, Any]:
    """Return the authentication result cached for this container process."""
    with _AUTH_STATUS_LOCK:
        return dict(_AUTH_STATUS)


def set_gcd_auth_status(status: dict[str, Any]) -> None:
    """Update the process-wide GCD authentication state."""
    with _AUTH_STATUS_LOCK:
        _AUTH_STATUS.clear()
        _AUTH_STATUS.update(status)


def refresh_gcd_auth_status() -> dict[str, Any]:
    """Verify GCD credentials once during application startup and log the result."""
    client = GCDClient()
    if not client.configured:
        logger.warning("GCD startup verification: credentials are not configured. GCD search disabled.")
        status = {
            "provider": "GCD", "configured": False, "authenticated": False, "enabled": False,
            "message": "Set GCD_USERNAME and GCD_PASSWORD in the container environment to enable GCD.",
        }
    else:
        logger.info("GCD startup verification: credentials configured, checking authentication.")
        try:
            authenticated = client.check_auth()
            status = {
                "provider": "GCD", "configured": True, "authenticated": authenticated, "enabled": authenticated,
                **({} if authenticated else {"message": "GCD credentials could not be verified by the API."}),
            }
            if authenticated:
                logger.info("GCD startup verification: authentication successful. GCD search enabled.")
            else:
                logger.error("GCD startup verification: authentication could not be confirmed. GCD search disabled.")
        except GCDError as exc:
            status = {"provider": "GCD", "configured": True, "authenticated": False, "enabled": False, "message": str(exc)}
            logger.error("GCD startup verification: failed. GCD search disabled. Reason: %s", exc)
        except Exception as exc:
            status = {
                "provider": "GCD", "configured": True, "authenticated": False, "enabled": False,
                "message": "GCD authentication verification failed due to an unexpected error.",
            }
            logger.exception("GCD startup verification: unexpected error. GCD search disabled (%s).", type(exc).__name__)
    set_gcd_auth_status(status)
    return get_gcd_auth_status()


def _cache_key(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


class GCDClient:
    def __init__(self, cache: Any = None, *, opener=urlopen, timeout: float = _TIMEOUT, username: str | None = None, password: str | None = None):
        self.cache = cache
        self.opener = opener
        self.timeout = timeout
        self.username = username if username is not None else os.environ.get("GCD_USERNAME", "").strip()
        self.password = password if password is not None else os.environ.get("GCD_PASSWORD", "")

    @property
    def configured(self) -> bool:
        return bool(self.username and self.password)

    def check_auth(self) -> bool:
        """Verify configured credentials against the authenticated GCD API."""
        if not self.configured:
            return False
        payload = self._get("series", category="auth_check", use_cache=False)
        return isinstance(payload, dict) and isinstance(payload.get("results"), list)

    def _get(self, path: str, category: str = "provider_response", *, use_cache: bool = True) -> Any:
        if not self.configured:
            raise GCDError("GCD search requires both GCD_USERNAME and GCD_PASSWORD.")
        url = BASE_URL + "/" + path.strip("/") + "/"
        key = _cache_key(url)
        if use_cache and self.cache is not None:
            cached = self.cache.get_json(category, key)
            if cached is not None:
                return cached

        global _LAST_REQUEST_AT
        with _REQUEST_LOCK:
            wait = _MIN_REQUEST_INTERVAL - (time.monotonic() - _LAST_REQUEST_AT)
            if wait > 0:
                time.sleep(wait)
            credentials = base64.b64encode(f"{self.username}:{self.password}".encode("utf-8")).decode("ascii")
            request = Request(url, headers={
                "Accept": "application/json",
                "User-Agent": USER_AGENT,
                "Authorization": "Basic " + credentials,
            })
            try:
                with self.opener(request, timeout=self.timeout) as response:
                    raw = response.read(5 * 1024 * 1024 + 1)
                _LAST_REQUEST_AT = time.monotonic()
            except HTTPError as exc:
                if exc.code in (401, 403):
                    raise GCDError("GCD authentication failed. Check GCD_USERNAME and GCD_PASSWORD.") from exc
                if exc.code == 429:
                    retry_after = exc.headers.get("Retry-After", "unknown")
                    raise GCDError(f"GCD rate limit reached. Retry-After: {retry_after}.") from exc
                raise GCDError(f"GCD returned HTTP {exc.code}.") from exc
            except (URLError, TimeoutError, OSError) as exc:
                raise GCDError(f"Unable to contact GCD: {type(exc).__name__}.") from exc

        if len(raw) > 5 * 1024 * 1024:
            raise GCDError("GCD response exceeded the 5 MiB safety limit.")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise GCDError("GCD returned an invalid JSON response.") from exc
        if use_cache and self.cache is not None:
            self.cache.put_json(category, key, payload)
        return payload

    def fetch_issue(self, issue_id: int) -> dict[str, Any]:
        """Fetch and normalize a single GCD issue record by its numeric ID."""
        if isinstance(issue_id, bool) or not isinstance(issue_id, int) or issue_id <= 0:
            raise GCDError("A positive GCD issue ID is required.")
        payload = self._get(f"issue/{issue_id}", "issue_metadata")
        issue = payload.get("results", payload) if isinstance(payload, dict) else {}
        if not isinstance(issue, dict) or not issue:
            raise GCDError(f"GCD issue {issue_id} was not found or returned no issue details.")
        publication = str(issue.get("publication_date") or issue.get("key_date") or "")
        publisher_name = str(issue.get("indicia_publisher") or "")
        series_name = str(issue.get("series_name") or issue.get("series_name_display") or "GCD issue")
        return {
            "provider": "GCD",
            "issue_id": issue_id,
            "series": {
                "name": series_name,
                "year_began": publication[:4] if len(publication) >= 4 else "",
                "publisher": publisher_name,
            },
            "issue": issue,
            "score": 100,
            "evidence": [{
                "code": "manual_gcd_issue_id",
                "status": "exact",
                "score": 100,
                "observed": str(issue_id),
                "candidate": str(issue_id),
                "explanation": "This exact GCD issue record was fetched using the supplied issue ID or URL.",
            }],
            "source_url": f"https://www.comics.org/issue/{issue_id}/",
            "series_source_url": "",
        }

    def search_everything(self, *, query: str, series: str = "", title: str = "", number: str = "", year: str = "", publisher: str = "", limit: int = 20) -> list[dict[str, Any]]:
        """Search GCD Everything, then hydrate issue hits via the JSON API."""
        query = " ".join(query.split()).strip()
        if not query:
            return []
        if not self.configured:
            raise GCDError("GCD search requires both GCD_USERNAME and GCD_PASSWORD.")
        search_url = "https://www.comics.org/searchNew/?" + urlencode({"q": query, "selected_facets": "facet_model_name_exact:issue"})
        global _LAST_REQUEST_AT
        with _REQUEST_LOCK:
            wait = _MIN_REQUEST_INTERVAL - (time.monotonic() - _LAST_REQUEST_AT)
            if wait > 0:
                time.sleep(wait)
            credentials = base64.b64encode(f"{self.username}:{self.password}".encode("utf-8")).decode("ascii")
            request = Request(search_url, headers={"Accept": "text/html", "User-Agent": USER_AGENT, "Authorization": "Basic " + credentials})
            try:
                with self.opener(request, timeout=self.timeout) as response:
                    raw = response.read(5 * 1024 * 1024 + 1)
                _LAST_REQUEST_AT = time.monotonic()
            except HTTPError as exc:
                if exc.code in (401, 403):
                    raise GCDError("GCD authentication failed. Check GCD_USERNAME and GCD_PASSWORD.") from exc
                if exc.code == 429:
                    raise GCDError(f"GCD rate limit reached. Retry-After: {exc.headers.get('Retry-After', 'unknown')}.") from exc
                raise GCDError(f"GCD search returned HTTP {exc.code}.") from exc
            except (URLError, TimeoutError, OSError) as exc:
                raise GCDError(f"Unable to contact GCD search: {type(exc).__name__}.") from exc
        if len(raw) > 5 * 1024 * 1024:
            raise GCDError("GCD search response exceeded the 5 MiB safety limit.")
        parser = _GCDIssueLinkParser()
        parser.feed(raw.decode("utf-8", errors="replace"))
        issue_ids = parser.issue_ids[:min(limit, 8)]
        candidates: list[dict[str, Any]] = []
        start_number = _range_start(number)
        for issue_id in issue_ids:
            issue_payload = self._get(f"issue/{issue_id}", "issue_metadata")
            issue = issue_payload.get("results", issue_payload) if isinstance(issue_payload, dict) else {}
            if not isinstance(issue, dict):
                continue
            issue_title = str(issue.get("title") or issue.get("variant_name") or "").strip()
            issue_number = str(issue.get("number") or "").strip()
            publication = str(issue.get("publication_date") or issue.get("key_date") or "")
            issue_year = publication[:4] if len(publication) >= 4 else ""
            publisher_name = str(issue.get("indicia_publisher") or "")
            series_name = str(issue.get("series_name") or "")
            if start_number and issue_number and _normalize_number(issue_number) != _normalize_number(start_number):
                continue
            if year and year.isdigit() and len(year) == 4 and issue_year and issue_year != year:
                continue
            if publisher and publisher.casefold() not in publisher_name.casefold():
                continue
            score = 0
            evidence = []
            if title and issue_title:
                exact = _normalize_text(issue_title) == _normalize_text(title)
                contains = _contains_title(issue_title, title)
                points = 70 if exact else (45 if contains else 0)
                score += points
                evidence.append({"code": "edition_title", "status": "exact" if exact else ("close" if contains else "different"), "score": points, "observed": title, "candidate": issue_title, "explanation": "GCD issue title compared with the requested edition title."})
            if year and issue_year == year:
                score += 15
                evidence.append({"code": "publication_year", "status": "match", "score": 15, "observed": year, "candidate": issue_year, "explanation": "Publication year matches."})
            if start_number and issue_number:
                score += 20
                evidence.append({"code": "issue_number", "status": "match", "score": 20, "observed": start_number, "candidate": issue_number, "explanation": "Publication issue number matches."})
            if publisher and publisher.casefold() in publisher_name.casefold():
                score += 10
                evidence.append({"code": "publisher", "status": "match", "score": 10, "observed": publisher, "candidate": publisher_name, "explanation": "Publisher matches."})
            candidates.append({"provider": "GCD", "issue_id": issue_id, "series": {"name": series_name or series, "year_began": issue_year, "publisher": publisher_name}, "issue": issue, "score": score, "evidence": evidence, "source_url": f"https://www.comics.org/issue/{issue_id}/", "series_source_url": ""})
            if len(candidates) >= limit:
                break
        candidates.sort(key=lambda item: item["score"], reverse=True)
        return candidates

    def search_collected_editions(
        self, *, series: str, title: str = "", number: str = "", year: str = "",
        publisher: str = "", limit: int = 20,
    ) -> list[dict[str, Any]]:
        """Find likely GCD issue records using series, story/book title and publication clues."""
        series = " ".join(series.split()).strip()
        title = " ".join(title.split()).strip()
        if not series:
            return []

        year_value = int(year) if str(year).isdigit() and len(str(year)) == 4 else None
        start_number = _range_start(number)
        # GCD's year filter applies to the series start year, not the
        # publication year of a collected edition. Search by series name,
        # then verify the returned issue publication year.
        path = f"series/name/{quote(series, safe='')}"
        payload = self._get(path, "series_search")
        records = payload.get("results", []) if isinstance(payload, dict) else []
        if not isinstance(records, list):
            return []

        candidates: list[dict[str, Any]] = []
        if year_value:
            def year_distance(item: Any) -> int:
                try:
                    return abs(int(item.get("year_began")) - year_value)
                except (AttributeError, TypeError, ValueError):
                    return 9999
            records.sort(key=year_distance)
        for series_record in records[:60]:
            if not isinstance(series_record, dict):
                continue
            series_name = str(series_record.get("name") or "")
            series_year = str(series_record.get("year_began") or "")
            descriptors = series_record.get("issue_descriptors") or []
            issue_urls = series_record.get("active_issues") or []
            if not isinstance(descriptors, list) or not isinstance(issue_urls, list):
                continue

            for index, issue_url in enumerate(issue_urls):
                descriptor = str(descriptors[index]) if index < len(descriptors) else ""
                descriptor_number = _descriptor_number(descriptor)
                descriptor_title = _descriptor_title(descriptor)
                if start_number and descriptor_number and _normalize_number(descriptor_number) != _normalize_number(start_number):
                    continue
                if title and descriptor_title and not _contains_title(descriptor_title, title) and not start_number:
                    continue
                if title and not descriptor_title and not start_number:
                    continue
                issue_id_match = re.search(r"/issue/(\d+)/", str(issue_url))
                if not issue_id_match:
                    continue
                issue_id = int(issue_id_match.group(1))
                issue_payload = self._get(f"issue/{issue_id}", "issue_metadata")
                issue = issue_payload.get("results", issue_payload) if isinstance(issue_payload, dict) else {}
                if not isinstance(issue, dict):
                    continue
                issue_title = str(issue.get("title") or issue.get("variant_name") or descriptor_title).strip()
                if title and not _contains_title(issue_title, title):
                    continue
                issue_number = str(issue.get("number") or descriptor_number or "").strip()
                publication = str(issue.get("publication_date") or issue.get("key_date") or "")
                issue_year = publication[:4] if len(publication) >= 4 else series_year
                score = 0
                evidence = []
                if year_value and issue_year == str(year_value):
                    score += 15
                    evidence.append({
                        "code": "publication_year", "status": "match", "score": 15,
                        "observed": str(year_value), "candidate": issue_year,
                        "explanation": "Publication year matches.",
                    })
                elif year_value and issue_year:
                    score -= 10
                    evidence.append({
                        "code": "publication_year", "status": "conflict", "score": -10,
                        "observed": str(year_value), "candidate": issue_year,
                        "explanation": "Publication year differs.",
                    })
                if title:
                    exact = _normalize_text(issue_title) == _normalize_text(title)
                    score += 70 if exact else 45
                    evidence.append({
                        "code": "edition_title", "status": "exact" if exact else "close",
                        "score": 70 if exact else 45, "observed": title,
                        "candidate": issue_title,
                        "explanation": "GCD issue title matches the requested collected-edition title." if exact else "GCD issue title contains the requested title.",
                    })
                if start_number and issue_number:
                    exact_number = _normalize_number(issue_number) == _normalize_number(start_number)
                    score += 20 if exact_number else 0
                    evidence.append({
                        "code": "issue_number", "status": "match" if exact_number else "different",
                        "score": 20 if exact_number else 0, "observed": start_number,
                        "candidate": issue_number,
                        "explanation": "Collected-edition publication number matches." if exact_number else "Publication number differs.",
                    })
                publisher_name = str(issue.get("indicia_publisher") or "")
                if publisher and publisher.casefold() in publisher_name.casefold():
                    score += 10
                    evidence.append({
                        "code": "publisher", "status": "match", "score": 10,
                        "observed": publisher, "candidate": publisher_name,
                        "explanation": "Publisher matches.",
                    })
                candidates.append({
                    "provider": "GCD",
                    "issue_id": issue_id,
                    "series": {
                        "name": series_name,
                        "year_began": series_year,
                        "publisher": series_record.get("publisher"),
                        "publishing_format": series_record.get("publishing_format"),
                    },
                    "issue": issue,
                    "score": score,
                    "evidence": evidence,
                    "source_url": f"https://www.comics.org/issue/{issue_id}/",
                    "series_source_url": str(series_record.get("api_url") or ""),
                })
                if len(candidates) >= limit:
                    break
            if len(candidates) >= limit:
                break

        candidates.sort(key=lambda item: item["score"], reverse=True)
        return candidates


def _range_start(value: str) -> str:
    raw = str(value or "").strip()
    match = re.match(r"^0*(\d+(?:\.\d+)?)(?:\s*[-–]\s*\d+(?:\.\d+)?)?$", raw)
    return match.group(1) if match else raw


def _descriptor_number(value: str) -> str:
    match = re.match(r"^\s*#?\s*(\d+(?:\.\d+)?[A-Za-z]?)", value)
    return match.group(1) if match else ""


def _descriptor_title(value: str) -> str:
    return re.sub(r"^\s*#?\s*\d+(?:\.\d+)?[A-Za-z]?\s*[-:.,]*\s*", "", value).strip()


def _normalize_number(value: str) -> str:
    match = re.fullmatch(r"0*(\d+)(?:\.(\d+))?([a-z]?)", str(value or "").strip(), re.I)
    return (str(int(match.group(1))) + (("." + match.group(2)) if match.group(2) else "") + match.group(3).lower()) if match else str(value or "").strip().casefold()


def _normalize_text(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(value or "").casefold()))


def _contains_title(candidate: str, requested: str) -> bool:
    wanted = _normalize_text(requested)
    observed = _normalize_text(candidate)
    return bool(wanted and observed and (wanted == observed or wanted in observed or observed in wanted))
