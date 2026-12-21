from comicsmith.services.comicvine_notes import extract_comicvine_issue_ids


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
