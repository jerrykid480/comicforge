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



def test_updates_notes_and_collected_edition_fields() -> None:
    original = b"<ComicInfo><Number>2-7</Number><Volume>2</Volume></ComicInfo>"
    updated = update_comicinfo_xml(
        original,
        {"notes": "ComicVine ID: 12345", "isbn": "9780000000000", "format": "Trade Paperback"},
    )
    assert b"<Number>2-7</Number>" in updated
    assert b"<Volume>2</Volume>" in updated
    assert b"<Notes>ComicVine ID: 12345</Notes>" in updated
    assert b"<ISBN>9780000000000</ISBN>" in updated
    assert b"<Format>Trade Paperback</Format>" in updated
