from archive_manager.services import identification_engine as providers


def test_comicvine_issue_notes_are_not_mapped_to_comicinfo():
    issue = {
        "id": 887001,
        "name": "Example Issue",
        "issue_number": "1",
        "notes": "Provider notes must not be copied into ComicInfo Notes.",
        "volume": {"id": 123456, "name": "Example Series"},
    }

    metadata = providers._comicvine_issue_to_comicinfo(
        issue,
        existing_metadata={"notes": "Old InkTag and ComicTagger provenance."},
    )

    assert "notes" not in metadata


def test_comicvine_issue_without_notes_does_not_copy_existing_notes():
    issue = {
        "id": 887001,
        "name": "Example Issue",
        "issue_number": "1",
        "volume": {"id": 123456, "name": "Example Series"},
    }

    metadata = providers._comicvine_issue_to_comicinfo(
        issue,
        existing_metadata={"notes": "Old notes that must be replaced."},
    )

    assert "notes" not in metadata


def test_comicvine_issue_metadata_preserves_preferred_series_with_official_series():
    issue = {
        "id": 887002,
        "name": "Example Issue",
        "issue_number": "1",
        "volume": {"id": 123457, "name": "Teenage Mutant Ninja Turtles"},
    }

    metadata = providers._comicvine_issue_to_comicinfo(
        issue,
        existing_metadata={
            "series": "TMNT",
            "official_series": "Teenage Mutant Ninja Turtles",
        },
    )

    assert metadata["series"] == "TMNT"


def test_identified_metadata_updates_series_when_official_series_is_set_by_default():
    from archive_manager.services.identification_workflow import build_identified_metadata

    result = build_identified_metadata(
        {"series": "TMNT", "official_series": "Teenage Mutant Ninja Turtles"},
        {"id": 123457, "name": "Teenage Mutant Ninja Turtles"},
        {"id": 887003, "issue_number": "1", "name": "Example Issue"},
        {"series": "Teenage Mutant Ninja Turtles", "title": "Example Issue"},
    )

    assert result["series"] == "Teenage Mutant Ninja Turtles"
    assert "official_series" not in result
