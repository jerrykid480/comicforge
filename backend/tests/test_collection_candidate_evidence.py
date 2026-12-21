from comicsmith.services.collected_edition_numbering import parse_collected_issue_range
from comicsmith.services.collection_candidate_evidence import (
    CollectionCandidate,
    compare_collection_candidate,
)


def _range(value: str):
    parsed = parse_collected_issue_range(value)
    assert parsed is not None
    return parsed


def test_exact_contents_match_and_publication_number_are_separate() -> None:
    result = compare_collection_candidate(
        collected_issue_range=_range("2-7"),
        candidate=CollectionCandidate(
            provider_issue_number="2",
            provider_volume_number="2",
            contained_issue_range=_range("2-7"),
        ),
        publication_number_hint="2",
        volume_number_hint="2",
    )
    assert result.score == 80
    assert [item.code for item in result.evidence] == [
        "contained_issue_range", "publication_number", "volume_number"
    ]
    assert result.evidence[0].status == "exact"


def test_provider_issue_number_is_never_compared_to_range_start() -> None:
    result = compare_collection_candidate(
        collected_issue_range=_range("2-7"),
        candidate=CollectionCandidate(provider_issue_number="2"),
    )
    assert len(result.evidence) == 1
    assert result.evidence[0].code == "contained_issue_range"
    assert result.evidence[0].status == "unknown"
    assert result.score == 0


def test_broader_provider_coverage_is_positive_but_not_exact() -> None:
    result = compare_collection_candidate(
        collected_issue_range=_range("2-7"),
        candidate=CollectionCandidate(contained_issue_range=_range("1-10")),
    )
    assert result.score == 25
    assert result.evidence[0].status == "contained"


def test_provider_coverage_conflict_is_negative() -> None:
    result = compare_collection_candidate(
        collected_issue_range=_range("2-7"),
        candidate=CollectionCandidate(contained_issue_range=_range("2-6")),
    )
    assert result.score == -30
    assert result.evidence[0].status == "conflict"


def test_volume_and_publication_number_hints_are_independent() -> None:
    result = compare_collection_candidate(
        collected_issue_range=_range("2-7"),
        candidate=CollectionCandidate(
            provider_issue_number="3",
            provider_volume_number="2",
        ),
        publication_number_hint="2",
        volume_number_hint="2",
    )
    by_code = {item.code: item for item in result.evidence}
    assert by_code["publication_number"].status == "conflict"
    assert by_code["volume_number"].status == "match"
    assert by_code["contained_issue_range"].status == "unknown"
    assert result.score == 5


def test_extracts_collection_range_only_from_explicit_contents_language() -> None:
    from comicsmith.services.collection_candidate_evidence import extract_contained_issue_range

    result = extract_contained_issue_range("Collects Batman #404 through #407.")
    assert result is not None
    assert (result.start, result.end, result.raw) == ("404", "407", "404-407")
    assert extract_contained_issue_range("Batman #404-407") is None


def test_collection_range_evidence_is_used_for_provider_issue_candidates(monkeypatch) -> None:
    from comicsmith.api import providers

    class Client:
        def list_volume_issues(self, volume_id, *, limit, offset):
            return {
                "number_of_total_results": 1,
                "results": [{
                    "id": 900,
                    "issue_number": "1",
                    "cover_date": "2020-01-01",
                    "name": "Batman: Collected Edition",
                    "description": "Collects Batman #404-407.",
                    "volume": {"id": volume_id},
                }],
            }

    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: Client())
    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(
            volume_id=456, collected_issue_range="404-407",
        )
    )

    candidate = result["candidates"][0]
    evidence = next(item for item in candidate["evidence"] if item["code"] == "contained_issue_range")
    assert evidence["status"] == "exact"
    assert evidence["score"] == 50
    assert candidate["score"] == 50

def test_issue_search_uses_page_count_as_secondary_candidate_evidence(monkeypatch) -> None:
    from comicsmith.api import providers

    class Client:
        def list_volume_issues(self, volume_id, *, limit, offset):
            return {
                "number_of_total_results": 2,
                "results": [
                    {
                        "id": 901, "issue_number": "1", "cover_date": "2020-01-01",
                        "name": "Collected Edition A", "count_of_pages": 180,
                        "volume": {"id": volume_id},
                    },
                    {
                        "id": 902, "issue_number": "1", "cover_date": "2020-01-01",
                        "name": "Collected Edition B", "count_of_pages": 220,
                        "volume": {"id": volume_id},
                    },
                ],
            }

    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: Client())
    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, page_count=181)
    )

    candidates = result["candidates"]
    assert [item["issue"]["id"] for item in candidates] == [901, 902]
    first_evidence = next(item for item in candidates[0]["evidence"] if item["code"] == "page_count")
    second_evidence = next(item for item in candidates[1]["evidence"] if item["code"] == "page_count")
    assert first_evidence["status"] == "close"
    assert first_evidence["score"] == 15
    assert second_evidence["status"] == "different"
    assert second_evidence["score"] == -5
    assert candidates[0]["score"] > candidates[1]["score"]
