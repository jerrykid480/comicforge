import pytest

from comicsmith.services.publication_identity import (
    PublicationType,
    build_identification_evidence,
    classify_publication,
    extract_comicvine_ids,
    parse_issue_range,
)


@pytest.mark.parametrize(
    ("value", "start", "end"),
    [("2-7", "2", "7"), (" 2 - 7 ", "2", "7"), ("2.1-2.6", "2.1", "2.6"), ("2 to 7", "2", "7")],
)
def test_parses_collected_issue_range_and_preserves_original(value, start, end):
    parsed = parse_issue_range(value)
    assert parsed is not None
    assert parsed.raw == value
    assert (parsed.start, parsed.end) == (start, end)


@pytest.mark.parametrize("value", ["7-2", "2", "1/2", "Vol. 2", "", None])
def test_does_not_parse_non_ranges(value):
    assert parse_issue_range(value) is None


def test_range_classifies_as_collected_edition_not_single_issue():
    evidence = build_identification_evidence(
        "Example Vol 2.cbz",
        ["Publisher", "Example Series"],
        {"series": "Example Series", "issue_number": "2-7", "volume": "2", "year": "2026"},
    )
    assert evidence.issue_number == "2-7"
    assert evidence.issue_range.start == "2"
    assert evidence.issue_range.end == "7"
    assert evidence.volume == "2"
    assert evidence.publication_type == PublicationType.COLLECTED_EDITION.value


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("TPB", PublicationType.TRADE_PAPERBACK),
        ("Compendium Vol. 1", PublicationType.COMPENDIUM),
        ("Omnibus Volume 2", PublicationType.OMNIBUS),
        ("Absolute Edition", PublicationType.ABSOLUTE_EDITION),
        ("Annual #1", PublicationType.ANNUAL),
        ("One-Shot", PublicationType.ONE_SHOT),
    ],
)
def test_classifies_publication_formats(text, expected):
    assert classify_publication(title=text) == expected


def test_explicit_format_takes_precedence_over_range_fallback():
    assert classify_publication(format_name="Trade Paperback", issue_number="2-7") == PublicationType.TRADE_PAPERBACK


def test_extracts_only_explicit_comicvine_ids_from_notes():
    notes = "ComicVine ID: 12345; see https://comicvine.gamespot.com/example/4000-67890/"
    assert extract_comicvine_ids(notes) == ("12345", "67890")
    assert extract_comicvine_ids("Contains issues 2-7, published 2026") == ()


def test_builds_evidence_from_comicinfo_and_directories():
    evidence = build_identification_evidence(
        "/comics/Example/Vol 2.cbz",
        ["Example", "Collected Editions"],
        {
            "series": "Example",
            "issue_number": "2-7",
            "title": "The Complete Story",
            "publisher": "Example Publishing",
            "year": "2026",
            "volume": "2",
            "format": "Trade Paperback",
            "notes": "ComicVine ID: 12345",
        },
    )
    result = evidence.to_dict()
    assert result["filename"] == "Vol 2.cbz"
    assert result["directory_names"] == ("Example", "Collected Editions")
    assert result["volume"] == "2"
    assert result["issue_number"] == "2-7"
    assert result["issue_range"] == {"raw": "2-7", "start": "2", "end": "7"}
    assert result["comicvine_ids"] == ("12345",)
    assert result["publication_type"] == "trade_paperback"
