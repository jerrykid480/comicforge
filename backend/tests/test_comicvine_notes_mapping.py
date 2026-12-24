from archive_manager.api import providers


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
