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



def test_gcd_api_status_returns_startup_cached_state(monkeypatch):
    from comicsmith.api.gcd import gcd_status
    monkeypatch.setattr(gcd, "_AUTH_STATUS", {
        "provider": "GCD", "configured": False, "authenticated": False,
        "enabled": False, "message": "GCD credentials are not configured.",
    })
    monkeypatch.setattr(GCDClient, "check_auth", lambda self: (_ for _ in ()).throw(AssertionError("status endpoint must not contact GCD")))
    status = gcd_status()
    assert status["configured"] is False
    assert status["authenticated"] is False
    assert status["enabled"] is False
    assert status["message"] == "GCD credentials are not configured."


def test_gcd_startup_authentication_is_cached(monkeypatch):
    monkeypatch.setenv("GCD_USERNAME", "reader")
    monkeypatch.setenv("GCD_PASSWORD", "secret")
    calls = []
    monkeypatch.setattr(GCDClient, "check_auth", lambda self: calls.append(True) or True)
    status = gcd.refresh_gcd_auth_status()
    assert status["enabled"] is True
    assert status["authenticated"] is True
    assert len(calls) == 1
    from comicsmith.api.gcd import gcd_status
    assert gcd_status()["enabled"] is True
    assert len(calls) == 1


def test_gcd_search_api_rejects_missing_credentials(monkeypatch):
    import pytest
    from fastapi import HTTPException
    from comicsmith.api.gcd import GCDSearchRequest, search_gcd
    monkeypatch.delenv("GCD_USERNAME", raising=False)
    monkeypatch.delenv("GCD_PASSWORD", raising=False)
    with pytest.raises(HTTPException) as error:
        search_gcd(GCDSearchRequest(query="Batman"))
    assert error.value.status_code == 503


def test_gcd_everything_search_finds_issue_links_and_hydrates_records(monkeypatch):
    from urllib.parse import parse_qs, urlparse

    monkeypatch.setattr(gcd, "_MIN_REQUEST_INTERVAL", 0)
    monkeypatch.setattr(gcd, "_LAST_REQUEST_AT", 0)
    seen = []

    class FakeResponse:
        def __init__(self, payload, is_json=False):
            self.raw = json.dumps(payload).encode() if is_json else payload.encode()
        def __enter__(self):
            return self
        def __exit__(self, *_args):
            return False
        def read(self, _limit):
            return self.raw

    def fake_opener(request, timeout):
        parsed = urlparse(request.full_url)
        seen.append(request.full_url)
        assert request.get_header("Authorization").startswith("Basic ")
        if parsed.path == "/searchNew/":
            params = parse_qs(parsed.query)
            assert params["q"] == ["Batman Daylight"]
            assert params["selected_facets"] == ["facet_model_name_exact:issue"]
            return FakeResponse('<a href="/issue/999/">Batman: Daylight</a><a href="/series/123/">Batman</a>')
        assert parsed.path == "/api/issue/999/"
        return FakeResponse({"results": {
            "number": "1", "title": "Daylight", "series_name": "Batman",
            "publication_date": "2026-06-02", "indicia_publisher": "DC Comics",
            "story_set": [], "cover": "https://www.comics.org/cover/999/",
        }}, is_json=True)

    client = GCDClient(opener=fake_opener, username="test-user", password="test-password")
    candidates = client.search_everything(
        query="Batman Daylight", series="Batman", title="Daylight",
        number="001-6", year="2026", publisher="DC Comics",
    )
    assert len(candidates) == 1
    assert candidates[0]["issue_id"] == 999
    assert candidates[0]["issue"]["title"] == "Daylight"
    assert candidates[0]["source_url"] == "https://www.comics.org/issue/999/"
    assert len(seen) == 2


def test_gcd_everything_parser_deduplicates_issue_links():
    from comicsmith.services.gcd import _GCDIssueLinkParser
    parser = _GCDIssueLinkParser()
    parser.feed('<a href="/issue/12/">Issue</a><a href="/issue/12/">Duplicate</a><a href="/series/8/">Series</a>')
    assert parser.issue_ids == [12]



def test_gcd_startup_authentication_logs_success(monkeypatch, caplog):
    import logging
    monkeypatch.setenv("GCD_USERNAME", "reader")
    monkeypatch.setenv("GCD_PASSWORD", "secret")
    monkeypatch.setattr(GCDClient, "check_auth", lambda self: True)
    with caplog.at_level(logging.INFO, logger="comicsmith.services.gcd"):
        status = gcd.refresh_gcd_auth_status()
    assert status["enabled"] is True
    assert "GCD startup verification: authentication successful. GCD search enabled." in caplog.text
    assert "secret" not in caplog.text


def test_gcd_startup_authentication_logs_missing_credentials(monkeypatch, caplog):
    import logging
    monkeypatch.delenv("GCD_USERNAME", raising=False)
    monkeypatch.delenv("GCD_PASSWORD", raising=False)
    with caplog.at_level(logging.WARNING, logger="comicsmith.services.gcd"):
        status = gcd.refresh_gcd_auth_status()
    assert status["enabled"] is False
    assert "credentials are not configured" in caplog.text
    assert "GCD search disabled" in caplog.text


def test_gcd_startup_authentication_logs_failure(monkeypatch, caplog):
    import logging
    monkeypatch.setenv("GCD_USERNAME", "reader")
    monkeypatch.setenv("GCD_PASSWORD", "secret")
    def fail_auth(self):
        raise gcd.GCDError("GCD authentication failed.")
    monkeypatch.setattr(GCDClient, "check_auth", fail_auth)
    with caplog.at_level(logging.ERROR, logger="comicsmith.services.gcd"):
        status = gcd.refresh_gcd_auth_status()
    assert status["enabled"] is False
    assert "authentication failed" in caplog.text
    assert "GCD search disabled" in caplog.text
    assert "secret" not in caplog.text


def test_gcd_issue_reference_accepts_numeric_id_and_full_url():
    from comicsmith.api.gcd import _parse_gcd_issue_reference
    assert _parse_gcd_issue_reference("1234567") == 1234567
    assert _parse_gcd_issue_reference(" https://www.comics.org/issue/1234567/ ") == 1234567
    assert _parse_gcd_issue_reference("https://comics.org/issue/1234567") == 1234567


def test_gcd_issue_reference_rejects_non_issue_urls():
    import pytest
    from fastapi import HTTPException
    from comicsmith.api.gcd import _parse_gcd_issue_reference
    for value in ("https://www.comics.org/series/123/", "https://example.com/issue/123/", "0", "abc"):
        with pytest.raises(HTTPException) as error:
            _parse_gcd_issue_reference(value)
        assert error.value.status_code == 422


def test_fetch_gcd_issue_returns_normalized_candidate(monkeypatch):
    monkeypatch.setattr(gcd, "_MIN_REQUEST_INTERVAL", 0)
    monkeypatch.setattr(gcd, "_LAST_REQUEST_AT", 0)
    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit):
            return json.dumps({"results": {
                "number": "1", "title": "Daylight", "series_name": "Batman",
                "publication_date": "2026-06-02", "indicia_publisher": "DC Comics",
                "cover": "https://www.comics.org/cover/999/",
            }}).encode()
    def fake_opener(request, timeout):
        assert request.full_url.endswith("/api/issue/999/")
        return FakeResponse()
    candidate = GCDClient(opener=fake_opener, username="reader", password="secret").fetch_issue(999)
    assert candidate["issue_id"] == 999
    assert candidate["series"]["name"] == "Batman"
    assert candidate["issue"]["title"] == "Daylight"
    assert candidate["source_url"] == "https://www.comics.org/issue/999/"
