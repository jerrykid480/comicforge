from archive_manager.services.collected_edition_numbering import parse_collected_issue_range
from archive_manager.services.collection_candidate_evidence import (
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
    from archive_manager.services.collection_candidate_evidence import extract_contained_issue_range

    result = extract_contained_issue_range("Collects Batman #404 through #407.")
    assert result is not None
    assert (result.start, result.end, result.raw) == ("404", "407", "404-407")
    assert extract_contained_issue_range("Batman #404-407") is None


def test_collection_range_evidence_is_used_for_provider_issue_candidates(monkeypatch) -> None:
    from archive_manager.services import identification_engine as providers

    class Client:
        def list_volume_issues(self, volume_ids, *, issue_number=None, year=None, limit, offset):
            volume_id = volume_ids[0] if isinstance(volume_ids, list) else volume_ids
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

 
def test_extracts_issue_count_only_from_explicit_collection_language() -> None:
    from archive_manager.services.collection_candidate_evidence import extract_collection_issue_count

    assert extract_collection_issue_count("Collects 4 issues of Batman.") == 4
    assert extract_collection_issue_count("Contains 12 issues.") == 12
    assert extract_collection_issue_count("Batman has 4 issues.") is None


def test_issue_count_supports_collected_edition_when_range_is_not_listed() -> None:
    from archive_manager.services.collection_candidate_evidence import extract_collection_issue_count

    collected_range = _range("404-407")
    provider_count = extract_collection_issue_count("Collects 4 issues of Batman.")
    result = compare_collection_candidate(
        collected_issue_range=collected_range,
        candidate=CollectionCandidate(contained_issue_count=provider_count),
    )

    by_code = {item.code: item for item in result.evidence}
    assert by_code["contained_issue_range"].status == "unknown"
    assert by_code["contained_issue_count"].status == "match"
    assert by_code["contained_issue_count"].score == 15
    assert result.score == 15


def test_provider_issue_search_uses_explicit_collected_issue_count(monkeypatch) -> None:
    from archive_manager.services import identification_engine as providers

    class Client:
        def list_volume_issues(self, volume_ids, *, issue_number=None, year=None, limit, offset):
            volume_id = volume_ids[0] if isinstance(volume_ids, list) else volume_ids
            return {
                "number_of_total_results": 1,
                "results": [{
                    "id": 903,
                    "issue_number": "1",
                    "name": "Batman Collected Edition",
                    "description": "Collects 4 issues of Batman.",
                    "volume": {"id": volume_id},
                }],
            }

    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: Client())
    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(volume_id=456, collected_issue_range="404-407")
    )

    candidate = result["candidates"][0]
    evidence = next(item for item in candidate["evidence"] if item["code"] == "contained_issue_count")
    assert evidence["status"] == "match"
    assert evidence["score"] == 15
    assert candidate["score"] == 15

def test_extracts_collection_range_from_summary_wording() -> None:
    from archive_manager.services.collection_candidate_evidence import extract_contained_issue_range

    for summary in (
        "Collects issues #1-4.",
        "Collecting issues 1 through 4.",
        "Contains #1 to #4.",
    ):
        result = extract_contained_issue_range(summary)
        assert result is not None, summary
        assert (result.start, result.end) == ("1", "4")


def test_provider_issue_search_reads_collection_summary_and_does_not_year_filter(monkeypatch) -> None:
    from archive_manager.services import identification_engine as providers

    observed = {}

    class Client:
        def list_volume_issues(self, volume_ids, *, issue_number=None, year=None, limit, offset):
            observed["year"] = year
            return {
                "number_of_total_results": 1,
                "results": [{
                    "id": 904,
                    "issue_number": "1",
                    "cover_date": "2021-01-01",
                    "name": "BRZRKR Deluxe Edition",
                    "deck": "Collects issues #1-4.",
                    "volume": {"id": 456},
                }],
            }

    monkeypatch.setattr(providers, "ComicVineClient", lambda cache: Client())
    result = providers.search_volume_issues(
        providers.VolumeIssueSearchRequest(
            volume_id=456,
            year="2024",
            collected_issue_range="1-4",
        )
    )

    assert observed["year"] is None
    candidate = result["candidates"][0]
    evidence = next(item for item in candidate["evidence"] if item["code"] == "contained_issue_range")
    assert evidence["status"] == "exact"
    assert evidence["score"] == 50

