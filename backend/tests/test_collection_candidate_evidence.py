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
