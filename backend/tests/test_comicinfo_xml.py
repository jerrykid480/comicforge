import pytest

from archive_manager.services.comicinfo_xml import (
    ComicInfoXmlError,
    read_comicinfo_xml,
    update_comicinfo_xml,
)


def test_updates_known_fields_and_discards_unknown_fields() -> None:
    original = b"""<ComicInfo custom="keep"><Series>Old Series</Series><Number>4</Number><CustomField>preserve me</CustomField><StoryArc>Old Arc</StoryArc></ComicInfo>"""
    updated = update_comicinfo_xml(
        original,
        {"series": "New Series", "issue_number": "5", "story_arc": None, "title": "New Title"},
    )
    assert b'custom="keep"' not in updated
    assert b"<Series>New Series</Series>" in updated
    assert b"<Number>5</Number>" in updated
    assert b"<CustomField>preserve me</CustomField>" not in updated
    assert b"<StoryArc>Old Arc</StoryArc>" in updated
    assert b"<Title>New Title</Title>" in updated


def test_discards_unknown_elements_and_draft_extensions_without_field_updates() -> None:
    original = b'<ComicInfo Vendor="legacy"><Series>Batman</Series><GTIN>123</GTIN><Custom><Nested>data</Nested></Custom><StoryArcNumber>3</StoryArcNumber></ComicInfo>'
    updated = update_comicinfo_xml(original, {"title": "Issue"})
    assert b"<Series>Batman</Series>" in updated
    assert b"<Title>Issue</Title>" in updated
    assert b"Vendor=" not in updated
    assert b"<GTIN>" not in updated
    assert b"<Custom>" not in updated
    assert b"<Nested>" not in updated
    assert b"<StoryArcNumber>" not in updated


def test_empty_string_omits_cleared_element() -> None:
    updated = update_comicinfo_xml(b"<ComicInfo><Title>Old</Title><Year>2020</Year></ComicInfo>", {"title": "", "year": " "})
    assert b"<Title" not in updated
    assert b"<Year" not in updated


def test_blank_numeric_field_does_not_fail_validation() -> None:
    updated = update_comicinfo_xml(b"<ComicInfo><Year>2020</Year></ComicInfo>", {"year": ""})
    assert b"<Year" not in updated


def test_rejects_nonstandard_namespace() -> None:
    with pytest.raises(ComicInfoXmlError, match="schema v2.0"):
        update_comicinfo_xml(
            b'<ComicInfo xmlns="urn:comic"><Series>Old</Series></ComicInfo>',
            {"series": "New", "title": "Issue"},
        )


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



def test_reads_full_comicinfo_v20_metadata_and_page_attributes() -> None:
    xml = b"""<ComicInfo>
      <Title>Collected Edition</Title><AlternateSeries>Batman</AlternateSeries>
      <AlternateNumber>2-7</AlternateNumber><AlternateCount>100</AlternateCount>
      <Imprint>DC Black Label</Imprint><PageCount>180</PageCount>
      <BlackAndWhite>No</BlackAndWhite><Manga>YesAndRightToLeft</Manga>
      <ScanInformation>Scanned by Example</ScanInformation>
      <AgeRating>Teen</AgeRating><CommunityRating>4.25</CommunityRating>
      <MainCharacterOrTeam>Batman</MainCharacterOrTeam>
      <Review>Personal review</Review>
      <Pages><Page Image="0" Type="FrontCover" ImageSize="1234" ImageWidth="800" ImageHeight="1200"/>
      <Page Image="1" Type="Story" DoublePage="true" Bookmark="Chapter 1"/></Pages>
      <GTIN>1234567890123</GTIN>
    </ComicInfo>"""
    metadata = read_comicinfo_xml(xml)
    assert metadata["alternate_series"] == "Batman"
    assert metadata["alternate_number"] == "2-7"
    assert metadata["imprint"] == "DC Black Label"
    assert metadata["black_and_white"] == "No"
    assert metadata["manga"] == "YesAndRightToLeft"
    assert metadata["community_rating"] == "4.25"
    assert metadata["review"] == "Personal review"
    assert metadata["gtin"] == "1234567890123"
    assert metadata["pages"] == [
        {"image": 0, "type": "FrontCover", "image_size": 1234,
         "image_width": 800, "image_height": 1200},
        {"image": 1, "type": "Story", "double_page": True, "bookmark": "Chapter 1"},
    ]


def test_writes_new_fields_in_comicinfo_schema_order() -> None:
    from xml.etree import ElementTree as ET

    updated = update_comicinfo_xml(
        b"<ComicInfo><Series>Batman</Series></ComicInfo>",
        {"review": "Review", "community_rating": "4.5", "pages": [
            {"image": 0, "type": "FrontCover"},
            {"image": 1, "type": "Story", "double_page": True},
        ], "age_rating": "Teen", "alternate_series": "Detective Comics"},
    )
    root = ET.fromstring(updated)
    tags = [child.tag for child in root]
    assert tags == ["Series", "AlternateSeries", "AgeRating", "Pages",
                    "CommunityRating", "Review"]
    assert root.findall("Pages/Page")[1].attrib["DoublePage"] == "true"


@pytest.mark.parametrize("field,value", [
    ("month", 13), ("day", 32), ("page_count", -1),
    ("black_and_white", "Sometimes"), ("manga", "LeftToRight"),
    ("age_rating", "12+"), ("community_rating", 5.5),
])
def test_rejects_invalid_comicinfo_values(field: str, value: object) -> None:
    with pytest.raises(ComicInfoXmlError):
        update_comicinfo_xml(b"<ComicInfo />", {field: value})


def test_page_type_and_double_page_can_be_cleared() -> None:
    original = b'<ComicInfo><Pages><Page Image="0" Type="Story" DoublePage="true"/></Pages></ComicInfo>'
    updated = update_comicinfo_xml(original, {"pages": [{"image": 0}]})
    assert b'Type="Story"' not in updated
    assert b'DoublePage="true"' not in updated


def test_rejects_duplicate_pages_elements() -> None:
    xml = b"<ComicInfo><Pages/><Pages/></ComicInfo>"
    with pytest.raises(ComicInfoXmlError, match="duplicate Pages"):
        update_comicinfo_xml(xml, {"pages": []})


def test_rejects_duplicate_page_image_indexes() -> None:
    with pytest.raises(ComicInfoXmlError, match="unique"):
        update_comicinfo_xml(
            b"<ComicInfo />",
            {"pages": [{"image": 0}, {"image": 0}]},
        )


def test_discards_draft_only_gtin_when_saving_v20_fields() -> None:
    original = b"<ComicInfo><GTIN>1234567890123</GTIN><Series>Old</Series></ComicInfo>"
    updated = update_comicinfo_xml(original, {"series": "New"})
    assert b"<GTIN>1234567890123</GTIN>" not in updated



def test_page_update_discards_unknown_attributes_on_retained_pages() -> None:
    original = b'<ComicInfo><Pages><Page Image="0" Type="FrontCover" VendorAttr="keep"/></Pages></ComicInfo>'
    updated = update_comicinfo_xml(
        original, {"pages": [{"image": 0, "type": "FrontCover"}]}
    )
    assert b'VendorAttr="keep"' not in updated


def test_pinned_xsd_rejects_invalid_age_rating() -> None:
    from archive_manager.services.comicinfo_schema import SchemaValidationError, validate_comicinfo_xml

    with pytest.raises(SchemaValidationError):
        validate_comicinfo_xml(b"<ComicInfo><AgeRating>12+</AgeRating></ComicInfo>")


def test_save_normalizes_legacy_element_order() -> None:
    updated = update_comicinfo_xml(
        b"<ComicInfo><Review>R</Review><Number>2</Number><Series>S</Series></ComicInfo>",
        {"title": "T"},
    )
    from xml.etree import ElementTree as ET
    root = ET.fromstring(updated)
    assert [child.tag for child in root] == ["Title", "Series", "Number", "Review"]


@pytest.mark.parametrize(("source_value", "expected_value"), [
    ("False", "false"),
    ("TRUE", "true"),
    ("0", "false"),
    ("1", "true"),
])
def test_save_normalizes_retained_page_double_page_boolean(
    source_value: str, expected_value: str,
) -> None:
    xml = (
        '<ComicInfo><Series>Batman</Series><Pages>'
        f'<Page Image="0" Type="Story" DoublePage="{source_value}"/>'
        '</Pages></ComicInfo>'
    ).encode()
    updated = update_comicinfo_xml(xml, {"series": "Detective Comics"})
    assert f'DoublePage="{expected_value}"'.encode() in updated


def test_save_rejects_invalid_retained_page_double_page_boolean() -> None:
    xml = (
        b'<ComicInfo><Pages><Page Image="0" Type="Story" '
        b'DoublePage="sometimes"/></Pages></ComicInfo>'
    )
    with pytest.raises(ComicInfoXmlError, match="DoublePage must be"):
        update_comicinfo_xml(xml, {"title": "Issue"})
