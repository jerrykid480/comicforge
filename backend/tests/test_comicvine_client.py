import json
from urllib.parse import parse_qs, urlparse

import pytest

from archive_manager import __version__
from archive_manager.product_identity import PRODUCT_NAME
from archive_manager.services.comicvine import ComicVineClient, ComicVineError


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.payload[:size]


class FakeCache:
    def __init__(self):
        self.values = {}

    def get_json(self, category, key):
        return self.values.get((category, key))

    def put_json(self, category, key, value):
        self.values[(category, key)] = value


def test_search_uses_volume_resource_and_bounded_pagination():
    seen = []

    def opener(request, timeout):
        seen.append((request, timeout))
        return FakeResponse({"status_code": 1, "results": [], "number_of_total_results": 0})

    client = ComicVineClient("secret", min_interval=0, opener=opener)
    client.search_volumes(" Batman  ", limit=500, offset=999)
    assert seen[0][0].get_header("User-agent") == f"{PRODUCT_NAME}/{__version__} (metadata client)"
    params = parse_qs(urlparse(seen[0][0].full_url).query)
    assert params["resources"] == ["volume"]
    assert params["query"] == ["Batman"]
    assert params["limit"] == ["100"]
    assert params["offset"] == ["400"]


def test_search_results_are_cached():
    calls = []
    cache = FakeCache()

    def opener(request, timeout):
        calls.append(request)
        return FakeResponse({"status_code": 1, "results": [{"id": 1}]})

    client = ComicVineClient("secret", cache=cache, min_interval=0, opener=opener)
    assert client.search_volumes("Batman")["results"][0]["id"] == 1
    assert client.search_volumes("Batman")["results"][0]["id"] == 1
    assert len(calls) == 1


def test_rejects_missing_api_key():
    with pytest.raises(ComicVineError, match="not configured"):
        ComicVineClient(api_key=" ")


def test_rejects_provider_api_error():
    client = ComicVineClient("secret", min_interval=0,
        opener=lambda request, timeout: FakeResponse({"status_code": 100, "error": "Invalid API Key"}))
    with pytest.raises(ComicVineError, match="API error"):
        client.search_volumes("Batman")


def test_list_volume_issues_uses_bare_numeric_volume_filter_and_issue_cache():
    calls = []

    class Cache:
        def get_json(self, category, key):
            return None

        def put_json(self, category, key, value):
            calls.append(("cache", category, value))

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self, _limit):
            return b'{"status_code":1,"results":[{"id":123,"issue_number":"1"}]}'

    def opener(request, timeout):
        calls.append(("request", request.full_url))
        return Response()

    client = ComicVineClient(api_key="test-key", cache=Cache(), min_interval=0, opener=opener)
    payload = client.list_volume_issues(456, issue_number="007", year="2025", limit=25, offset=0)

    assert payload["results"][0]["id"] == 123
    params = parse_qs(urlparse(calls[0][1]).query)
    assert params["filter"] == ["volume:456,issue_number:7,cover_date:2025-1-1|2026-12-31"]
    assert params["limit"] == ["25"]
    assert params["offset"] == ["0"]
    assert "associated_images" in params["field_list"][0].split(",")
    assert calls[-1][1] == "issue_metadata"

def test_list_volume_issues_builds_volume_number_and_year_filter():
    calls = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self, _limit):
            return b'{"status_code":1,"results":[]}'

    def opener(request, timeout):
        calls.append(request.full_url)
        return Response()

    client = ComicVineClient(api_key="test-key", min_interval=0, opener=opener)
    client.list_volume_issues(456, issue_number="007", year="2025", limit=100, offset=0)

    params = parse_qs(urlparse(calls[0]).query)
    assert params["filter"] == ["volume:456,issue_number:7,cover_date:2025-1-1|2026-12-31"]
    assert params["limit"] == ["100"]
    assert params["offset"] == ["0"]


def test_list_volume_issues_allows_deep_volume_pagination():
    calls = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self, _limit):
            return b'{"status_code":1,"results":[]}'

    def opener(request, timeout):
        calls.append(request.full_url)
        return Response()

    client = ComicVineClient(api_key="test-key", min_interval=0, opener=opener)
    client.list_volume_issues(456, limit=100, offset=9900)
    params = parse_qs(urlparse(calls[0]).query)
    assert params["filter"] == ["volume:456"]
    assert params["offset"] == ["9900"]


def test_list_volume_issues_rejects_filter_delimiters_in_issue_number():
    client = ComicVineClient(api_key="test-key", min_interval=0, opener=lambda request, timeout: None)
    with pytest.raises(ValueError, match="Invalid ComicVine issue number filter"):
        client.list_volume_issues(456, issue_number="1,volume:999")


def test_list_volume_issues_uses_comictagger_multi_volume_filter():
    calls = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self, _limit):
            return b'{"status_code":1,"results":[]}'

    def opener(request, timeout):
        calls.append(request.full_url)
        return Response()

    client = ComicVineClient(api_key="test-key", min_interval=0, opener=opener)
    client.list_volume_issues([456, 789, 123], issue_number="007", year="2025", limit=100, offset=0)

    params = parse_qs(urlparse(calls[0]).query)
    assert params["filter"] == ["volume:123|456|789,issue_number:7,cover_date:2025-1-1|2026-12-31"]



def test_client_reserves_one_slot_for_each_outbound_request_and_not_cache_hits(tmp_path):
    from archive_manager.services.comicvine_rate_limiter import PersistentComicVineRateLimiter

    calls = []
    cache = FakeCache()
    limiter = PersistentComicVineRateLimiter(tmp_path / "settings.sqlite3")

    def opener(request, timeout):
        calls.append(request)
        return FakeResponse({"status_code": 1, "results": []})

    client = ComicVineClient("test-key", cache=cache, opener=opener, rate_limiter=limiter)
    client.search_volumes("Batman")
    client.search_volumes("Batman")

    assert len(calls) == 1
    with limiter._connect() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM comicvine_request_history"
        ).fetchone()[0]
    assert count == 1


def test_failed_http_attempts_still_reserve_request_slots(tmp_path):
    from urllib.error import URLError

    from archive_manager.services.comicvine_rate_limiter import PersistentComicVineRateLimiter

    limiter = PersistentComicVineRateLimiter(tmp_path / "settings.sqlite3")
    client = ComicVineClient(
        "test-key",
        opener=lambda request, timeout: (_ for _ in ()).throw(URLError("offline")),
        rate_limiter=limiter,
    )

    with pytest.raises(ComicVineError, match="Unable to contact ComicVine"):
        client.search_volumes("Batman")

    with limiter._connect() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM comicvine_request_history"
        ).fetchone()[0]
    assert count == 3
