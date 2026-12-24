from archive_manager.services.collected_edition_numbering import (
    IssueRange,
    parse_collected_issue_range,
)


def test_parses_collected_issue_range_without_losing_original_value() -> None:
    parsed = parse_collected_issue_range("2-7")
    assert parsed == IssueRange(start="2", end="7", raw="2-7")


def test_accepts_whitespace_and_typographic_range_separator() -> None:
    parsed = parse_collected_issue_range(" 2 – 7 ")
    assert parsed == IssueRange(start="2", end="7", raw=" 2 – 7 ")


def test_plain_issue_number_is_not_a_collection_range() -> None:
    assert parse_collected_issue_range("2") is None
    assert parse_collected_issue_range("2.5") is None


def test_reversed_or_non_numeric_ranges_are_not_accepted() -> None:
    assert parse_collected_issue_range("7-2") is None
    assert parse_collected_issue_range("2-Annual") is None
    assert parse_collected_issue_range(None) is None
