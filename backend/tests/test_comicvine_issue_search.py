from archive_manager.services import identification_engine as providers


class FakeClient:
    def __init__(self, pages):
        self.pages = pages
        self.offsets = []
        self.volume_ids = []
        self.filters = []

    def list_volume_issues(self, volume_ids, *, issue_number=None, year=None, limit, offset):
        ids = [volume_ids] if isinstance(volume_ids, int) else list(volume_ids)
        self.volume_ids.append(ids[0] if len(ids) == 1 else ids)
        self.offsets.append(offset)
        self.filters.append((issue_number, year))
        return self.pages[offset]


def issue(issue_id, number, volume_id=456, cover_date="2025-01-01"):
    return {
        "id": issue_id,
        "issue_number": str(number),
        "cover_date": cover_date,
        "volume": {"id": volume_id},
    }


def test_selected_volume_search_returns_all_issues_and_ranks_number_without_year(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 3,
            "results": [
                issue(10, "22", cover_date="2025-02-01"),
                issue(11, "23", cover_date="2026-01-01"),
                issue(12, "23", cover_date="2025-12-01"),
            ],
        }
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number="23", year="2026")
    )

    assert [item["issue"]["id"] for item in result["candidates"]] == [10, 11, 12]
    assert result["candidates"][0]["score"] == -10
    assert result["candidates"][1]["score"] == 60
    assert result["candidates"][2]["score"] == 60
    assert client.filters == [(None, None)]
    assert result["exact_match_count"] == 2
    assert client.offsets == [0]
    assert client.volume_ids == [456]
    assert result["excluded_wrong_volume"] == 0
    assert result["excluded_missing_volume"] == 0


def test_issue_search_matches_zero_padded_filename_number(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 1,
            "results": [issue(10, "1", cover_date="2027-01-01")],
        }
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number="001", year="2027")
    )

    assert [item["issue"]["id"] for item in result["candidates"]] == [10]
    assert result["exact_match_count"] == 1
    assert result["candidates"][0]["evidence"][0]["status"] == "exact"


def test_issue_search_excludes_issues_from_other_volumes(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 3,
            "results": [
                issue(10, "1", volume_id=111),
                issue(11, "1", volume_id=222),
                issue(12, "1", volume_id=456),
            ],
        }
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number="1")
    )

    assert [item["issue"]["id"] for item in result["candidates"]] == [12]
    assert result["excluded_wrong_volume"] == 2
    assert result["excluded_missing_volume"] == 0


def test_issue_search_does_not_stop_on_unrelated_exact_number(monkeypatch):
    first_page = [issue(index, "1", volume_id=999) for index in range(1, 101)]
    client = FakeClient({
        0: {
            "number_of_total_results": 101,
            "results": first_page,
        },
        100: {
            "number_of_total_results": 101,
            "results": [issue(501, "1", volume_id=456, cover_date="2026-01-01")],
        },
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number="1", max_pages=5)
    )

    assert client.offsets == [0, 100]
    assert [item["issue"]["id"] for item in result["candidates"]] == [501]
    assert result["excluded_wrong_volume"] == 100
    assert result["pages_fetched"] == 2


def test_issue_search_excludes_records_without_parent_volume(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 2,
            "results": [
                {"id": 10, "issue_number": "1"},
                {"id": 11, "issue_number": "1", "volume": None},
            ],
        }
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number="1")
    )

    assert result["candidates"] == []
    assert result["excluded_missing_volume"] == 2


def test_issue_search_accepts_prefixed_parent_volume_id(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 1,
            "results": [issue(10, "1", volume_id="4050-456")],
        }
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number="1")
    )

    assert [item["issue"]["id"] for item in result["candidates"]] == [10]


def test_issue_search_continues_past_unique_exact_number_match(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 200,
            "results": [issue(index, index) for index in range(1, 100)]
            + [issue(123, "123", cover_date="2026-01-01")],
        },
        100: {
            "number_of_total_results": 250,
            "results": [issue(index + 200, index + 200) for index in range(100)],
        },
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number="123", year="2026", max_pages=5)
    )

    assert client.offsets == [0, 100]
    assert [item["issue"]["id"] for item in result["candidates"] if item["issue"]["issue_number"] == "123"] == [123]
    assert result["pages_fetched"] == 2
    assert result["exact_match_count"] == 1
    assert result["pagination_stopped_for_unique_match"] is False


def test_issue_search_continues_when_exact_number_has_multiple_possible_matches(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 150,
            "results": [issue(index, index) for index in range(1, 100)]
            + [issue(123, "123", cover_date="2025-01-01")],
        },
        100: {
            "number_of_total_results": 150,
            "results": [issue(124, "123", cover_date="2026-01-01")],
        },
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number="123", year="2026", max_pages=5)
    )

    assert client.offsets == [0, 100]
    assert result["pages_fetched"] == 2
    assert result["exact_match_count"] == 2
    assert [item["issue"]["id"] for item in result["candidates"] if item["issue"]["issue_number"] == "123"] == [123, 124]
    assert result["pagination_stopped_for_unique_match"] is False



def test_selected_volume_search_fetches_beyond_five_pages_by_default(monkeypatch):
    pages = {
        offset: {
            "number_of_total_results": 6,
            "results": [issue(100 + offset, str(offset + 1))],
        }
        for offset in range(6)
    }
    client = FakeClient(pages)
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, limit=1)
    )

    assert client.offsets == [0, 1, 2, 3, 4, 5]
    assert len(result["candidates"]) == 6
    assert result["pagination_complete"] is True
    assert result["provider_results_fetched"] == 6


def test_issue_search_without_number_fetches_full_browsing_list(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 150,
            "results": [issue(index, index) for index in range(100)],
        },
        100: {
            "number_of_total_results": 150,
            "results": [issue(index + 100, index + 100) for index in range(50)],
        },
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number=None, max_pages=5)
    )

    assert client.offsets == [0, 100]
    assert len(result["candidates"]) == 150
    assert result["pagination_stopped_for_unique_match"] is False



def test_selected_volume_search_keeps_all_issues_when_requested_number_is_absent(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 2,
            "results": [issue(10, "1"), issue(11, "2")],
        }
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number="99")
    )

    assert result["exact_match_count"] == 0
    assert [item["issue"]["id"] for item in result["candidates"]] == [10, 11]
    assert client.filters == [(None, None)]
    assert client.volume_ids == [456]


def test_issue_search_without_requested_number_keeps_selected_series_list(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 2,
            "results": [issue(10, "1"), issue(11, "2")],
        }
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number=None)
    )

    assert [item["issue"]["id"] for item in result["candidates"]] == [10, 11]
    assert result["exact_match_count"] == 0



def test_issue_metadata_maps_comicvine_person_roles_and_related_entities(monkeypatch):
    class DetailClient:
        def get_issue(self, issue_id):
            assert issue_id == 123
            return {"results": {
                "id": 123,
                "name": "The Dark Knight Returns",
                "issue_number": "1",
                "cover_date": "1986-02-01",
                "deck": "A future Gotham.",
                "site_detail_url": "https://comicvine.gamespot.com/issue/123/",
                "volume": {"name": "Batman", "publisher": {"name": "DC Comics"}},
                "person_credits": [
                    {"name": "Frank Miller", "role": "Writer"},
                    {"name": "Frank Miller", "role": "Penciler"},
                    {"name": "Klaus Janson", "role": "Inker"},
                    {"name": "Lynn Varley", "role": "Colorist"},
                    {"name": "John Costanza", "role": "Letterer"},
                    {"name": "Frank Miller", "role": "Cover Artist"},
                    {"name": "Dennis O'Neil", "role": "Editor"},
                    {"name": "Unmapped Person", "role": "Photographer"},
                    {"name": "Alex Ross", "role": "Artist, Cover"},
                ],
                "character_credits": [{"name": "Batman"}, {"name": "Joker"}],
                "team_credits": [{"name": "Justice League"}],
                "location_credits": [{"name": "Gotham City"}],
                "story_arc": {"name": "The Dark Knight Returns"},
            }}

    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: DetailClient())
    result = providers.get_issue_metadata(providers.IssueMetadataRequest(issue_id=123))

    assert result["metadata"] == {
        "series": "Batman",
        "issue_number": "1",
        "title": "The Dark Knight Returns",
        "publisher": "DC Comics",
        "summary": "A future Gotham.",
        "web": "https://comicvine.gamespot.com/issue/123/",
        "year": "1986",
        "month": "2",
        "day": "1",
        "writer": "Frank Miller",
        "penciller": "Frank Miller, Alex Ross",
        "inker": "Klaus Janson, Alex Ross",
        "colorist": "Lynn Varley",
        "letterer": "John Costanza",
        "cover_artist": "Frank Miller, Alex Ross",
        "editor": "Dennis O'Neil",
        "characters": "Batman, Joker",
        "teams": "Justice League",
        "locations": "Gotham City",
        "story_arc": "The Dark Knight Returns",
    }


def test_issue_metadata_returns_not_found_for_missing_issue(monkeypatch):
    class DetailClient:
        def get_issue(self, issue_id):
            return {"results": None}

    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: DetailClient())
    from archive_manager.services.application_errors import ApplicationError
    import pytest

    with pytest.raises(ApplicationError) as error:
        providers.get_issue_metadata(providers.IssueMetadataRequest(issue_id=123))
    assert error.value.status_code == 404


def test_issue_search_uses_cover_to_distinguish_same_number_and_year_variants(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 2,
            "results": [
                issue(101, "1", cover_date="2025-01-01"),
                issue(102, "1", cover_date="2025-01-01"),
            ],
        }
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)
    monkeypatch.setattr(
        providers,
        "_local_comic_page_hashes",
        lambda path: [object()],
    )
    monkeypatch.setattr(
        providers,
        "_compare_issue_cover",
        lambda hashes, candidate: {
            "status": "match" if candidate["id"] == 102 else "mismatch",
            "reason": "test cover comparison",
        },
    )

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(
            volume_id=456, issue_number="1", year="2025", comic_path="/comics/test.cbz"
        )
    )

    assert [item["issue"]["id"] for item in result["candidates"]] == [102, 101]
    assert result["candidates"][0]["cover_verification"]["status"] == "match"
    assert result["candidates"][1]["cover_verification"]["status"] == "mismatch"

def test_issue_cover_comparison_ignores_associated_images(monkeypatch):
    from types import SimpleNamespace
    from archive_manager.services import cover_matching

    local_hash = SimpleNamespace(perceptual_hash=0, difference_hash=0, average_hash=0)
    fetched_urls = []

    def fetch_image(url, _cache):
        fetched_urls.append(url)
        return b"primary"

    monkeypatch.setattr(cover_matching, "fetch_provider_image", fetch_image)
    monkeypatch.setattr(
        cover_matching,
        "compute_cover_hashes",
        lambda _data: SimpleNamespace(
            perceptual_hash=30, difference_hash=30, average_hash=30,
        ),
    )
    monkeypatch.setattr(
        cover_matching,
        "compute_contrast_normalized_cover_hashes",
        lambda _data: SimpleNamespace(
            perceptual_hash=30, difference_hash=30, average_hash=30,
        ),
    )
    monkeypatch.setattr(cover_matching, "hamming_distance", lambda left, right: abs(left - right))

    result = providers._compare_issue_cover([local_hash], {
        "image": {"original_url": "https://comicvine.gamespot.com/primary.jpg"},
        "associated_images": [{
            "id": 2, "original_url": "https://comicvine.gamespot.com/alternate.jpg",
        }],
    })

    assert result["status"] == "mismatch"
    assert result["provider_images_compared"] == 1
    assert fetched_urls == ["https://comicvine.gamespot.com/primary.jpg"]


def test_issue_cover_image_urls_use_only_trusted_primary_resolutions():
    urls = providers._issue_cover_image_urls({
        "image": {
            "original_url": "https://comicvine.gamespot.com/cover.jpg",
            "medium_url": "https://comicvine.gamespot.com/cover.jpg",
            "small_url": "https://static.comicvine.com/cover-small.jpg",
        },
        "associated_images": [
            {"original_url": "https://comicvine.gamespot.com/cover.jpg"},
            {"original_url": "https://example.com/untrusted.jpg"},
            {"original_url": "http://comicvine.gamespot.com/insecure.jpg"},
            {"original_url": "https://static.comicvine.com/alternate.jpg"},
        ],
    })

    assert urls == [
        "https://comicvine.gamespot.com/cover.jpg",
        "https://static.comicvine.com/cover-small.jpg",
    ]

def test_batch_issue_search_uses_one_provider_query_for_all_candidate_volumes(monkeypatch):
    class Client:
        def __init__(self):
            self.calls = []

        def list_volume_issues(self, volume_ids, *, issue_number, year, limit, offset):
            self.calls.append((volume_ids, issue_number, year, limit, offset))
            return {
                "number_of_total_results": 2,
                "results": [
                    {"id": 801, "issue_number": "1", "cover_date": "2025-01-01", "volume": {"id": 100}},
                    {"id": 802, "issue_number": "1", "cover_date": "1996-01-01", "volume": {"id": 200}},
                ],
            }

    client = Client()
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)
    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_ids=[100, 200], issue_number="1", year="2025")
    )

    assert client.calls == [([100, 200], "1", "2025", 100, 0)]
    assert {item["issue"]["volume"]["id"] for item in result["candidates"]} == {100, 200}
    assert result["volume_ids"] == [100, 200]
    assert len(result["candidates"]) == 2



def test_volume_search_query_includes_title_and_year():
    assert providers._build_volume_search_query("Batman", "The Dark Knight Returns", "1986") == (
        "Batman The Dark Knight Returns 1986"
    )


def test_volume_search_query_omits_title_already_in_series_and_invalid_year():
    assert providers._build_volume_search_query("Batman The Dark Knight", "The Dark Knight", "Spring 1986") == (
        "Batman The Dark Knight"
    )



def test_issue_search_returns_shared_backend_selection_for_manual_identification(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 2,
            "results": [issue(101, "1"), issue(102, "1")],
        }
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(
            volume_id=456, issue_number="1", preferred_saved_issue_id=102,
        )
    )

    assert result["automatic_selection"]["issue"]["id"] == 102
    assert result["automatic_selection_reason"] == "the verified saved ComicVine issue ID"


def test_cross_volume_search_returns_shared_backend_series_selection(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 2,
            "results": [
                issue(201, "1", volume_id="4050-100", cover_date="2025-01-01"),
                issue(202, "1", volume_id="4050-200", cover_date="2024-01-01"),
            ],
        }
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)
    possible_volumes = [
        {"volume": {"id": 100, "name": "Batman"}},
        {"volume": {"id": 200, "name": "Batman (2024)"}},
    ]

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(
            volume_ids=[100, 200], selection_volumes=possible_volumes,
            issue_number="1", year="2025",
        )
    )

    assert result["cross_volume_selection"]["volume"]["id"] == 100
    assert result["cross_volume_selection"]["issue"]["id"] == 201


def test_manual_metadata_proposal_uses_shared_builder_when_enrichment_is_unavailable(monkeypatch):
    class UnavailableClient:
        def get_issue(self, issue_id):
            raise providers.ComicVineError("ComicVine API key is not configured.")

    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: UnavailableClient())
    volume = {
        "id": 100, "name": "Batman", "count_of_issues": 50,
        "publisher": {"name": "DC Comics"}, "start_year": 2024,
    }
    selected_issue = {
        "id": 200, "issue_number": "1", "name": "First Issue",
        "cover_date": "2024-01-01", "deck": "A first issue.",
        "volume": {"id": 100},
    }
    result = providers.get_issue_metadata(providers.IssueMetadataRequest(
        issue_id=200,
        existing_metadata={"series": "Batman", "notes": "Scraped metadata from ComicVine [CVDB200]"},
        selected_volume=volume,
        selected_issue=selected_issue,
    ))

    notes = result["metadata"]["notes"]
    assert result["enrichment_error"]
    assert result["metadata"]["title"] == "First Issue"
    assert result["metadata"]["count"] == "50"
    assert notes.count("Tagged with ComicForge") == 1
    assert "Scraped metadata" not in notes
    assert "[Volume ID 100] [Issue ID 200]" in notes


def test_manual_issue_confirmation_records_series_history_without_saving_metadata(tmp_path, monkeypatch):
    from archive_manager.services import storage_paths
    from archive_manager.services.app_settings import AppSettingsStore
    from archive_manager.services.identification_history import find_series

    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)

    class DetailClient:
        def get_issue(self, issue_id):
            assert issue_id == 123
            return {"results": {
                "id": 123,
                "cover_date": "2025-03-01",
                "volume": {"id": 456},
            }}

    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: DetailClient())
    result = providers.get_issue_metadata(providers.IssueMetadataRequest(
        issue_id=123,
        existing_metadata={},
        selected_volume={
            "id": 456,
            "name": "Batman",
            "start_year": "2025",
            "publisher": {"name": "DC Comics"},
        },
        selected_issue={
            "id": 123,
            "issue_number": "1",
            "cover_date": "2025-03-01",
            "volume": {"id": 456},
        },
    ))

    assert result["metadata"]["series"] == "Batman"
    matches = find_series("Batman", "DC Comics")
    assert len(matches) == 1
    assert matches[0]["volume_id"] == 456
    assert matches[0]["series_start_year"] == "2025"


def test_issue_metadata_lookup_without_manual_confirmation_does_not_record_series_history(tmp_path, monkeypatch):
    from archive_manager.services import storage_paths
    from archive_manager.services.app_settings import AppSettingsStore
    from archive_manager.services.identification_history import find_series

    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)

    class DetailClient:
        def get_issue(self, issue_id):
            return {"results": {
                "id": issue_id,
                "cover_date": "2025-03-01",
                "volume": {
                    "id": 456,
                    "name": "Batman",
                    "start_year": "2025",
                    "publisher": {"name": "DC Comics"},
                },
            }}

    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: DetailClient())
    providers.get_issue_metadata(providers.IssueMetadataRequest(issue_id=123))

    assert find_series("Batman", "DC Comics") == []



def test_api_maps_identification_application_errors_to_http_responses():
    from fastapi.testclient import TestClient
    from archive_manager.main import app

    response = TestClient(app).post("/api/providers/comicvine/issue-metadata", json={"issue_id": 123, "selected_volume": {"id": 1}})

    assert response.status_code == 422
    assert response.json() == {"detail": "Selected volume and issue must be supplied together."}
