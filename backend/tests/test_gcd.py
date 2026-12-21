from comicsmith.services.gcd import (
    _contains_title, _descriptor_number, _descriptor_title, _range_start,
)


def test_collected_range_uses_first_publication_number():
    assert _range_start("001-6") == "001"
    assert _range_start("1-6") == "1"
    assert _range_start("12") == "12"


def test_gcd_issue_descriptor_extracts_number_and_title():
    assert _descriptor_number("1 - Daylight") == "1"
    assert _descriptor_title("1 - Daylight") == "Daylight"
    assert _descriptor_title("#01: Daylight") == "Daylight"


def test_title_match_is_normalized_and_case_insensitive():
    assert _contains_title("Daylight", "daylight")
    assert _contains_title("Batman: Daylight", "Daylight")
    assert not _contains_title("Batman", "Daylight")
