from archive_manager.api.providers import _pending_metadata_requires_fresh_search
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


def test_parses_comictagger_provenance():
    notes = "Tagged with ComicTagger 1.6.0b5 using info from Comic Vine on 2025-08-30 02:56:59. [Issue ID 900357]"
    entry, = parse_comicvine_note_entries(notes)
    assert (entry.application, entry.version, entry.tagged_at, entry.issue_id) == (
        "ComicTagger", "1.6.0b5", "2025-08-30 02:56:59", 900357,
    )


def test_all_six_generic_provenance_prefixes_are_recognized():
    notes = "\n".join([
        "Tagged with FutureTagger [CVDB11]",
        "Tagged by AnotherTool [CVDB12]",
        "Tagged metadata with MetadataTool [CVDB13]",
        "Scraped with FutureScraper [CVDB14]",
        "Scraped by AnotherScraper [CVDB15]",
        "Scraped metadata from ComicVine [CVDB16]",
    ])
    entries = parse_comicvine_note_entries(notes)
    assert len(entries) == 6
    assert [entry.issue_id for entry in entries] == [11, 12, 13, 14, 15, 16]
    assert [entry.application for entry in entries] == [
        "FutureTagger", "AnotherTool", "MetadataTool",
        "FutureScraper", "AnotherScraper", None,
    ]


def test_parses_unknown_application_without_an_allowlist():
    entry, = parse_comicvine_note_entries(
        "Tagged with FutureComicTool 3.4.1 using info from Comic Vine on 2026-12-20 21:15:30. [CVDB597560]"
    )
    assert (entry.application, entry.version, entry.tagged_at, entry.issue_id) == (
        "FutureComicTool", "3.4.1", "2026-12-20 21:15:30", 597560,
    )


def test_scraped_metadata_does_not_assume_an_application():
    entry, = parse_comicvine_note_entries("Scraped metadata from ComicVine [CVDB597560]")
    assert entry.application is None
    assert entry.version is None
    assert entry.issue_id == 597560


def test_scopes_ids_to_each_provenance_record():
    notes = (
        "Scraped metadata from ComicVine [CVDB597560]\n"
        "Tagged with FutureComicTool 3.4.1 using info from Comic Vine [CVDB42]"
    )
    entries = parse_comicvine_note_entries(notes)
    assert [(entry.application, entry.issue_id) for entry in entries] == [
        (None, 597560), ("FutureComicTool", 42),
    ]


def test_parses_current_product_provenance():
    notes = f"Tagged with {PRODUCT_NAME} using info from Comic Vine on 2026-12-20 21:15:30. [Issue ID 1204479] [Volume ID 160511]"
    entry, = parse_comicvine_note_entries(notes)
    assert entry.application == PRODUCT_NAME
    assert entry.version is None
    assert entry.tagged_at == "2026-12-20 21:15:30"
    assert entry.issue_id == 1204479
    assert entry.volume_id == 160511


def test_historical_provenance_remains_parseable():
    entry, = parse_comicvine_note_entries(
        "Tagged with ComicSmith 1.0 using info from Comic Vine [Issue ID 42] [Volume ID 24]"
    )
    assert (entry.application, entry.issue_id, entry.volume_id) == ("ComicSmith", 42, 24)


def test_pending_filename_metadata_requires_fresh_search():
    assert _pending_metadata_requires_fresh_search("Filename", None, None) is True


def test_unchanged_pending_comicvine_ids_allow_saved_id_fast_path():
    saved = "Tagged with ComicForge using info from Comic Vine on 2026-12-20 10:00:00. [Issue ID 42] [Volume ID 24]"
    pending = "Tagged with ComicForge using info from Comic Vine on 2026-12-21 11:00:00. [Issue ID 42] [Volume ID 24]"
    assert _pending_metadata_requires_fresh_search("ComicInfo.xml", saved, pending) is False


def test_changed_pending_issue_id_requires_fresh_search():
    saved = "Tagged with ComicForge [Issue ID 42] [Volume ID 24]"
    pending = "Tagged with ComicForge [Issue ID 43] [Volume ID 24]"
    assert _pending_metadata_requires_fresh_search("ComicInfo.xml", saved, pending) is True


def test_changed_pending_volume_id_requires_fresh_search():
    saved = "Tagged with ComicForge [Issue ID 42] [Volume ID 24]"
    pending = "Tagged with ComicForge [Issue ID 42] [Volume ID 25]"
    assert _pending_metadata_requires_fresh_search("ComicInfo.xml", saved, pending) is True


def test_cleared_pending_ids_require_fresh_search():
    saved = "Tagged with ComicForge [Issue ID 42] [Volume ID 24]"
    assert _pending_metadata_requires_fresh_search("ComicInfo.xml", saved, "") is True


def test_no_pending_draft_preserves_saved_id_fast_path():
    saved = "Tagged with ComicForge [Issue ID 42] [Volume ID 24]"
    assert _pending_metadata_requires_fresh_search("ComicInfo.xml", saved, None) is False


def test_pending_draft_without_saved_ids_requires_fresh_search():
    assert _pending_metadata_requires_fresh_search("ComicInfo.xml", "Existing notes", "Edited notes") is True
