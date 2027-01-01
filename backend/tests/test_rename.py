from pathlib import Path

import pytest

from archive_manager.services.rename import _rename_target


@pytest.mark.parametrize(
    ("issue_number", "expected"),
    [
        ("7-14", "007-14"),
        ("7-9", "007-9"),
        ("12-15", "012-15"),
        ("100-105", "100-105"),
        ("100-2", "100-2"),
    ],
)
def test_issue_padding_applies_only_to_first_number_in_range(
    issue_number: str, expected: str
) -> None:
    assert _rename_target(
        Path("comic.cbz"),
        "{issue}",
        {"issue_number": issue_number},
        issue_padding=3,
    ) == f"{expected}.cbz"


def test_issue_padding_keeps_existing_single_issue_behavior() -> None:
    assert _rename_target(
        Path("comic.cbz"),
        "{issue}",
        {"issue_number": "7"},
        issue_padding=3,
    ) == "007.cbz"


def test_zero_issue_padding_leaves_range_unchanged() -> None:
    assert _rename_target(
        Path("comic.cbz"),
        "{issue}",
        {"issue_number": "7-14"},
        issue_padding=0,
    ) == "7-14.cbz"


def test_volume_padding_does_not_treat_range_as_issue_range() -> None:
    assert _rename_target(
        Path("comic.cbz"),
        "{volume}",
        {"volume": "7-14"},
        volume_padding=3,
    ) == "7-14.cbz"
