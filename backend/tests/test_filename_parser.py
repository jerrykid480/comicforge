from archive_manager.services.filename_parser import parse_comic_filename


def test_parses_series_title_issue_year_format_and_scan_group() -> None:
    assert parse_comic_filename(
        "Absolute Batman - Beyond Ark M 001 (2027) (Digital) (Shan-Empire).cbz"
    ) == {
        "year": "2027",
        "format": "Digital",
        "issue_number": "001",
        "title": "Beyond Ark M",
        "series": "Absolute Batman",
        "scan_information": "Shan-Empire",
    }


def test_parses_comictagger_style_volume_issue_and_year() -> None:
    assert parse_comic_filename("Plastic Man v1 002 (1942).cbz") == {
        "year": "1942",
        "volume": "1",
        "issue_number": "002",
        "series": "Plastic Man",
    }


def test_does_not_extract_volume_marker_from_issue_title() -> None:
    assert parse_comic_filename("Batman - The Long Halloween Vol 1 #1 (2024).cbz") == {
        "year": "2024",
        "issue_number": "1",
        "title": "The Long Halloween Vol 1",
        "series": "Batman",
    }


def test_keeps_special_word_in_separated_issue_title() -> None:
    assert parse_comic_filename("Batman - The Special #1 (2025).cbz") == {
        "year": "2025",
        "issue_number": "1",
        "title": "The Special",
        "series": "Batman",
    }


def test_keeps_special_edition_as_ordinary_series_name() -> None:
    assert parse_comic_filename("Batman Special Edition #1 (2025).cbz") == {
        "year": "2025",
        "issue_number": "1",
        "series": "Batman Special Edition",
    }


def test_extracts_special_format_before_issue_number() -> None:
    assert parse_comic_filename("Batman Special #1 (2025).cbz") == {
        "format": "Special",
        "year": "2025",
        "issue_number": "1",
        "series": "Batman",
    }


def test_parses_annual_series_year_separately_from_issue_publication_year() -> None:
    assert parse_comic_filename("Batman 2026 Annual #001 (2027).cbz") == {
        "series_year": "2026",
        "format": "Annual",
        "year": "2027",
        "issue_number": "001",
        "series": "Batman",
    }


def test_extracts_annual_format_with_bare_publication_year() -> None:
    assert parse_comic_filename("Batman Annual 2025.cbz") == {
        "format": "Annual",
        "year": "2025",
        "series": "Batman",
    }


def test_keeps_annual_word_in_separated_issue_title() -> None:
    assert parse_comic_filename("Batman - The Annual #1 (2025).cbz") == {
        "year": "2025",
        "issue_number": "1",
        "title": "The Annual",
        "series": "Batman",
    }


def test_extracts_inline_trade_paperback_marker() -> None:
    assert parse_comic_filename("Batman TPB.cbz") == {
        "format": "Trade Paperback",
        "series": "Batman",
    }


def test_extracts_inline_hardcover_marker() -> None:
    assert parse_comic_filename("Batman Hardcover.cbz") == {
        "format": "Hard Cover",
        "series": "Batman",
    }


def test_extracts_inline_manga_marker() -> None:
    assert parse_comic_filename("Akira Manga.cbz") == {
        "format": "Manga",
        "series": "Akira",
    }


def test_extracts_graphic_novel_marker_before_issue_title() -> None:
    assert parse_comic_filename("Batman OGN - The Long Halloween.cbz") == {
        "format": "Graphic Novel",
        "title": "The Long Halloween",
        "series": "Batman",
    }


def test_extracts_volume_from_series_before_separated_issue_title() -> None:
    assert parse_comic_filename("Batman Vol 2 - The Long Halloween #1 (2024).cbz") == {
        "year": "2024",
        "volume": "2",
        "issue_number": "1",
        "title": "The Long Halloween",
        "series": "Batman",
    }


def test_does_not_extract_volume_marker_after_issue_number() -> None:
    assert parse_comic_filename("Batman #1 v2 (2024).cbz") == {
        "year": "2024",
        "issue_number": "1",
        "series": "Batman",
    }


def test_extracts_volume_before_hash_issue_number() -> None:
    assert parse_comic_filename("Batman Vol 2 #1 (2024).cbz") == {
        "year": "2024",
        "volume": "2",
        "issue_number": "1",
        "series": "Batman",
    }


def test_parses_explicit_hash_issue_and_trade_paperback_label() -> None:
    assert parse_comic_filename("Blue Beetle #02 (TPB).cbz") == {
        "format": "Trade Paperback",
        "issue_number": "02",
        "series": "Blue Beetle",
    }


def test_parses_issue_count_without_losing_leading_zeroes() -> None:
    assert parse_comic_filename("Crazy Weird Comics 002 (of 2) (1969).cbz") == {
        "year": "1969",
        "count": "2",
        "issue_number": "002",
        "series": "Crazy Weird Comics",
    }


def test_distinguishes_series_start_year_from_issue_publication_year() -> None:
    assert parse_comic_filename("Nightwing (2024) #145 (2027).cbz") == {
        "series_year": "2024",
        "year": "2027",
        "issue_number": "145",
        "series": "Nightwing",
    }


def test_does_not_guess_unmarked_issue_or_publisher() -> None:
    assert parse_comic_filename("Absolute Batman - Beyond Ark M.cbz") == {
        "series": "Absolute Batman",
        "title": "Beyond Ark M",
    }


def test_ignores_unknown_parenthetical_groups_unless_release_group_follows_format() -> None:
    assert parse_comic_filename("Batman 001 (2024) (Digital) (Group Name).cbz") == {
        "year": "2024",
        "format": "Digital",
        "issue_number": "001",
        "series": "Batman",
        "scan_information": "Group Name",
    }

def test_parses_combined_digital_release_group() -> None:
    assert parse_comic_filename("Batman 001 (2025) (Digital-Empire).cbz") == {
        "year": "2025",
        "format": "Digital",
        "issue_number": "001",
        "series": "Batman",
        "scan_information": "Empire",
    }


def test_parses_annual_issue_marker_without_treating_it_as_series_title() -> None:
    assert parse_comic_filename("Batman Annual #1 (2024).cbz") == {
        "format": "Annual",
        "year": "2024",
        "issue_number": "1",
        "series": "Batman",
    }


def test_parses_annual_publication_year_without_fabricating_issue_number() -> None:
    assert parse_comic_filename("Batman Annual 2024.cbz") == {
        "format": "Annual",
        "year": "2024",
        "series": "Batman",
    }


def test_parses_one_shot_as_publication_format() -> None:
    assert parse_comic_filename("Batman One-Shot #1 (2025).cbz") == {
        "format": "One-Shot",
        "year": "2025",
        "issue_number": "1",
        "series": "Batman",
    }


def test_parses_issue_number_before_dash_separated_issue_title() -> None:
    assert parse_comic_filename("Batman 001 - The Long Halloween (2024).cbz") == {
        "year": "2024",
        "issue_number": "001",
        "title": "The Long Halloween",
        "series": "Batman",
    }


def test_parses_hash_issue_number_before_dash_separated_issue_title() -> None:
    assert parse_comic_filename("Absolute Batman #007 - The Zoo (2025).cbz") == {
        "year": "2025",
        "issue_number": "007",
        "title": "The Zoo",
        "series": "Absolute Batman",
    }


def test_parses_alternate_issue_number_suffix() -> None:
    assert parse_comic_filename("Batman #5AU (2024).cbz") == {
        "year": "2024",
        "issue_number": "5AU",
        "series": "Batman",
    }


def test_parses_decimal_issue_number() -> None:
    assert parse_comic_filename("Batman 12.1 (2024).cbz") == {
        "year": "2024",
        "issue_number": "12.1",
        "series": "Batman",
    }


def test_parses_compound_issue_number() -> None:
    assert parse_comic_filename("Batman 100-2 (2024).cbz") == {
        "year": "2024",
        "issue_number": "100-2",
        "series": "Batman",
    }


def test_parses_negative_issue_number() -> None:
    assert parse_comic_filename("Batman #-1 (2024).cbz") == {
        "year": "2024",
        "issue_number": "-1",
        "series": "Batman",
    }


def test_does_not_treat_unmarked_four_digit_year_as_issue_number() -> None:
    assert parse_comic_filename("Batman 2024.cbz") == {
        "year": "2024",
        "series": "Batman",
    }


def test_parses_issue_number_attached_to_series_without_space() -> None:
    assert parse_comic_filename("Batman#1A (2024).cbz") == {
        "year": "2024",
        "issue_number": "1A",
        "series": "Batman",
    }


def test_parses_year_based_volume_before_issue_number() -> None:
    assert parse_comic_filename("Nightwing (2024) #145 (2027).cbz") == {
        "series_year": "2024",
        "year": "2027",
        "issue_number": "145",
        "series": "Nightwing",
    }


def test_parses_year_range_as_series_volume_clue() -> None:
    assert parse_comic_filename("Batman (2024-2025) #1.cbz") == {
        "series_year": "2024",
        "issue_number": "1",
        "series": "Batman",
    }


def test_parses_publisher_from_explicit_trailing_group() -> None:
    assert parse_comic_filename("Batman #1 (2024) (DC).cbz") == {
        "year": "2024",
        "publisher": "DC Comics",
        "issue_number": "1",
        "series": "Batman",
    }


def test_parses_publisher_prefix_with_clear_delimiter() -> None:
    assert parse_comic_filename("Marvel - Spider-Man #1 (2024).cbz") == {
        "year": "2024",
        "publisher": "Marvel",
        "issue_number": "1",
        "series": "Spider-Man",
    }


def test_does_not_extract_publisher_word_from_series_title() -> None:
    assert parse_comic_filename("Marvel Team-Up #1 (1972).cbz") == {
        "year": "1972",
        "issue_number": "1",
        "series": "Marvel Team-Up",
    }


def test_decodes_url_encoded_filename_characters() -> None:
    assert parse_comic_filename("Spider-Man+%231+%282024%29.cbz") == {
        "year": "2024",
        "issue_number": "1",
        "series": "Spider-Man",
    }


def test_parses_ogn_marker_as_graphic_novel_format() -> None:
    assert parse_comic_filename("Batman OGN.cbz") == {
        "format": "Graphic Novel",
        "series": "Batman",
    }


def test_parses_gn_marker_as_graphic_novel_format() -> None:
    assert parse_comic_filename("Batman GN.cbz") == {
        "format": "Graphic Novel",
        "series": "Batman",
    }


def test_parses_os_marker_as_one_shot_format() -> None:
    assert parse_comic_filename("Batman OS.cbz") == {
        "format": "One-Shot",
        "series": "Batman",
    }


def test_does_not_strip_os_inside_another_word() -> None:
    assert parse_comic_filename("Chaos #1 (2024).cbz") == {
        "year": "2024",
        "issue_number": "1",
        "series": "Chaos",
    }

def test_parses_comictagger_double_dash_release_delimiter() -> None:
    assert parse_comic_filename("Batman #12--Digital-Group.cbz") == {
        "issue_number": "12",
        "series": "Batman",
    }


def test_parses_comictagger_double_underscore_release_delimiter() -> None:
    assert parse_comic_filename("Batman 001__releasegroup.cbz") == {
        "issue_number": "001",
        "series": "Batman",
    }


def test_recovers_partially_decoded_parentheses() -> None:
    assert parse_comic_filename("Batman _282024_29 #1 _28Digital_29.cbz") == {
        "series_year": "2024",
        "format": "Digital",
        "issue_number": "1",
        "series": "Batman",
    }


def test_parenthesized_year_before_issue_is_series_year_not_publication_year() -> None:
    assert parse_comic_filename("Batman (2024) #1.cbz") == {
        "series_year": "2024",
        "issue_number": "1",
        "series": "Batman",
    }

def test_parses_comictagger_double_dash_year_notation() -> None:
    assert parse_comic_filename("Batman #1 --2024--.cbz") == {
        "year": "2024",
        "issue_number": "1",
        "series": "Batman",
    }


def test_parses_inline_issue_count_suffix() -> None:
    assert parse_comic_filename("Batman #1 of 6.cbz") == {
        "count": "6",
        "issue_number": "1",
        "series": "Batman",
    }


def test_matches_comictagger_hash_fallback_for_non_numeric_issue_token() -> None:
    assert parse_comic_filename("Batman #Annual (2024).cbz") == {
        "year": "2024",
        "issue_number": "Annual",
        "series": "Batman",
    }


def test_matches_comictagger_hash_fallback_for_alpha_issue_token() -> None:
    assert parse_comic_filename("Batman #A (2024).cbz") == {
        "year": "2024",
        "issue_number": "A",
        "series": "Batman",
    }


def test_series_extraction_stops_at_issue_token() -> None:
    assert parse_comic_filename("Batman #1 The Long Halloween (2024).cbz") == {
        "year": "2024",
        "issue_number": "1",
        "series": "Batman",
    }


def test_parses_hash_issue_at_start_of_dash_separated_title() -> None:
    assert parse_comic_filename("Batman - #1 The Long Halloween (2024).cbz") == {
        "year": "2024",
        "issue_number": "1",
        "title": "The Long Halloween",
        "series": "Batman",
    }


def test_parses_hash_issue_at_end_of_dash_separated_title() -> None:
    assert parse_comic_filename("Batman - The Long Halloween #1 (2024).cbz") == {
        "year": "2024",
        "issue_number": "1",
        "title": "The Long Halloween",
        "series": "Batman",
    }

def test_parses_bare_issue_in_single_word_dash_separated_title() -> None:
    assert parse_comic_filename("Batman - 1 (2024).cbz") == {
        "year": "2024",
        "issue_number": "1",
        "series": "Batman",
    }



def test_filename_candidates_offer_series_year_alternative() -> None:
    from archive_manager.services.filename_parser import parse_comic_filename_candidates

    readings = parse_comic_filename_candidates("Batman 2024 #1.cbz")
    assert readings[0]["series"] == "Batman 2024"
    assert any(item.get("series") == "Batman" and item.get("series_year") == "2024" for item in readings)


def test_filename_candidates_preserve_complete_pre_issue_dash_name() -> None:
    from archive_manager.services.filename_parser import parse_comic_filename_candidates

    readings = parse_comic_filename_candidates("Batman - Three Jokers 02.cbz")
    assert readings[0]["series"] == "Batman"
    assert readings[0]["title"] == "Three Jokers"
    assert any(item.get("series") == "Batman - Three Jokers" and "title" not in item for item in readings)


def test_filename_candidates_use_matching_parent_folder_year() -> None:
    from archive_manager.services.filename_parser import parse_comic_filename_candidates

    readings = parse_comic_filename_candidates("Batman (2024)/Batman 001.cbz")
    assert any(item.get("series") == "Batman" and item.get("series_year") == "2024" for item in readings)


def test_filename_candidates_keep_colon_and_normalize_separators() -> None:
    from archive_manager.services.filename_parser import parse_comic_filename_candidates

    assert parse_comic_filename_candidates("Batman: Three Jokers 002.cbz")[0]["series"] == "Batman: Three Jokers"
    assert parse_comic_filename_candidates("Batman_Three_Jokers_002.cbz")[0]["series"] == "Batman Three Jokers"
    assert parse_comic_filename_candidates("Batman.Three.Jokers.002.cbz")[0]["series"] == "Batman Three Jokers"



def test_filename_candidates_do_not_treat_post_issue_dash_as_series_name() -> None:
    from archive_manager.services.filename_parser import parse_comic_filename_candidates

    readings = parse_comic_filename_candidates("Batman 001 - The Long Halloween.cbz")
    assert readings[0]["series"] == "Batman"
    assert readings[0]["title"] == "The Long Halloween"
    assert all(item.get("series") != "Batman - The Long Halloween" for item in readings)
