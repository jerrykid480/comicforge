import pytest

from archive_manager.api import providers


class FakeComicVineClient:
    def __init__(self, *, saved_volume, saved_issue, search_results):
        self.saved_volume = saved_volume
        if isinstance(self.saved_volume, dict):
            self.saved_volume.setdefault("image", {
                "medium_url": "https://images.example.test/saved-volume-cover.jpg",
            })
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


def test_verified_saved_id_shortcuts_broad_search_and_uses_saved_volume(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2016",
    }
    newer_volume = {
        "id": 200, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2025",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    client = FakeComicVineClient(saved_volume=saved_volume, saved_issue=saved_issue, search_results=[newer_volume])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {
        "status": "match", "reason": "Test cover match.",
    })

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2025", series_year="2025", issue_number="1",
        notes=_notes(), comic_path="Batman/Batman-001.cbz",
    ))

    assert result["saved_id_verification"]["verified"] is True
    assert result["previously_tagged_candidate"] is None
    assert result["search_skipped_for_verified_saved_id"] is True
    assert result["saved_issue_resolution"]["issue"]["id"] == 9001
    assert client.search_calls == []
    assert client.volume_calls == []
    assert [item["volume"]["id"] for item in result["candidates"]] == [100]
    assert result["automatic_selection"]["candidate"]["volume"]["id"] == 100
    assert result["automatic_selection"]["reason"] == "verified saved ComicVine ID and cover"



def test_annual_saved_volume_is_verified_using_filename_format_and_two_years(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman Annual", "publisher": {"name": "DC Comics"},
        "start_year": "2026",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2027-01-01",
        "volume": {"id": 100},
    }
    client = FakeComicVineClient(saved_volume=saved_volume, saved_issue=saved_issue, search_results=[])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {
        "status": "match", "reason": "Test cover match.",
    })

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", series_year="2026", year="2027", issue_number="001",
        notes=_notes(), comic_path="Batman 2026 Annual #001 (2027).cbz",
    ))

    assert result["saved_id_verification"]["verified"] is True
    assert result["search_skipped_for_verified_saved_id"] is True
    assert client.search_calls == []



def test_saved_issue_adjacent_cover_year_keeps_verified_fast_path(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2016",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    client = FakeComicVineClient(saved_volume=saved_volume, saved_issue=saved_issue, search_results=[])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {
        "status": "match", "reason": "Test cover match.",
    })

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2024", issue_number="1",
        notes=_notes(), comic_path="Batman/Batman-001 (2024).cbz",
    ))

    assert result["saved_id_verification"]["verified"] is True
    assert result["search_skipped_for_verified_saved_id"] is True
    assert client.search_calls == []


def test_saved_issue_cover_year_more_than_one_year_away_fails_verification(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2016",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2026-01-01",
        "volume": {"id": 100},
    }
    client = FakeComicVineClient(saved_volume=saved_volume, saved_issue=saved_issue, search_results=[])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {
        "status": "match", "reason": "Test cover match.",
    })

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2024", issue_number="1",
        notes=_notes(), comic_path="Batman/Batman-001 (2024).cbz",
    ))

    assert result["saved_id_verification"]["verified"] is False
    assert "cover year conflicts" in result["saved_id_verification"]["reason"]
    assert result["search_skipped_for_verified_saved_id"] is False

def test_annual_research_adds_format_qualified_series_query(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2026",
    }
    annual_volume = {
        "id": 200, "name": "Batman Annual", "publisher": {"name": "DC Comics"},
        "start_year": "2026",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2027-01-01",
        "volume": {"id": 100},
    }

    class AnnualSearchClient(FakeComicVineClient):
        def search_volumes(self, query, *, limit, offset):
            self.search_calls.append((query, limit, offset))
            found = [annual_volume] if query == "Batman Annual" else []
            return {"results": found, "number_of_total_results": len(found)}

    client = AnnualSearchClient(saved_volume=saved_volume, saved_issue=saved_issue, search_results=[])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {
        "status": "mismatch", "reason": "Cover mismatch.",
    })

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", series_year="2026",
        year="2027", issue_number="001", notes=_notes(),
        comic_path="Batman 2026 Annual #001 (2027).cbz",
    ))

    assert [call[0] for call in client.search_calls] == ["Batman", "Batman Annual"]
    assert 200 in [item["volume"]["id"] for item in result["candidates"]]


def test_force_search_bypasses_verified_saved_id_shortcut(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2016",
    }
    newer_volume = {
        "id": 200, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2025",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    client = FakeComicVineClient(saved_volume=saved_volume, saved_issue=saved_issue, search_results=[newer_volume])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {
        "status": "match", "reason": "Test cover match.",
    })

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2025", series_year="2025", issue_number="1",
        notes=_notes(), comic_path="Batman/Batman-001.cbz", force_search=True,
    ))

    assert result["saved_id_verification"]["verified"] is True
    assert result["search_skipped_for_verified_saved_id"] is False
    assert client.search_calls == [("Batman", 100, 0)]
    assert {item["volume"]["id"] for item in result["candidates"]} == {100, 200}


@pytest.mark.parametrize(
    ("include_title", "expected_query"),
    [
        (True, "Iron Man Extremis 2025"),
        (False, "Iron Man 2025"),
    ],
)
def test_initial_title_preference_changes_only_query_and_preserves_ranking_metadata(
    monkeypatch, include_title, expected_query,
):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2016",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    iron_man = {
        "id": 200, "name": "Iron Man", "publisher": {"name": "Marvel"},
        "start_year": "2018",
    }
    client = FakeComicVineClient(saved_volume=saved_volume, saved_issue=saved_issue, search_results=[iron_man])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)

    ranking_calls = []
    original_rank = providers.rank_volume_candidates

    def record_ranking(*args, **kwargs):
        ranking_calls.append(kwargs.copy())
        return original_rank(*args, **kwargs)

    monkeypatch.setattr(providers, "rank_volume_candidates", record_ranking)

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Iron Man", provider_query=expected_query,
        publisher="Marvel", year="2025", series_year="2018",
        title="Extremis", issue_number="1", notes=_notes(), force_search=True,
    ))

    assert client.search_calls == [(expected_query, 100, 0)]
    assert result["deep_search_queries"] == [expected_query]
    assert ranking_calls
    assert all(call.get("series") == "Iron Man" for call in ranking_calls)
    assert all(
        call.get("title") == "Extremis" and call.get("year") == "2018"
        for call in ranking_calls
    )


def test_research_without_initial_title_flag_keeps_original_query_behavior(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2016",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    iron_man = {
        "id": 200, "name": "Iron Man", "publisher": {"name": "Marvel"},
        "start_year": "2018",
    }
    client = FakeComicVineClient(saved_volume=saved_volume, saved_issue=saved_issue, search_results=[iron_man])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)

    providers.search_volumes(providers.VolumeSearchRequest(
        query="Iron Man", publisher="Marvel", year="2025", series_year="2018",
        title="Extremis", issue_number="1", notes=_notes(), force_search=True,
    ))

    assert client.search_calls == [("Iron Man Extremis 2025", 100, 0)]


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
    assert result["previously_tagged_candidate"]["volume"]["id"] == 100
    assert result["previously_tagged_candidate"]["saved_issue_id"] == 9001
    assert result["previously_tagged_candidate"]["saved_volume_id"] == 100
    assert result["previously_tagged_candidate"]["verification"]["status"] == "mismatch"
    assert result["previously_tagged_candidate"]["volume"]["image"]["medium_url"].endswith("saved-volume-cover.jpg")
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


def test_failed_saved_issue_fetches_volume_cover_details_for_manual_candidate(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2016",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    client = FakeComicVineClient(saved_volume=saved_volume, saved_issue=saved_issue, search_results=[])
    client.saved_volume.pop("image")

    def get_volume_with_cover(volume_id):
        client.volume_calls.append(volume_id)
        return {"results": {
            **client.saved_volume,
            "image": {"medium_url": "https://images.example.test/refreshed-volume-cover.jpg"},
        }}

    client.get_volume = get_volume_with_cover
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {
        "status": "mismatch", "reason": "Local cover differs from the saved issue cover.",
    })

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Iron Man", publisher="Marvel", year="2025", issue_number="1",
        notes=_notes(), comic_path="Iron Man/Iron-Man-001.cbz",
    ))

    assert client.volume_calls == [100]
    assert result["previously_tagged_candidate"]["volume"]["image"]["medium_url"].endswith(
        "refreshed-volume-cover.jpg"
    )


def test_conflicting_saved_volume_id_is_the_previously_tagged_manual_candidate(monkeypatch):
    issue_parent = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2016",
    }
    explicit_saved_volume = {
        "id": 200, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2025",
        "image": {"medium_url": "https://images.example.test/explicit-saved-volume.jpg"},
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    client = FakeComicVineClient(saved_volume=issue_parent, saved_issue=saved_issue, search_results=[])
    def get_explicit_saved_volume(volume_id):
        client.volume_calls.append(volume_id)
        assert volume_id == 200
        return {"results": explicit_saved_volume}

    client.get_volume = get_explicit_saved_volume
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {
        "status": "mismatch", "reason": "Local cover differs from the saved issue cover.",
    })

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2025", issue_number="1",
        notes="Tagged with ComicSmith. [Issue ID 9001] [Volume ID 200]",
        comic_path="Batman/Batman-001.cbz",
    ))

    assert client.volume_calls == [200]
    assert "Saved Volume ID conflicts" in result["previously_tagged_candidate"]["verification"]["reason"]
    assert result["previously_tagged_candidate"]["volume"]["id"] == 200
    assert result["previously_tagged_candidate"]["saved_volume_id"] == 200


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



def test_saved_cover_mismatch_blocks_verified_fast_path_and_requires_manual_review(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2025",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    client = FakeComicVineClient(
        saved_volume=saved_volume, saved_issue=saved_issue,
        search_results=[saved_volume],
    )
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {
        "status": "mismatch",
        "reason": "Local cover strongly differs from the saved ComicVine issue cover.",
        "perceptual_distance": 31,
        "difference_distance": 39,
    })

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2025", issue_number="1",
        notes=_notes(), comic_path="Batman/Batman-001.cbz",
    ))

    assert result["saved_id_verification"]["verified"] is False
    assert result["saved_cover_verification"]["status"] == "mismatch"
    assert result["saved_cover_requires_manual_review"] is True
    assert result["search_skipped_for_verified_saved_id"] is False
    assert result["saved_issue_resolution"] is None
    assert client.search_calls == [("Batman", 100, 0)]
    assert result["previously_tagged_candidate"]["volume"]["id"] == 100
    assert result["previously_tagged_candidate"]["cover_verification"]["status"] == "mismatch"
    assert all(candidate["volume"]["id"] != 100 for candidate in result["candidates"])
    assert all(
        evidence["code"] != "previous_volume_id"
        for candidate in result["candidates"]
        for evidence in candidate["evidence"]
    )


def test_unavailable_saved_cover_does_not_verify_saved_id(monkeypatch):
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
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {
        "status": "unavailable", "reason": "Cover image could not be loaded.",
    })

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2025", issue_number="1",
        notes=_notes(), comic_path="Batman/Batman-001.cbz",
    ))

    assert result["saved_id_verification"]["verified"] is True
    assert result["saved_cover_verification"]["status"] == "unavailable"
    assert result["saved_cover_requires_manual_review"] is True
    assert result["search_skipped_for_verified_saved_id"] is True



def test_saved_volume_without_issue_cover_cannot_auto_select(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2025",
    }
    client = FakeComicVineClient(
        saved_volume=saved_volume, saved_issue=None,
        search_results=[saved_volume],
    )
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2025",
        notes="Tagged with ComicSmith. [Volume ID 100]",
        comic_path="Batman/Batman-001.cbz",
    ))

    assert result["saved_cover_verification"]["status"] == "unavailable"
    assert result["saved_cover_requires_manual_review"] is True
    assert result["saved_id_verification"]["verified"] is False
    assert result["previously_tagged_candidate"]["volume"]["id"] == 100
    assert result["search_skipped_for_verified_saved_id"] is False



def test_saved_cover_mismatch_searches_filename_series_and_issue_number(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2025",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    filename_volume = {
        "id": 200, "name": "Iron Man", "publisher": {"name": "Marvel"},
        "start_year": "2024",
    }
    client = FakeComicVineClient(
        saved_volume=saved_volume, saved_issue=saved_issue,
        search_results=[filename_volume],
    )
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {
        "status": "mismatch", "reason": "Cover mismatch.",
    })

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2025", issue_number="1",
        notes=_notes(), comic_path="Iron Man 001 (2024).cbz",
    ))

    assert result["deep_search_triggered"] is True
    assert result["filename_evidence"]["series"] == "Iron Man"
    assert result["filename_evidence"]["issue_number"] == "001"
    assert result["deep_search_queries"] == ["Batman", "Iron Man"]
    assert [call[0] for call in client.search_calls] == ["Batman", "Iron Man"]
    assert [item["volume"]["id"] for item in result["candidates"]] == [200]


def test_filename_search_ranks_against_filename_not_stale_metadata(monkeypatch):
    batman = {"id": 100, "name": "Batman", "publisher": {"name": "DC Comics"}, "start_year": "2025"}
    iron_man = {"id": 200, "name": "Iron Man", "publisher": {"name": "Marvel"}, "start_year": "2024"}

    class QueryClient(FakeComicVineClient):
        def search_volumes(self, query, *, limit, offset):
            self.search_calls.append((query, limit, offset))
            found = [batman] if query == "Batman" else [iron_man]
            return {"results": found, "number_of_total_results": len(found)}

    client = QueryClient(saved_volume=batman, saved_issue={
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01", "volume": {"id": 100},
    }, search_results=[])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {"status": "mismatch", "reason": "Cover mismatch."})
    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2025", issue_number="1",
        notes=_notes(), comic_path="Iron Man 001 (2024).cbz",
    ))
    candidate_ids = [item["volume"]["id"] for item in result["candidates"]]
    assert candidate_ids == [200]
    assert result["previously_tagged_candidate"]["volume"]["id"] == 100
    assert 100 not in candidate_ids
    assert [call[0] for call in client.search_calls] == ["Batman", "Iron Man"]



def test_persistent_history_adds_volume_without_skipping_broad_search(monkeypatch):
    volume = {
        "id": 4050, "name": "Absolute Batman",
        "publisher": {"name": "DC Comics"}, "start_year": "2024",
    }

    class HistoryClient:
        search_calls = []

        def get_volume(self, volume_id):
            assert volume_id == 4050
            return {"results": volume}

        def search_volumes(self, query, *, limit, offset):
            self.search_calls.append(query)
            return {"results": [], "number_of_total_results": 0}

    client = HistoryClient()
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "find_identified_series", lambda *args: [{
        "volume_id": 4050, "series_name": "Absolute Batman",
        "publisher": "DC Comics", "series_start_year": "2024",
    }])

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Absolute Batman", publisher="DC Comics",
        year="2026", series_year="2024", issue_number="25",
    ))

    assert result["search_skipped_for_persistent_history"] is False
    assert result["search_skipped_for_verified_saved_id"] is False
    assert [item["volume"]["id"] for item in result["candidates"]] == [4050]
    assert client.search_calls == ["Absolute Batman"]



def test_series_search_continues_after_irrelevant_comicvine_page():
    unrelated = [
        {"id": 10, "name": "Nightwing Adventures Special"},
        {"id": 11, "name": "Batman"},
    ]
    matching = {
        "id": 1450, "name": "Nightwing",
        "publisher": {"name": "DC Comics"}, "start_year": "1996",
    }

    class PaginatedClient:
        def __init__(self):
            self.calls = []

        def search_volumes(self, query, *, limit, offset):
            self.calls.append((query, limit, offset))
            if offset == 0:
                return {"results": unrelated, "number_of_total_results": 3}
            if offset == 2:
                return {"results": [matching], "number_of_total_results": 3}
            return {"results": [], "number_of_total_results": 3}

    client = PaginatedClient()
    request = providers.VolumeSearchRequest(
        query="Nightwing", limit=2, max_pages=3,
    )

    candidates, info = providers._search_relevant_volumes(client, request, None)

    assert [item["id"] for item in candidates] == [1450]
    assert client.calls == [("Nightwing", 2, 0), ("Nightwing", 2, 2)]
    assert info["pages_fetched"] == 2
    assert info["pagination_stopped_for_irrelevance"] is False

def test_persistent_history_is_added_alongside_newer_search_results(monkeypatch):
    remembered = {
        "id": 4050, "name": "Nightwing",
        "publisher": {"name": "DC Comics"}, "start_year": "1996",
    }
    newer = {
        "id": 5050, "name": "Nightwing",
        "publisher": {"name": "DC Comics"}, "start_year": "2025",
    }

    class HistoryClient:
        def __init__(self):
            self.search_calls = []

        def get_volume(self, volume_id):
            assert volume_id == 4050
            return {"results": remembered}

        def search_volumes(self, query, *, limit, offset):
            self.search_calls.append((query, limit, offset))
            return {"results": [newer], "number_of_total_results": 1}

    client = HistoryClient()
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "find_identified_series", lambda *args: [{
        "volume_id": 4050, "series_name": "Nightwing",
        "publisher": "DC Comics", "series_start_year": "1996",
    }])

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Nightwing", publisher="DC Comics", series_year="2025",
    ))

    assert client.search_calls == [("Nightwing", 100, 0)]
    assert [item["volume"]["id"] for item in result["candidates"]] == [5050, 4050]
    assert result["search_skipped_for_persistent_history"] is False

def test_saved_id_without_local_cover_path_cannot_use_shortcut(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2025",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    client = FakeComicVineClient(
        saved_volume=saved_volume, saved_issue=saved_issue, search_results=[saved_volume],
    )
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2025", issue_number="1",
        notes=_notes(),
    ))

    assert result["saved_id_verification"]["verified"] is False
    assert result["saved_cover_verification"]["status"] == "unavailable"
    assert result["search_skipped_for_verified_saved_id"] is False
    assert client.search_calls == [("Batman", 100, 0)]




def test_filename_parser_drives_primary_search_without_comicinfo_series(monkeypatch):
    batman = {
        "id": 300, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2016",
    }
    client = FakeComicVineClient(saved_volume=None, saved_issue=None, search_results=[batman])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "find_identified_series", lambda *args: [])

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman - One Bad Day",
        year="2025",
        issue_number="1",
        comic_path="Batman - One Bad Day #1 (2025).cbz",
        use_filename_parser=True,
    ))

    assert client.search_calls == [
        ("Batman", 100, 0),
        ("Batman - One Bad Day", 100, 0),
    ]
    assert result["query"] == "Batman"
    assert result["filename_evidence"]["series"] == "Batman"
    assert result["filename_evidence"]["title"] == "One Bad Day"
    assert result["filename_readings"][0]["series"] == "Batman"
    assert any(
        reading["series"] == "Batman - One Bad Day"
        for reading in result["filename_readings"]
    )
    assert result["candidates"][0]["volume"]["id"] == 300


def test_issue_metadata_mapping_preserves_custom_series_when_other_fields_explain_volume():
    mapped = providers._comicvine_issue_to_comicinfo(
        {
            "issue_number": "1",
            "name": "Annual",
            "cover_date": "2027-01-01",
            "volume": {
                "name": "Batman 2026 Annual",
                "start_year": "2026",
                "publisher": {"name": "DC Comics"},
            },
        },
        {
            "series": "Batman",
            "title": "2026 Annual",
            "format": "Annual",
        },
    )

    assert mapped["series"] == "Batman"
    assert mapped["title"] == "Annual"



def test_failed_saved_cover_sorts_all_suggestions_by_score_not_filename_source(monkeypatch):
    saved_volume = {
        "id": 100, "name": "Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2016",
    }
    saved_issue = {
        "id": 9001, "issue_number": "1", "cover_date": "2025-01-01",
        "volume": {"id": 100},
    }
    filename_candidate = {
        "id": 200, "name": "Iron Man", "publisher": {"name": "DC Comics"},
        "start_year": "1980",
    }
    higher_scoring_candidate = {
        "id": 300, "name": "Iron Man - Demon in a Bottle",
        "publisher": {"name": "Marvel"}, "start_year": "2025",
    }

    class MultiQueryClient(FakeComicVineClient):
        def search_volumes(self, query, *, limit, offset):
            self.search_calls.append((query, limit, offset))
            results = (
                [higher_scoring_candidate]
                if "Demon in a Bottle" in query
                else [filename_candidate]
            )
            return {"results": results, "number_of_total_results": len(results)}

    client = MultiQueryClient(
        saved_volume=saved_volume, saved_issue=saved_issue, search_results=[],
    )
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {
        "status": "mismatch", "reason": "Local cover differs from the saved issue cover.",
    })

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Iron Man", publisher="Marvel", year="2025", issue_number="1",
        notes=_notes(), comic_path="Iron Man - Demon in a Bottle 001 (2025).cbz",
        use_filename_parser=True,
    ))

    assert result["previously_tagged_candidate"]["volume"]["id"] == 100
    assert [item["volume"]["id"] for item in result["candidates"]] == [300, 200]
    scores = {item["volume"]["id"]: item["score"] for item in result["candidates"]}
    assert scores[300] > scores[200]
    assert result["filename_candidate_ids"] == [200]



def test_inconclusive_saved_cover_is_neutral_when_other_identity_fields_agree(monkeypatch):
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
    monkeypatch.setattr(providers, "_verify_saved_issue_cover", lambda *args: {
        "status": "inconclusive", "reason": "Cover similarity is inconclusive.",
    })

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Batman", publisher="DC Comics", year="2025", issue_number="1",
        notes=_notes(), comic_path="Batman/Batman-001.cbz",
    ))

    assert result["saved_id_verification"]["verified"] is True
    assert result["saved_cover_verification"]["status"] == "inconclusive"
    assert result["saved_cover_requires_manual_review"] is True
    assert result["search_skipped_for_verified_saved_id"] is True
    assert result["previously_tagged_candidate"] is None
    assert client.search_calls == []


def test_valid_metadata_query_prevents_filename_series_override_and_alternate_searches(monkeypatch):
    official_volume = {
        "id": 300, "name": "Teenage Mutant Ninja Turtles: The Last Ronin - Training Day",
        "publisher": {"name": "IDW Publishing"}, "start_year": "2026",
    }
    client = FakeComicVineClient(saved_volume=None, saved_issue=None, search_results=[official_volume])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "find_identified_series", lambda *args: [])

    result = providers.search_volumes(providers.VolumeSearchRequest(
        query="Teenage Mutant Ninja Turtles: The Last Ronin - Training Day",
        publisher="IDW Publishing", year="2026", issue_number="1",
        comic_path="Batman - One Bad Day #1 (2026).cbz",
        use_filename_parser=True,
    ))

    assert client.search_calls == [
        ("Teenage Mutant Ninja Turtles: The Last Ronin - Training Day", 100, 0),
    ]
    assert result["query"] == "Teenage Mutant Ninja Turtles: The Last Ronin - Training Day"
    assert result["candidates"][0]["volume"]["id"] == 300


def test_filename_parser_fills_missing_issue_fields_without_replacing_metadata_series(monkeypatch):
    official_volume = {
        "id": 300, "name": "The Batman", "publisher": {"name": "DC Comics"},
        "start_year": "2022",
    }
    client = FakeComicVineClient(saved_volume=None, saved_issue=None, search_results=[official_volume])
    monkeypatch.setattr(providers, "ComicVineClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "find_identified_series", lambda *args: [])

    providers.search_volumes(providers.VolumeSearchRequest(
        query="The Batman", publisher="DC Comics",
        comic_path="The Batman 001 (2022).cbz",
        use_filename_parser=True,
    ))

    assert client.search_calls == [("The Batman", 100, 0)]
