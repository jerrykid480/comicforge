import pytest

from comicsmith.services.comicinfo_xml import ComicInfoXmlError, update_comicinfo_xml


def test_updates_known_fields_and_preserves_unknown_fields() -> None:
    original = b"""<ComicInfo custom="keep"><Series>Old Series</Series><Number>4</Number><CustomField>preserve me</CustomField><StoryArc>Old Arc</StoryArc></ComicInfo>"""
    updated = update_comicinfo_xml(
        original,
        {"series": "New Series", "issue_number": "5", "story_arc": None, "title": "New Title"},
    )
    assert b'custom="keep"' in updated
    assert b"<Series>New Series</Series>" in updated
    assert b"<Number>5</Number>" in updated
    assert b"<CustomField>preserve me</CustomField>" in updated
    assert b"<StoryArc>Old Arc</StoryArc>" in updated
    assert b"<Title>New Title</Title>" in updated


def test_empty_string_clears_existing_value() -> None:
    updated = update_comicinfo_xml(b"<ComicInfo><Title>Old</Title></ComicInfo>", {"title": ""})
    assert b"<Title />" in updated or b"<Title></Title>" in updated


def test_preserves_namespace() -> None:
    updated = update_comicinfo_xml(
        b'<ComicInfo xmlns="urn:comic"><Series>Old</Series></ComicInfo>',
        {"series": "New", "title": "Issue"},
    )
    assert b"urn:comic" in updated
    assert b"New" in updated
    assert b"Issue" in updated


def test_rejects_dtd_and_entities() -> None:
    xml = b'<!DOCTYPE ComicInfo [<!ENTITY x "unsafe">]><ComicInfo><Title>&x;</Title></ComicInfo>'
    with pytest.raises(ComicInfoXmlError):
        update_comicinfo_xml(xml, {"title": "safe"})


def test_rejects_unknown_fields() -> None:
    with pytest.raises(ComicInfoXmlError, match="Unsupported"):
        update_comicinfo_xml(b"<ComicInfo />", {"unknown_field": "value"})


def test_rejects_duplicate_known_elements() -> None:
    xml = b"<ComicInfo><Series>A</Series><Series>B</Series></ComicInfo>"
    with pytest.raises(ComicInfoXmlError, match="duplicate Series"):
        update_comicinfo_xml(xml, {"series": "C"})


def test_notes_field_can_be_updated_without_losing_existing_text() -> None:
    original = b"<ComicInfo><Notes>Tagged with ComicTagger [CVDB123]</Notes></ComicInfo>"
    updated = update_comicinfo_xml(original, {"notes": "Tagged with ComicSmith [CVDB123]"})
    assert b"ComicSmith" in updated
    assert b"CVDB123" in updated
