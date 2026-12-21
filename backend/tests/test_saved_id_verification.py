from comicsmith.api import providers


class FakeComicVineClient:
    def __init__(self, *, saved_volume, saved_issue, search_results):
        self.saved_volume = saved_volume
        self.saved_issue = saved_issue
        self.search_results = search_results
        self.search_calls = []
        self.volume_calls = []

    def resolve_saved_issue(self, issue_id, *, include_volume_details=False):
        return {"issue": self.saved_issue, "volume": self.saved_volume}

    def get_volume(self, volume_id):
        self.volume_calls.append(volume_id)
        assert volume_id == self.saved_volume["id"]
        return {"results": self.saved_volume}

    def search_volumes(self, query, *, limit, offset):
        self.search_calls.append((query, limit, offset))
        return {"results": self.search_results, "number_of_total_results": len(self.search_results)}


def _notes():
    return "Tagged with ComicSmith using info from Comic Vine. [Issue ID 9001] [Volume ID 100]"


def test_verified_saved_id_skips_broad_search(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2025",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    client = FakeComicVineClient(saved_volume=saved_volume, saved_issue=saved_issue, search_results=[])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2025", issue_number="1",
        notes=_notes(),
    ))

    assert result["saved_id_verification"]["verified"] is True
    assert result["search_skipped_for_verified_saved_id"] is True
    assert result["saved_issue_resolution"]["issue"]["id"] == 9001
    assert client.search_calls == []
    assert client.volume_calls == []
    assert result["candidates"][0]["volume"]["id"] == 100


def test_wrong_saved_series_triggers_clean_broad_search(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2025",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    iron_man = {
        "id": 200, "name": "Iron Man", "publisher": {"name": "Marvel"},
        "start_year": "2025",
    }
    client = FakeComicVineClient(saved_volume=saved_volume, saved_issue=saved_issue, search_results=[iron_man])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Iron Man", publisher="Marvel", year="2025", issue_number="1",
        notes=_notes(),
    ))

    assert result["saved_id_verification"]["status"] == "mismatch"
    assert result["search_skipped_for_verified_saved_id"] is False
    assert result["saved_issue_resolution"] is None
    assert [item["volume"]["id"] for item in result["candidates"]] == [200]
    assert client.search_calls == [("Iron Man", 100, 0)]
    assert client.volume_calls == []
    assert all(
        evidence["code"] != "previous_volume_id"
        for candidate in result["candidates"]
        for evidence in candidate["evidence"]
    )


def test_saved_issue_number_mismatch_triggers_broad_search(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2025",
    }
    saved_issue = {
        "id": 9001, "issue_number": "2", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    matching_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2025",
    }
    client = FakeComicVineClient(saved_volume=saved_volume, saved_issue=saved_issue, search_results=[matching_volume])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2025", issue_number="1",
        notes=_notes(),
    ))

    assert result["saved_id_verification"]["verified"] is False
    assert "issue number" in result["saved_id_verification"]["reason"].lower()
    assert result["search_skipped_for_verified_saved_id"] is False
    assert client.search_calls == [("Batman", 100, 0)]
    assert client.volume_calls == []
    assert "previous_volume_id" not in {
        evidence["code"]
        for candidate in result["candidates"]
        for evidence in candidate["evidence"]
    }
