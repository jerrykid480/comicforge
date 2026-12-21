from comicsmith.api import providers


class FakeClient:
    def __init__(self, pages):
        self.pages = pages
        self.offsets = []
        self.volume_ids = []

    def list_volume_issues(self, volume_id, *, limit, offset):
        self.volume_ids.append(volume_id)
        self.offsets.append(offset)
        return self.pages[offset]


def issue(issue_id, number, volume_id=456, cover_date="2025-01-01"):
    return {
        "id": issue_id,
        "issue_number": str(number),
        "cover_date": cover_date,
        "volume": {"id": volume_id},
    }


def test_issue_search_ranks_exact_number_and_year(monkeypatch):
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

    assert [item["issue"]["id"] for item in result["candidates"]] == [11, 12]
    assert result["candidates"][0]["score"] == 80
    assert result["exact_match_count"] == 2
    assert client.offsets == [0]
    assert client.volume_ids == [456]
    assert result["excluded_wrong_volume"] == 0
    assert result["excluded_missing_volume"] == 0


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


def test_issue_search_loads_selected_volume_pages_even_after_exact_match(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 150,
            "results": [issue(index, index) for index in range(1, 101)],
        },
        100: {
            "number_of_total_results": 150,
            "results": [issue(123, "123", cover_date="2026-01-01")],
        },
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number="123", max_pages=5)
    )

    assert client.offsets == [0, 100]
    assert result["candidates"][0]["issue"]["id"] == 123
    assert result["pages_fetched"] == 2
    assert result["exact_match_count"] == 1



def test_issue_search_does_not_treat_absent_number_as_another_series_match(monkeypatch):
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
    assert result["candidates"] == []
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

    assert [item["issue"]["id"] for item in result["candidates"]] == [11, 10]
    assert result["exact_match_count"] == 0
