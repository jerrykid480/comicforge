import pytest

from archive_manager.services.candidate_ranking import normalize_title
from archive_manager.services.identification_history import normalize_series
from archive_manager.services.move_history import normalize_move_series
from archive_manager.services.text_matching import match_key, normalize_issue_number


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Batman, The", "the batman"),
        ("The Batman", "the batman"),
        ("Batman", "batman"),
        ("The Amazing Spider-Man!", "the amazing spider man"),
        ("Ñandú", "nandu"),
        ("ドラゴンボール", "ドラゴンボール"),
        ("Человек-Паук", "человек паук"),
        ("हिन्दी", "हिन्दी"),
        ("Nightwing (2016)", "nightwing"),
        ("Batman 2026 Annual", "batman annual"),
        ("Rock & Roll", "rock and roll"),
    ],
)
def test_match_key_normalizes_titles_without_discarding_words(source, expected):
    assert match_key(source) == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("001", "1"),
        ("001.50A", "1.50a"),
        ("Special", "special"),
        ("000", "0"),
        (0, "0"),
        (None, ""),
    ],
)
def test_issue_number_normalization_is_shared_and_stable(source, expected):
    assert normalize_issue_number(source) == expected


def test_move_identity_normalization_remains_conservative():
    assert normalize_move_series(" Batman, The ") == "batman, the"
    assert normalize_move_series("The Batman") == "the batman"
    assert normalize_move_series("Batman, The") != normalize_move_series("The Batman")


@pytest.mark.parametrize(
    "title",
    [
        "Batman, The",
        "The Batman",
        "Batman",
        "Ñandú",
        "ドラゴンボール",
        "Человек-Паук",
        "Nightwing (2016)",
    ],
)
def test_candidate_ranking_and_series_history_share_matching_keys(title):
    assert normalize_title(title) == normalize_series(title)
