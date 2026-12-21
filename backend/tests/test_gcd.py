import json

from comicsmith.api.gcd import _split_query
from comicsmith.services import gcd
from comicsmith.services.gcd import (
    GCDClient, _contains_title, _descriptor_number, _descriptor_title, _range_start,
)


def test_collected_range_uses_first_publication_number():
    assert _range_start("001-6") == "1"
    assert _range_start("1-6") == "1"
    assert _range_start("12") == "12"


def test_gcd_issue_descriptor_extracts_number_and_title():
    assert _descriptor_number("1 - Daylight") == "1"
    assert _descriptor_title("1 - Daylight") == "Daylight"
    assert _descriptor_title("#01: Daylight") == "Daylight"


def test_title_match_is_normalized_and_case_insensitive():
    assert _contains_title("Daylight", "daylight")
    assert _contains_title("Batman: Daylight", "Daylight")
    assert not _contains_title("Batman", "Daylight")


def test_gcd_search_matches_collected_edition_title_and_range(monkeypatch):
    monkeypatch.setattr(gcd, "_MIN_REQUEST_INTERVAL", 0)
    monkeypatch.setattr(gcd, "_LAST_REQUEST_AT", 0)
    payloads = {
        "/api/series/name/Batman/": {
            "results": [{
                "name": "Batman",
                "year_began": 2025,
                "publisher": "https://www.comics.org/api/publisher/54/",
                "publishing_format": "Ongoing",
                "issue_descriptors": ["1 - Daylight"],
                "active_issues": ["https://www.comics.org/api/issue/999/"],
            }]
        },
        "/api/issue/999/": {
            "results": {
                "number": "1",
                "title": "Daylight",
                "publication_date": "2026-06-02",
                "indicia_publisher": "DC Comics",
                "isbn": "9781799506225",
                "story_set": [],
                "cover": "https://www.comics.org/cover/999/",
            }
        },
    }

    class FakeResponse:
        def __init__(self, payload):
            self.raw = json.dumps(payload).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit):
            return self.raw

    def fake_opener(request, timeout):
        from urllib.parse import urlparse
        path = urlparse(request.full_url).path
        assert request.get_header("User-agent") == gcd.USER_AGENT
        import base64
        assert request.get_header("Authorization") == "Basic " + base64.b64encode(b"test-user:test-password").decode("ascii")
        return FakeResponse(payloads[path])

    candidates = GCDClient(opener=fake_opener, username="test-user", password="test-password").search_collected_editions(
        series="Batman", title="Daylight", number="001-6",
        year="2026", publisher="DC Comics",
    )

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate["issue"]["title"] == "Daylight"
    assert candidate["issue"]["isbn"] == "9781799506225"
    assert candidate["source_url"] == "https://www.comics.org/issue/999/"
    assert {item["code"] for item in candidate["evidence"]} == {
        "edition_title", "issue_number", "publication_year", "publisher",
    }


def test_manual_search_phrase_overrides_embedded_metadata():
    assert _split_query("Batman Daylight", "Batman", "Daylight") == ("Batman", "Daylight")
    assert _split_query("Batman", "Batman", "Daylight") == ("Batman", "")
    assert _split_query("Superman", "Batman", "Daylight") == ("Superman", "")



def test_gcd_requires_credentials(monkeypatch):
    monkeypatch.delenv("GCD_USERNAME", raising=False)
    monkeypatch.delenv("GCD_PASSWORD", raising=False)
    client = GCDClient()
    assert not client.configured
    import pytest
    with pytest.raises(gcd.GCDError, match="requires both"):
        client.search_collected_editions(series="Batman")


def test_gcd_authentication_check_uses_basic_auth(monkeypatch):
    import base64

    class FakeResponse:
        def __enter__(self):
            return self
        def __exit__(self, *_args):
            return False
        def read(self, _limit):
            return json.dumps({"results": []}).encode("utf-8")

    seen = {}
    def fake_opener(request, timeout):
        seen["authorization"] = request.get_header("Authorization")
        return FakeResponse()

    monkeypatch.setattr(gcd, "_MIN_REQUEST_INTERVAL", 0)
    monkeypatch.setattr(gcd, "_LAST_REQUEST_AT", 0)
    client = GCDClient(opener=fake_opener, username="reader", password="secret")
    assert client.check_auth()
    assert seen["authorization"] == "Basic " + base64.b64encode(b"reader:secret").decode("ascii")



def test_gcd_api_status_is_disabled_without_credentials(monkeypatch):
    from comicsmith.api.gcd import gcd_status
    monkeypatch.delenv("GCD_USERNAME", raising=False)
    monkeypatch.delenv("GCD_PASSWORD", raising=False)
    status = gcd_status()
    assert status["configured"] is False
    assert status["authenticated"] is False
    assert status["enabled"] is False


def test_gcd_search_api_rejects_missing_credentials(monkeypatch):
    import pytest
    from fastapi import HTTPException
    from comicsmith.api.gcd import GCDSearchRequest, search_gcd
    monkeypatch.delenv("GCD_USERNAME", raising=False)
    monkeypatch.delenv("GCD_PASSWORD", raising=False)
    with pytest.raises(HTTPException) as error:
        search_gcd(GCDSearchRequest(query="Batman"))
    assert error.value.status_code == 503



def test_gcd_title_filters_descriptors_before_issue_detail_requests(monkeypatch):
    calls = []
    client = GCDClient(username="test-user", password="test-password")

    def fake_get(path, category="provider_response", **_kwargs):
        calls.append(path)
        if path == "series/name/Batman":
            return {"results": [{
                "name": "Batman",
                "year_began": 2025,
                "issue_descriptors": [
                    "1 - The Other Story",
                    "1 - Daylight",
                    "2",
                ],
                "active_issues": [
                    "https://www.comics.org/api/issue/101/",
                    "https://www.comics.org/api/issue/102/",
                    "https://www.comics.org/api/issue/103/",
                ],
            }]}
        if path == "issue/102":
            return {"results": {
                "number": "1", "title": "Daylight",
                "publication_date": "2026-06-02",
            }}
        raise AssertionError(f"Unexpected GCD request: {path}")

    monkeypatch.setattr(client, "_get", fake_get)
    results = client.search_collected_editions(
        series="Batman", title="Daylight", number="001-6", year="2026"
    )

    assert [item["issue_id"] for item in results] == [102]
    assert calls == ["series/name/Batman", "issue/102"]


def test_gcd_requires_year_when_edition_title_is_missing(monkeypatch):
    client = GCDClient(username="test-user", password="test-password")
    calls = []

    def fake_get(path, category="provider_response", **_kwargs):
        calls.append(path)
        if path == "series/name/Batman/year/2026":
            return {"results": []}
        raise AssertionError(f"Unexpected GCD request: {path}")

    monkeypatch.setattr(client, "_get", fake_get)
    assert client.search_collected_editions(series="Batman") == []
    assert calls == []

    assert client.search_collected_editions(series="Batman", year="2026") == []
    assert calls == ["series/name/Batman/year/2026"]
