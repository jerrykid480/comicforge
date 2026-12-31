import zipfile

import pytest
from xml.etree import ElementTree as ET

from archive_manager.services.comicinfo_xml import (
    ComicInfoXmlError,
    normalize_comicinfo_metadata,
    normalize_comicinfo_pages,
    read_comicinfo_xml,
    serialize_comicinfo_xml,
)
from archive_manager.services.metadata_save import _verify_embedded_metadata


def test_serializes_only_the_supplied_editor_fields() -> None:
    updated = serialize_comicinfo_xml({
        "series": "New Series",
        "issue_number": "5",
        "writer": "Current Writer",
        "title": "New Title",
    })
    assert b"<Series>New Series</Series>" in updated
    assert b"<Number>5</Number>" in updated
    assert b"<Writer>Current Writer</Writer>" in updated
    assert b"<Title>New Title</Title>" in updated
    assert b"<StoryArc>" not in updated
    assert b"<CustomField>" not in updated


def test_legacy_reader_normalizes_case_before_values_enter_editor_state() -> None:
    legacy = b"<comicinfo><series>Batman</series><writer>Frank Miller</writer></comicinfo>"
    metadata = read_comicinfo_xml(legacy)
    updated = serialize_comicinfo_xml({
        "series": metadata["series"],
        "writer": metadata["writer"],
        "title": "The Dark Knight Returns",
    })
    assert b"<ComicInfo>" in updated
    assert b"<Series>Batman</Series>" in updated
    assert b"<Writer>Frank Miller</Writer>" in updated
    assert b"<Title>The Dark Knight Returns</Title>" in updated
    assert b"<writer>" not in updated
    assert b"<series>" not in updated


def test_duplicate_legacy_writer_values_are_resolved_during_inspection() -> None:
    legacy = b"<ComicInfo><Writer>Old</Writer><writer>Current</writer></ComicInfo>"
    inspected_fields = read_comicinfo_xml(legacy)
    updated = serialize_comicinfo_xml({"writer": inspected_fields["writer"]})
    assert inspected_fields["writer"] == "Current"
    assert updated.count(b"<Writer>") == 1
    assert b"<Writer>Current</Writer>" in updated
    assert b"Old" not in updated


def test_cleared_editor_field_is_not_restored_from_legacy_xml() -> None:
    legacy = b"<ComicInfo><Writer>Frank Miller</Writer><Series>Batman</Series></ComicInfo>"
    inspected_fields = read_comicinfo_xml(legacy)
    editor_fields = {**inspected_fields, "writer": ""}
    updated = serialize_comicinfo_xml(editor_fields)
    assert b"<Writer>" not in updated
    assert b"<Series>Batman</Series>" in updated


def test_none_and_blank_values_are_omitted() -> None:
    updated = serialize_comicinfo_xml({
        "title": "",
        "year": " ",
        "writer": None,
        "series": "Batman",
    })
    assert b"<Title" not in updated
    assert b"<Year" not in updated
    assert b"<Writer" not in updated
    assert b"<Series>Batman</Series>" in updated


def test_blank_numeric_field_does_not_fail_validation() -> None:
    updated = serialize_comicinfo_xml({"year": ""})
    assert b"<Year" not in updated


def test_serializer_always_emits_unqualified_comicinfo_root() -> None:
    updated = serialize_comicinfo_xml({"series": "Batman", "title": "Issue"})
    root = ET.fromstring(updated)
    assert root.tag == "ComicInfo"


def test_reader_rejects_dtd_and_entities() -> None:
    xml = b'<!DOCTYPE ComicInfo [<!ENTITY x "unsafe">]><ComicInfo><Title>&x;</Title></ComicInfo>'
    with pytest.raises(ComicInfoXmlError):
        read_comicinfo_xml(xml)


def test_serializer_rejects_unknown_fields() -> None:
    with pytest.raises(ComicInfoXmlError, match="Unsupported"):
        serialize_comicinfo_xml({"unknown_field": "value"})


def test_reader_reads_full_comicinfo_v20_metadata_and_page_attributes() -> None:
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
        {"image": 0, "type": "FrontCover", "double_page": False, "image_size": 1234,
         "image_width": 800, "image_height": 1200},
        {"image": 1, "type": "Story", "double_page": True, "image_size": 0,
         "image_width": -1, "image_height": -1, "bookmark": "Chapter 1"},
    ]


def test_serializes_fields_in_comicinfo_schema_order() -> None:
    updated = serialize_comicinfo_xml({
        "review": "Review",
        "community_rating": "4.5",
        "pages": [
            {"image": 0, "type": "FrontCover"},
            {"image": 1, "type": "Story", "double_page": True},
        ],
        "age_rating": "Teen",
        "alternate_series": "Detective Comics",
        "series": "Batman",
    })
    root = ET.fromstring(updated)
    assert [child.tag for child in root] == [
        "Series", "AlternateSeries", "AgeRating", "Pages",
        "CommunityRating", "Review",
    ]
    assert root.findall("Pages/Page")[1].attrib["DoublePage"] == "true"


@pytest.mark.parametrize("field,value", [
    ("month", 13), ("day", 32), ("page_count", -1),
    ("black_and_white", "Sometimes"), ("manga", "LeftToRight"),
    ("age_rating", "12+"), ("community_rating", 5.5),
])
def test_serializer_rejects_invalid_comicinfo_values(field: str, value: object) -> None:
    with pytest.raises(ComicInfoXmlError):
        serialize_comicinfo_xml({field: value})


def test_page_schema_defaults_are_omitted_from_xml_but_present_in_canonical_record() -> None:
    updated = serialize_comicinfo_xml({"pages": [{"image": 0}]})
    page = ET.fromstring(updated).find("Pages/Page")
    assert page is not None
    assert page.attrib == {"Image": "0"}
    assert read_comicinfo_xml(updated)["pages"] == normalize_comicinfo_pages([{"image": 0}])


def test_serializer_rejects_duplicate_page_image_indexes() -> None:
    with pytest.raises(ComicInfoXmlError, match="unique"):
        serialize_comicinfo_xml({"pages": [{"image": 0}, {"image": 0}]})


def test_page_normalization_canonicalizes_type_and_omits_empty_optional_strings() -> None:
    pages = normalize_comicinfo_pages([{
        "image": 0,
        "type": "  FrontCover   Story  ",
        "double_page": False,
        "image_size": 0,
        "image_width": -1,
        "key": "",
        "bookmark": "   ",
    }])

    assert pages == [{
        "image": 0,
        "type": "FrontCover Story",
        "double_page": False,
        "image_size": 0,
        "image_width": -1,
        "image_height": -1,
    }]


def test_reader_returns_canonical_page_records() -> None:
    xml = (
        b'<ComicInfo><Pages><Page Image="0" Type="  FrontCover   " '
        b'DoublePage="false" ImageSize="0" Key="" Bookmark="   "/></Pages></ComicInfo>'
    )

    assert read_comicinfo_xml(xml)["pages"] == [{
        "image": 0,
        "type": "FrontCover",
        "double_page": False,
        "image_size": 0,
        "image_width": -1,
        "image_height": -1,
    }]


def test_serializer_discards_draft_only_gtin() -> None:
    # GTIN is deliberately not a writable ComicInfo v2.0 editor field.
    with pytest.raises(ComicInfoXmlError, match="Unsupported"):
        serialize_comicinfo_xml({"gtin": "1234567890123"})


def test_page_serialization_uses_only_supported_attributes() -> None:
    updated = serialize_comicinfo_xml({
        "pages": [{"image": 0, "type": "FrontCover", "vendor": "discard"}],
    })
    page = ET.fromstring(updated).find("Pages/Page")
    assert page is not None
    assert page.attrib == {"Image": "0", "Type": "FrontCover"}


def test_pinned_xsd_rejects_invalid_age_rating() -> None:
    from archive_manager.services.comicinfo_schema import SchemaValidationError, validate_comicinfo_xml

    with pytest.raises(SchemaValidationError):
        validate_comicinfo_xml(b"<ComicInfo><AgeRating>12+</AgeRating></ComicInfo>")


def test_metadata_contract_matches_supported_comicinfo_fields() -> None:
    from archive_manager.services.metadata_contract import FIELD_DEFINITIONS, FIELD_TAGS, metadata_field_contract

    contract = metadata_field_contract()
    assert contract["schema_version"] == "2.0"
    assert [group["name"] for group in contract["groups"]] == ["Issue", "Credits", "Story & Content", "Technical & Pages", "Notes & Sources"]
    assert [group["title"] for group in contract["bulk_groups"]] == ["Issue", "Credits", "Story & Content", "Notes & Sources", "Technical", "Series identity", "Issue identity"]
    assert {field["field"] for field in contract["fields"]} == set(FIELD_DEFINITIONS)
    grouped = [field["field"] for group in contract["groups"] for field in group["fields"]]
    assert len(grouped) == len(set(grouped))
    assert set(grouped) == {
        name for name, definition in FIELD_DEFINITIONS.items()
        if definition["editable"] and not definition.get("comicforge_extension")
    }
    assert all(FIELD_DEFINITIONS[name]["xml_tag"] == tag for name, tag in FIELD_TAGS.items())
    assert FIELD_DEFINITIONS["gtin"]["read_only_extension"] is True
    assert FIELD_DEFINITIONS["story_arc_number"]["read_only_extension"] is True
    assert contract["options"]["black_and_white"] == ["Unknown", "No", "Yes"]
    assert contract["options"]["manga"] == ["Unknown", "No", "Yes", "YesAndRightToLeft"]
    assert "FrontCover" in contract["page_types"]
    assert {field["field"] for field in contract["page_fields"]} >= {"image", "type", "double_page", "bookmark"}
    assert "page_count" not in grouped
    official_series = next(field for field in contract["fields"] if field["field"] == "official_series")
    assert official_series["editable"] is True
    assert official_series["bulk_editable"] is True
    assert "official_series" not in grouped


def test_official_series_extension_is_read_written_and_clearable() -> None:
    legacy = b"<ComicInfo><Series>TMNT</Series><OfficialSeries>Teenage Mutant Ninja Turtles</OfficialSeries></ComicInfo>"
    metadata = read_comicinfo_xml(legacy)
    assert metadata["series"] == "TMNT"
    assert metadata["official_series"] == "Teenage Mutant Ninja Turtles"

    updated = serialize_comicinfo_xml({
        "series": metadata["series"],
        "official_series": metadata["official_series"],
    })
    assert b"<Series>TMNT</Series>" in updated
    assert b"<OfficialSeries>Teenage Mutant Ninja Turtles</OfficialSeries>" in updated
    assert read_comicinfo_xml(updated)["official_series"] == "Teenage Mutant Ninja Turtles"

    cleared = serialize_comicinfo_xml({"series": "TMNT", "official_series": ""})
    assert b"<OfficialSeries>" not in cleared
    assert read_comicinfo_xml(cleared).get("official_series") is None


def test_official_issue_extension_is_read_written_and_clearable() -> None:
    legacy = b"<ComicInfo><Number>1-2</Number><OfficialIssue>2</OfficialIssue></ComicInfo>"
    metadata = read_comicinfo_xml(legacy)
    assert metadata["issue_number"] == "1-2"
    assert metadata["official_issue"] == "2"

    updated = serialize_comicinfo_xml({
        "issue_number": metadata["issue_number"],
        "official_issue": metadata["official_issue"],
    })
    assert b"<Number>1-2</Number>" in updated
    assert b"<OfficialIssue>2</OfficialIssue>" in updated
    assert read_comicinfo_xml(updated)["official_issue"] == "2"

    cleared = serialize_comicinfo_xml({"issue_number": "1-2", "official_issue": ""})
    assert b"<OfficialIssue>" not in cleared
    assert read_comicinfo_xml(cleared).get("official_issue") is None


def test_official_series_extension_does_not_enable_other_unknown_xml() -> None:
    updated = serialize_comicinfo_xml({
        "series": "TMNT",
        "official_series": "Teenage Mutant Ninja Turtles",
    })
    assert b"<OfficialSeries>Teenage Mutant Ninja Turtles</OfficialSeries>" in updated
    assert b"<VendorField>" not in updated


def test_pinned_xsd_accepts_official_series_and_issue_extensions_only() -> None:
    from archive_manager.services.comicinfo_schema import SchemaValidationError, validate_comicinfo_xml

    validate_comicinfo_xml(
        b"<ComicInfo><Series>TMNT</Series><OfficialSeries>Teenage Mutant Ninja Turtles</OfficialSeries><Number>1-2</Number><OfficialIssue>2</OfficialIssue></ComicInfo>"
    )
    with pytest.raises(SchemaValidationError):
        validate_comicinfo_xml(b"<ComicInfo><VendorField>not supported</VendorField></ComicInfo>")


def test_official_issue_extension_rejects_duplicates() -> None:
    from archive_manager.services.comicinfo_schema import SchemaValidationError, validate_comicinfo_xml

    with pytest.raises(SchemaValidationError, match="duplicate OfficialIssue"):
        validate_comicinfo_xml(
            b"<ComicInfo><OfficialIssue>1</OfficialIssue><OfficialIssue>2</OfficialIssue></ComicInfo>"
        )


def test_official_series_extension_rejects_duplicates() -> None:
    from archive_manager.services.comicinfo_schema import SchemaValidationError, validate_comicinfo_xml

    with pytest.raises(SchemaValidationError, match="duplicate OfficialSeries"):
        validate_comicinfo_xml(
            b"<ComicInfo><OfficialSeries>TMNT</OfficialSeries><OfficialSeries>Teenage Mutant Ninja Turtles</OfficialSeries></ComicInfo>"
        )


def test_save_does_not_inherit_legacy_xml_structure_or_values() -> None:
    legacy = (
        b'<comicinfo vendor="discard"><series><part>Batman</part></series>'
        b'<writer>Frank Miller</writer><pages vendor="discard">'
        b'<page Image="0" Type="FrontCover" VendorAttr="discard"/>'
        b'</pages></comicinfo>'
    )
    inspected = read_comicinfo_xml(legacy)
    updated = serialize_comicinfo_xml({
        "title": "Year One",
        "series": inspected["series"],
        "writer": inspected["writer"],
        "pages": inspected["pages"],
    })

    root = ET.fromstring(updated)
    assert root.tag == "ComicInfo"
    assert root.attrib == {}
    assert [child.tag for child in root] == ["Title", "Series", "Writer", "Pages"]
    assert root.findtext("Series") == "Batman"
    assert root.findtext("Writer") == "Frank Miller"
    page = root.find("Pages/Page")
    assert page is not None
    assert page.attrib == {"Image": "0", "Type": "FrontCover"}
    assert all(not list(child) for child in root if child.tag != "Pages")


def test_reader_accepts_legacy_page_attribute_casing() -> None:
    legacy = (
        b'<ComicInfo><pages><page image="0" type="FrontCover" '
        b'doublepage="TRUE" imagesize="1234" imagewidth="800" '
        b'imageheight="1200" key="front" bookmark="Cover" vendor="drop"/>'
        b'</pages></ComicInfo>'
    )
    pages = read_comicinfo_xml(legacy)["pages"]
    updated = serialize_comicinfo_xml({"pages": pages})
    page = ET.fromstring(updated).find("Pages/Page")
    assert page is not None
    assert page.attrib == {
        "Image": "0", "Type": "FrontCover", "DoublePage": "true",
        "ImageSize": "1234", "ImageWidth": "800", "ImageHeight": "1200",
        "Key": "front", "Bookmark": "Cover",
    }



def test_scalar_metadata_normalization_is_shared_by_inspection_and_serialization() -> None:
    raw = {
        "series": "  Batman  ",
        "issue_number": "001.50",
        "year": "02024",
        "month": "02",
        "community_rating": "4.50",
        "page_count": 0,
        "writer": "  Frank Miller  ",
        "title": "   ",
        "pages": [{"image": 0, "type": " Story "}],
    }
    normalized = normalize_comicinfo_metadata(raw)
    assert normalized == {
        "series": "Batman",
        "issue_number": "001.50",
        "year": "2024",
        "month": "2",
        "community_rating": "4.50",
        "page_count": "0",
        "writer": "Frank Miller",
        "title": None,
        "pages": normalize_comicinfo_pages([{"image": 0, "type": " Story "}]),
    }
    assert normalize_comicinfo_metadata(normalized) == normalized
    serialized = serialize_comicinfo_xml(raw)
    assert b"<Series>Batman</Series>" in serialized
    assert b"<Year>2024</Year>" in serialized
    assert b"<Month>2</Month>" in serialized
    assert b"<Number>001.50</Number>" in serialized
    assert b"<PageCount>0</PageCount>" in serialized
    assert b"<Title>" not in serialized


def test_xml_inspection_returns_canonical_scalar_values() -> None:
    xml = (
        b"<ComicInfo><Series> Batman </Series><Number>001</Number>"
        b"<Year>02024</Year><Month>02</Month><PageCount>0</PageCount>"
        b"<CommunityRating>4.50</CommunityRating></ComicInfo>"
    )
    assert read_comicinfo_xml(xml) == {
        "series": "Batman",
        "issue_number": "001",
        "year": "2024",
        "month": "2",
        "page_count": "0",
        "community_rating": "4.50",
    }


def test_save_verification_compares_canonical_scalar_values(tmp_path) -> None:
    archive_path = tmp_path / "canonical-values.cbz"
    updates = {
        "series": " Batman ",
        "issue_number": "001",
        "year": "02024",
        "month": "02",
        "page_count": 0,
        "pages": None,
    }
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("ComicInfo.xml", serialize_comicinfo_xml(updates))

    _verify_embedded_metadata(
        archive_path,
        {"metadata_source": "ComicInfo.xml"},
        updates,
    )


@pytest.mark.parametrize("field,value", [
    ("year", True),
    ("month", "13"),
    ("community_rating", "5.001"),
    ("community_rating", "NaN"),
    ("black_and_white", "Maybe"),
])
def test_canonical_metadata_normalizer_rejects_invalid_scalar_values(field, value) -> None:
    with pytest.raises(ComicInfoXmlError):
        normalize_comicinfo_metadata({field: value}, validate=True)



def test_inspection_preserves_invalid_scalar_values_for_schema_diagnostics() -> None:
    xml = b"<ComicInfo><AgeRating>12+</AgeRating></ComicInfo>"
    assert read_comicinfo_xml(xml) == {"age_rating": "12+"}
    with pytest.raises(ComicInfoXmlError):
        serialize_comicinfo_xml({"age_rating": "12+"})



def test_inspection_preserves_non_finite_decimal_for_schema_diagnostics() -> None:
    assert read_comicinfo_xml(
        b"<ComicInfo><CommunityRating>NaN</CommunityRating></ComicInfo>"
    ) == {"community_rating": "NaN"}
    with pytest.raises(ComicInfoXmlError):
        normalize_comicinfo_metadata({"community_rating": "NaN"}, validate=True)
