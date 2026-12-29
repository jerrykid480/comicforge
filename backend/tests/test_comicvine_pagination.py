from archive_manager.services.identification_engine import VolumeSearchRequest, _search_relevant_volumes


class PagedClient:
    def __init__(self, pages):
        self.pages = pages
        self.offsets = []

    def search_volumes(self, query, *, limit, offset):
        self.offsets.append(offset)
        return self.pages[offset]


def test_search_pagination_continues_after_an_irrelevant_page():
    client = PagedClient({
        0: {
            "number_of_total_results": 6,
            "results": [
                {"id": 1, "name": "Batman", "publisher": {"name": "DC Comics"}},
                {"id": 2, "name": "Batman: Year One", "publisher": {"name": "DC Comics"}},
            ],
        },
        2: {
            "number_of_total_results": 6,
            "results": [
                {"id": 3, "name": "Completely Unrelated Property"},
                {"id": 4, "name": "Another Unrelated Property"},
            ],
        },
        4: {
            "number_of_total_results": 6,
            "results": [{"id": 5, "name": "Batman"}],
        },
    })
    request = VolumeSearchRequest(query="Batman", limit=2, max_pages=3)

    candidates, info = _search_relevant_volumes(client, request, None)

    assert [item["id"] for item in candidates] == [1, 5]
    assert client.offsets == [0, 2, 4]
    assert info["pages_fetched"] == 3
    assert info["pagination_stopped_for_irrelevance"] is False


def test_search_pagination_respects_five_page_limit():
    pages = {
        offset: {
            "number_of_total_results": 100,
            "results": [{"id": offset + 1, "name": "Batman"}],
        }
        for offset in range(5)
    }
    client = PagedClient(pages)
    request = VolumeSearchRequest(query="Batman", limit=1, max_pages=5)

    candidates, info = _search_relevant_volumes(client, request, None)

    assert len(candidates) == 5
    assert client.offsets == [0, 1, 2, 3, 4]
    assert info["pages_fetched"] == 5
