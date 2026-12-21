from comicsmith.api import providers


class FakeClient:
    def __init__(self, pages):
        self.pages = pages
        self.offsets = []

    def list_volume_issues(self, volume_id, *, limit, offset):
        self.offsets.append(offset)
        return self.pages[offset]


def test_issue_search_ranks_exact_number_and_year(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 3,
            "results": [
                {"id": 10, "issue_number": "22", "cover_date": "2025-02-01"},
                {"id": 11, "issue_number": "23", "cover_date": "2026-01-01"},
                {"id": 12, "issue_number": "23", "cover_date": "2025-12-01"},
            ],
        }
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number="23", year="2026")
    )

    assert [item["issue"]["id"] for item in result["candidates"]] == [11, 12, 10]
    assert result["candidates"][0]["score"] == 80
    assert client.offsets == [0]


def test_issue_search_paginates_until_exact_issue_is_found(monkeypatch):
    client = FakeClient({
        0: {
            "number_of_total_results": 150,
            "results": [{"id": index, "issue_number": str(index)} for index in range(1, 101)],
        },
        100: {
            "number_of_total_results": 150,
            "results": [{"id": 123, "issue_number": "123", "cover_date": "2026-01-01"}],
        },
    })
    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: client)

    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, issue_number="123", max_pages=5)
    )

    assert client.offsets == [0, 100]
    assert result["candidates"][0]["issue"]["id"] == 123
    assert result["pages_fetched"] == 2
