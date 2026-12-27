from archive_manager.services.candidate_ranking import infer_publication_format, rank_volume_candidates


def test_ranks_title_publisher_year_and_previous_id():
    candidates = [
        {"id": 10, "name": "Batman", "publisher": {"name": "DC Comics"}, "start_year": "2025"},
        {"id": 11, "name": "Batman", "publisher": {"name": "DC Comics"}, "start_year": "2016"},
        {"id": 12, "name": "Batman: Daylight", "publisher": {"name": "Image"}, "start_year": "2025"},
    ]
    ranked = rank_volume_candidates(candidates, series="Batman", publisher="DC Comics",
                                    year="2025", previous_volume_id=10)
    assert ranked[0].volume["id"] == 10
    assert ranked[0].score > ranked[1].score
    assert any(item.code == "previous_volume_id" and item.status == "match" for item in ranked[0].evidence)


def test_format_inference_uses_text_and_missing_is_unknown():
    assert infer_publication_format({"name": "Batman: The Court of Owls Omnibus"})[0] == "omnibus"
    assert infer_publication_format({"name": "Batman Vol. 2"})[0] is None


def test_preserves_leading_articles_and_normalizes_title_punctuation():
    from archive_manager.services.candidate_ranking import normalize_title

    assert normalize_title("The Amazing Spider-Man!") == "the amazing spider man"
    assert normalize_title("Amazing Spider Man") == "amazing spider man"
    assert normalize_title("The Flash: Rebirth") == "the flash rebirth"



def test_publisher_aliases_match_common_comicvine_names():
    from archive_manager.services.candidate_ranking import normalize_publisher

    assert normalize_publisher("DC Comics") == normalize_publisher("DC Entertainment")
    assert normalize_publisher("Marvel Comics") == normalize_publisher("Marvel")
    assert normalize_publisher("Image Comics") == normalize_publisher("Image")
    assert normalize_publisher("IDW Publishing") == normalize_publisher("IDW")


def test_supplied_publisher_is_a_strong_ranking_signal():
    candidates = [
        {"id": 20, "name": "Batman", "publisher": {"name": "DC Comics"}},
        {"id": 21, "name": "Batman", "publisher": {"name": "Abril"}},
        {"id": 22, "name": "Batman", "publisher": {"name": "Urban Comics"}},
    ]

    ranked = rank_volume_candidates(candidates, series="Batman", publisher="DC Entertainment")

    assert ranked[0].volume["id"] == 20
    assert next(item for item in ranked[0].evidence if item.code == "publisher").score == 40
    assert all(
        next(item for item in candidate.evidence if item.code == "publisher").status == "conflict"
        for candidate in ranked[1:]
    )


def test_confirmed_history_publisher_is_a_soft_preference_not_a_filter():
    from archive_manager.services.candidate_ranking import infer_confirmed_publisher

    history = [
        {"volume_id": 100, "publisher": "DC Comics"},
        {"volume_id": 101, "publisher": "DC Entertainment"},
    ]
    inferred = infer_confirmed_publisher(history)
    assert inferred is not None
    assert inferred["publisher"] == "DC Comics"
    assert inferred["confirmed_volume_count"] == 2

    ranked = rank_volume_candidates(
        [
            {"id": 20, "name": "Batman", "publisher": {"name": "DC Entertainment"}},
            {"id": 21, "name": "Batman", "publisher": {"name": "Abril"}},
        ],
        series="Batman",
        publisher=inferred["publisher"],
        publisher_source="confirmed_history",
    )
    assert ranked[0].volume["id"] == 20
    alternate = next(item for item in ranked[1].evidence if item.code == "publisher")
    assert alternate.status == "different"
    assert alternate.score == -8


def test_conflicting_confirmed_publishers_do_not_create_a_preference():
    from archive_manager.services.candidate_ranking import infer_confirmed_publisher

    assert infer_confirmed_publisher([
        {"volume_id": 100, "publisher": "DC Comics"},
        {"volume_id": 101, "publisher": "Abril"},
    ]) is None


def test_history_publisher_does_not_penalize_candidates_without_publisher():
    ranked = rank_volume_candidates(
        [
            {"id": 20, "name": "Batman", "publisher": {"name": "DC Comics"}},
            {"id": 21, "name": "Batman"},
        ],
        series="Batman",
        publisher="DC Comics",
        publisher_source="confirmed_history",
    )
    unknown = next(item for item in ranked[1].evidence if item.code == "publisher")
    assert unknown.status == "unknown"
    assert unknown.score == 0



def test_composite_comicinfo_fields_match_annual_volume_title():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert composite_series_title_match(
        "Batman", "2026 Annual", "Annual", "2026", "Batman 2026 Annual", "2026",
    )
    assert composite_series_title_match(
        "Batman", "", "Annual", "2026", "Batman 2026 Annual", "2026",
    )


def test_composite_comicinfo_fields_match_subtitle_volume_title():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert composite_series_title_match(
        "Batman", "One Bad Day", "", None, "Batman: One Bad Day",
    )


def test_composite_identity_preserves_leading_article_in_title_suffix():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert composite_series_title_match(
        "BRZRKR", "The Bleeding Tide", "", "2025",
        "BRZRKR: The Bleeding Tide", "2025",
    )


def test_composite_identity_ranks_brzrkr_subtitle_candidate_as_composite():
    ranked = rank_volume_candidates(
        [
            {"id": 50, "name": "BRZRKR: The Bleeding Tide", "publisher": {"name": "BOOM! Studios"}, "start_year": "2025"},
            {"id": 51, "name": "BRZRKR: Bloodlines", "publisher": {"name": "BOOM! Studios"}, "start_year": "2025"},
        ],
        series="BRZRKR",
        publisher="BOOM! Studios",
        year="2025",
        title="The Bleeding Tide",
    )

    assert ranked[0].volume["id"] == 50
    evidence = next(item for item in ranked[0].evidence if item.code == "series_title")
    assert evidence.status == "composite"


def test_composite_identity_requires_candidate_suffix_to_be_explained():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert not composite_series_title_match(
        "Batman", "2026 Annual", "Annual", "2026", "Batman: Detective Comics", "2026",
    )


def test_composite_identity_improves_candidate_ranking():
    ranked = rank_volume_candidates(
        [
            {"id": 30, "name": "Batman: One Bad Day", "publisher": {"name": "DC Comics"}, "start_year": "2022"},
            {"id": 31, "name": "Batman: Detective Comics", "publisher": {"name": "DC Comics"}, "start_year": "2022"},
        ],
        series="Batman",
        publisher="DC Comics",
        year="2022",
        title="One Bad Day",
    )
    assert ranked[0].volume["id"] == 30
    evidence = next(item for item in ranked[0].evidence if item.code == "series_title")
    assert evidence.status == "composite"



def test_composite_identity_accepts_year_qualified_same_series_title():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert composite_series_title_match(
        "Amazing Spider-Man", "", "", "2022", "Amazing Spider-Man (2022)", "2022",
    )



def test_missing_format_can_be_explained_by_title_and_missing_year():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert composite_series_title_match(
        "Batman", "2026 Annual", "", None, "Batman 2026 Annual",
    )


def test_missing_format_and_title_do_not_infer_annual_from_series_name():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert not composite_series_title_match(
        "Batman", "", "", None, "Batman 2026 Annual", "2026",
    )


def test_missing_format_and_year_can_still_use_explicit_title():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert composite_series_title_match(
        "Batman", "One Bad Day", "", None, "Batman: One Bad Day",
    )


def test_unexplained_annual_cannot_beat_exact_regular_series_match():
    ranked = rank_volume_candidates(
        [
            {"id": 40, "name": "Batman 2026 Annual", "publisher": {"name": "DC Comics"}, "start_year": "2026"},
            {"id": 41, "name": "Batman", "publisher": {"name": "DC Comics"}, "start_year": "2025"},
        ],
        series="Batman",
        publisher="DC Comics",
        year="2026",
    )

    assert ranked[0].volume["id"] == 41
    annual_evidence = next(
        item for item in ranked[1].evidence if item.code == "series_title"
    )
    assert annual_evidence.status == "conflict"
    assert annual_evidence.score == -35


def test_supported_annual_can_still_beat_regular_series_when_metadata_says_annual():
    ranked = rank_volume_candidates(
        [
            {"id": 42, "name": "Batman 2026 Annual", "publisher": {"name": "DC Comics"}, "start_year": "2026"},
            {"id": 43, "name": "Batman", "publisher": {"name": "DC Comics"}, "start_year": "2025"},
        ],
        series="Batman",
        publisher="DC Comics",
        year="2026",
        publication_format="Annual",
        title="2026 Annual",
    )

    assert ranked[0].volume["id"] == 42
    assert next(
        item for item in ranked[0].evidence if item.code == "series_title"
    ).status == "composite"

def test_composite_identity_allows_connectors_before_creator_and_edition_descriptors():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    # The same reusable rule applies across publishers and series, not only
    # the Daredevil example that exposed the gap.
    assert composite_series_title_match(
        "Daredevil", "Chip Zdarsky Omnibus v01", "", "2024",
        "Daredevil by Chip Zdarsky Omnibus", "2024",
    )
    assert composite_series_title_match(
        "Batman", "Scott Snyder Omnibus Vol 1", "", "2023",
        "Batman by Scott Snyder Omnibus", "2023",
    )
    assert composite_series_title_match(
        "Amazing Spider-Man", "Nick Spencer Omnibus", "", "2022",
        "Amazing Spider-Man by Nick Spencer Omnibus", "2022",
    )


def test_composite_identity_still_rejects_unexplained_substantive_suffix():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert not composite_series_title_match(
        "Daredevil", "Chip Zdarsky Omnibus v01", "", "2024",
        "Daredevil: The Devil's Reign Omnibus", "2024",
    )


def test_connector_words_alone_do_not_create_composite_match():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert not composite_series_title_match(
        "Batman", "", "", "2024", "Batman: The", "2024",
    )


def test_creator_omnibus_candidate_is_ranked_as_composite():
    ranked = rank_volume_candidates(
        [
            {"id": 70, "name": "Daredevil by Chip Zdarsky Omnibus",
             "publisher": {"name": "Marvel"}, "start_year": "2024"},
            {"id": 71, "name": "Daredevil: The Devil's Reign Omnibus",
             "publisher": {"name": "Marvel"}, "start_year": "2024"},
        ],
        series="Daredevil",
        publisher="Marvel",
        year="2024",
        title="Chip Zdarsky Omnibus v01",
    )

    assert ranked[0].volume["id"] == 70
    assert next(
        item for item in ranked[0].evidence if item.code == "series_title"
    ).status == "composite"

def test_composite_identity_can_use_writer_when_title_is_empty():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert composite_series_title_match(
        "Daredevil", "", "Omnibus", "2024",
        "Daredevil by Chip Zdarsky Omnibus", "2024",
        writer="Chip Zdarsky",
    )


def test_writer_evidence_does_not_allow_unrelated_creator_or_edition_words():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert not composite_series_title_match(
        "Daredevil", "", "Omnibus", "2024",
        "Daredevil by Frank Miller Omnibus", "2024",
        writer="Chip Zdarsky",
    )


def test_writer_evidence_is_used_in_volume_candidate_ranking():
    ranked = rank_volume_candidates(
        [
            {"id": 72, "name": "Daredevil by Chip Zdarsky Omnibus",
             "publisher": {"name": "Marvel"}, "start_year": "2024"},
            {"id": 73, "name": "Daredevil by Frank Miller Omnibus",
             "publisher": {"name": "Marvel"}, "start_year": "2024"},
        ],
        series="Daredevil",
        publisher="Marvel",
        year="2024",
        publication_format="Omnibus",
        writer="Chip Zdarsky",
    )

    assert ranked[0].volume["id"] == 72
    assert next(
        item for item in ranked[0].evidence if item.code == "series_title"
    ).status == "composite"


def test_creator_led_omnibus_matches_with_blank_title_and_format():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert composite_series_title_match(
        "Daredevil", "", "", "2024",
        "Daredevil by Chip Zdarsky Omnibus", "2024",
        writer="Chip Zdarsky",
    )


def test_creator_led_omnibus_ranks_with_blank_title_and_format():
    ranked = rank_volume_candidates(
        [
            {"id": 74, "name": "Daredevil by Chip Zdarsky Omnibus",
             "publisher": {"name": "Marvel"}, "start_year": "2024"},
            {"id": 75, "name": "Daredevil by Frank Miller Omnibus",
             "publisher": {"name": "Marvel"}, "start_year": "2024"},
        ],
        series="Daredevil",
        publisher="Marvel",
        year="2024",
        writer="Chip Zdarsky",
    )

    assert ranked[0].volume["id"] == 74
    assert next(
        item for item in ranked[0].evidence if item.code == "series_title"
    ).status == "composite"


def test_writer_name_only_counts_immediately_after_by():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert not composite_series_title_match(
        "Daredevil", "", "", "2024",
        "Daredevil: Chip Zdarsky Omnibus", "2024",
        writer="Chip Zdarsky",
    )


def test_omnibus_descriptor_alone_does_not_create_composite_match():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert not composite_series_title_match(
        "Daredevil", "", "", "2024",
        "Daredevil Omnibus", "2024",
        writer="Chip Zdarsky",
    )


def test_annual_still_requires_independent_title_or_format_evidence():
    from archive_manager.services.candidate_ranking import composite_series_title_match

    assert not composite_series_title_match(
        "Batman", "", "", "2026", "Batman 2026 Annual", "2026",
    )


def test_supplied_publisher_match_is_respected_for_any_publisher():
    publisher_names = (
        "DC Comics",
        "Crew",
        "Urban Comics",
        "BOOM! Studios",
        "Fantagraphics",
        "Abril",
        "Dark Horse Comics",
    )
    candidates = [
        {
            "id": index,
            "name": "Absolute Batman",
            "publisher": {"name": publisher},
        }
        for index, publisher in enumerate(publisher_names, start=30)
    ]

    for expected_id, supplied in enumerate(publisher_names, start=30):
        ranked = rank_volume_candidates(
            candidates,
            series="Absolute Batman",
            publisher=supplied,
        )
        assert ranked[0].volume["id"] == expected_id
        match = next(item for item in ranked[0].evidence if item.code == "publisher")
        assert match.score == 40
        assert match.status == "match"
        for candidate in ranked[1:]:
            mismatch = next(item for item in candidate.evidence if item.code == "publisher")
            assert mismatch.score == -25
            assert mismatch.status == "conflict"


def test_missing_publisher_applies_modest_established_publisher_preference():
    candidates = [
        {"id": 40, "name": "Absolute Batman", "publisher": {"name": "Crew"}},
        {"id": 41, "name": "Absolute Batman", "publisher": {"name": "DC Comics"}},
        {"id": 42, "name": "Absolute Batman", "publisher": {"name": "Marvel Comics"}},
        {"id": 43, "name": "Absolute Batman", "publisher": {"name": "Image Comics"}},
        {"id": 44, "name": "Absolute Batman", "publisher": {"name": "IDW Publishing"}},
        {"id": 45, "name": "Absolute Batman", "publisher": {"name": "Dark Horse Comics"}},
        {"id": 46, "name": "Absolute Batman", "publisher": {"name": "Valiant"}},
        {"id": 47, "name": "Absolute Batman", "publisher": {"name": "Urban Comics"}},
    ]

    ranked = rank_volume_candidates(candidates, series="Absolute Batman")
    scores = {item.volume["id"]: item.score for item in ranked}
    assert scores == {41: 62, 42: 62, 43: 60, 44: 58, 45: 58, 46: 56, 40: 50, 47: 50}


def test_exact_title_match_outweighs_established_publisher_preference():
    ranked = rank_volume_candidates(
        [
            {"id": 50, "name": "Batman", "publisher": {"name": "DC Comics"}},
            {"id": 51, "name": "The Batman Adventures", "publisher": {"name": "Crew"}},
        ],
        series="The Batman Adventures",
    )

    assert ranked[0].volume["id"] == 51
    assert ranked[0].score == 50


def test_confirmed_history_preference_suppresses_global_publisher_popularity():
    ranked = rank_volume_candidates(
        [
            {"id": 60, "name": "Batman", "publisher": {"name": "Crew"}},
            {"id": 61, "name": "Batman", "publisher": {"name": "DC Comics"}},
        ],
        series="Batman",
        publisher="Crew",
        publisher_source="confirmed_history",
    )

    assert ranked[0].volume["id"] == 60
    assert next(item for item in ranked[0].evidence if item.code == "publisher").score == 24
    assert all(item.code != "publisher_priority" for item in ranked[0].evidence)


def test_title_matching_preserves_leading_article_and_repositions_trailing_article():
    from archive_manager.services.candidate_ranking import normalize_title

    assert normalize_title("Batman, The") == "the batman"
    assert normalize_title("The Batman") == "the batman"
    assert normalize_title("Batman") == "batman"
    assert normalize_title("The Batman") != normalize_title("Batman")


def test_title_matching_keeps_unicode_letters_and_folds_accents():
    from archive_manager.services.candidate_ranking import normalize_title

    assert normalize_title("ドラゴンボール") == "ドラゴンボール"
    assert normalize_title("Ñandú") == "nandu"
    assert normalize_title("Человек-Паук") == "человек паук"


def test_title_matching_keeps_series_year_variants_consistent():
    from archive_manager.services.candidate_ranking import normalize_title

    assert normalize_title("Nightwing (2016)") == normalize_title("Nightwing")


def test_non_latin_series_title_receives_exact_ranking_evidence():
    ranked = rank_volume_candidates(
        [{"id": 901, "name": "ドラゴンボール"}],
        series="ドラゴンボール",
    )
    assert ranked[0].score == 50
    assert any(item.code == "series_title" and item.status == "exact" for item in ranked[0].evidence)
