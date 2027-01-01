import pytest

from archive_manager.services.comicvine import ComicVineClient
from archive_manager.services.filename_parser import parse_comic_filename
from archive_manager.services.text_matching import normalize_issue_number


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("001", "1"),
        ("001.50A", "1.5a"),
        ("1.50", "1.5"),
        ("1.5000", "1.5"),
        ("1.0", "1"),
        ("½", "0.5"),
        ("1/2", "0.5"),
        ("0.50", "0.5"),
        ("¼", "0.25"),
        ("1/4", "0.25"),
        ("¾", "0.75"),
        ("3/4", "0.75"),
        ("1½", "1.5"),
        ("1 1/2", "1.5"),
        ("1/128", "0.0078125"),
        ("1⅛", "1.125"),
        ("-½", "-0.5"),
        ("Special", "special"),
        ("100-2", "100-2"),
        ("-1", "-1"),
        ("-01", "-01"),
    ],
)
def test_issue_numbers_share_canonical_decimal_and_fraction_keys(source, expected):
    assert normalize_issue_number(source) == expected


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("Batman #½ (2024).cbz", "½"),
        ("Batman #1/2 (2024).cbz", "1/2"),
        ("Batman #1½ (2024).cbz", "1½"),
        ("Batman ¾ (2024).cbz", "¾"),
        ("Batman 1 1/2 (2024).cbz", "1 1/2"),
    ],
)
def test_filename_parser_extracts_fractional_issue_numbers(filename, expected):
    assert parse_comic_filename(filename)["issue_number"] == expected


def test_comicvine_fraction_filter_is_omitted_but_year_filter_is_kept(monkeypatch):
    client = ComicVineClient(api_key="test", min_interval=0)
    monkeypatch.setattr(client, "_request", lambda endpoint, params, category=None: params)

    params = client.list_volume_issues(456, issue_number="1/2", year="2024")

    assert params["filter"] == "volume:456,cover_date:2024-1-1|2025-12-31"


def test_comicvine_decimal_filter_uses_canonical_decimal(monkeypatch):
    client = ComicVineClient(api_key="test", min_interval=0)
    monkeypatch.setattr(client, "_request", lambda endpoint, params, category=None: params)

    params = client.list_volume_issues(456, issue_number="1.50", year="2024")

    assert params["filter"] == "volume:456,issue_number:1.5,cover_date:2024-1-1|2025-12-31"
