from archive_manager.product_identity import PRODUCT_NAME
from archive_manager.services.comicvine_notes import (
    extract_comicvine_issue_ids, extract_comicvine_volume_ids, parse_comicvine_note_entries,
)


def test_extracts_comictagger_and_mylar_note_formats():
    notes = "Tagged with ComicTagger using info from Comic Vine [Issue ID 989653] [CVDB1234]"
    assert extract_comicvine_issue_ids(notes) == (989653, 1234)


def test_extracts_urn_and_api_url_and_deduplicates():
    notes = "urn:comicvine:issue:42 https://comicvine.gamespot.com/api/issue/4000-42/"
    assert extract_comicvine_issue_ids(notes) == (42,)


def test_ignores_other_providers_and_free_text():
    assert extract_comicvine_issue_ids("Metron issue 123, no ComicVine identifier") == ()


def test_rejects_zero_and_oversized_ids():
    assert extract_comicvine_issue_ids("[CVDB0] [CVDB999999999999999999]") == ()


def test_parses_inktag_provenance_and_both_comicvine_ids():
    notes = "Tagged with InkTag 0.14.1 using info from Comic Vine on 2026-11-25 14:31:24. [Issue ID 1200818] [Volume ID 160511]"
    entries = parse_comicvine_note_entries(notes)
    assert len(entries) == 1
    assert entries[0].application == "InkTag"
    assert entries[0].version == "0.14.1"
    assert entries[0].tagged_at == "2026-11-25 14:31:24"
    assert entries[0].issue_id == 1200818
    assert entries[0].volume_id == 160511
    assert extract_comicvine_issue_ids(notes) == (1200818,)
    assert extract_comicvine_volume_ids(notes) == (160511,)


def test_parses_comictagger_provenance_and_both_comicvine_ids():
    notes = "Tagged with ComicTagger 1.6.0b5 using info from Comic Vine on 2025-08-30 02:56:59. [Issue ID 900357]"
    entries = parse_comicvine_note_entries(notes)
    assert len(entries) == 1
    assert entries[0].application == "ComicTagger"
    assert entries[0].version == "1.6.0b5"
    assert entries[0].tagged_at == "2025-08-30 02:56:59"
    assert entries[0].issue_id == 900357
    assert entries[0].volume_id is None


def test_multiple_provenance_entries_keep_ids_scoped_to_each_entry():
    notes = (
        "Tagged with InkTag 0.14.1 using info from Comic Vine on 2026-11-25 14:31:24. [Issue ID 1200818] [Volume ID 160511]\n"
        "Tagged with ComicTagger 1.6.0b5 using info from Comic Vine on 2025-08-30 02:56:59. [Issue ID 900357]"
    )
    entries = parse_comicvine_note_entries(notes)
    assert [(entry.issue_id, entry.volume_id) for entry in entries] == [(1200818, 160511), (900357, None)]

def test_parses_current_product_provenance_without_a_version():
    notes = f"Tagged with {PRODUCT_NAME} using info from Comic Vine on 2026-12-20 21:15:30. [Issue ID 1204479] [Volume ID 160511]"
    entries = parse_comicvine_note_entries(notes)
    assert len(entries) == 1
    assert entries[0].application == PRODUCT_NAME
    assert entries[0].version is None
    assert entries[0].tagged_at == "2026-12-20 21:15:30"
    assert entries[0].issue_id == 1204479
    assert entries[0].volume_id == 160511
    assert extract_comicvine_issue_ids(notes) == (1204479,)
    assert extract_comicvine_volume_ids(notes) == (160511,)


def test_parses_historical_comicsmith_provenance():
    notes = "Tagged with ComicSmith 1.0 using info from Comic Vine [Issue ID 42] [Volume ID 24]"
    entries = parse_comicvine_note_entries(notes)
    assert len(entries) == 1
    assert entries[0].application == "ComicSmith"
    assert entries[0].issue_id == 42
    assert entries[0].volume_id == 24



def test_parses_unknown_application_without_an_allowlist():
    notes = "Tagged with FutureComicTool 3.4.1 using info from Comic Vine on 2026-12-20 21:15:30. [CVDB597560]"
    entries = parse_comicvine_note_entries(notes)
    assert len(entries) == 1
    assert entries[0].application == "FutureComicTool"
    assert entries[0].version == "3.4.1"
    assert entries[0].tagged_at == "2026-12-20 21:15:30"
    assert entries[0].issue_id == 597560


def test_parses_scraped_comicvine_provenance_without_assuming_an_app():
    notes = "Scraped metadata from ComicVine [CVDB597560]"
    entries = parse_comicvine_note_entries(notes)
    assert len(entries) == 1
    assert entries[0].application is None
    assert entries[0].version is None
    assert entries[0].tagged_at is None
    assert entries[0].issue_id == 597560


def test_scopes_scraped_provenance_ids_before_following_tag_record():
    notes = (
        "Scraped metadata from ComicVine [CVDB597560]\\n"
        "Tagged with FutureComicTool 3.4.1 using info from Comic Vine [CVDB42]"
    )
    entries = parse_comicvine_note_entries(notes)
    assert [(entry.application, entry.issue_id) for entry in entries] == [
        (None, 597560),
        ("FutureComicTool", 42),
    ]
