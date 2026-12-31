from io import BytesIO
from PIL import Image
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from archive_manager.services import archive_inspector
from archive_manager.services.archive_inspector import ArchiveInspectionError, extract_cover_image_bytes, extract_cover_preview, extract_page_preview, inspect_double_page_candidates, inspect_cbr, inspect_cbz


def make_cbz(entries: dict[str, bytes]) -> BytesIO:
    stream = BytesIO()
    with ZipFile(stream, "w", ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    stream.seek(0)
    return stream


def test_inspects_cbz_pages_and_comicinfo() -> None:
    stream = make_cbz({
        "pages/10.jpg": b"page ten",
        "pages/2.jpg": b"page two",
        "ComicInfo.xml": b"<ComicInfo><Series>Batman</Series><Number>1</Number><Year>2025</Year><Publisher>DC Comics</Publisher></ComicInfo>",
    })
    result = inspect_cbz(stream, "Batman 001.cbz")
    assert result["filename"] == "Batman 001.cbz"
    assert result["archive_type"] == "cbz"
    assert result["page_count"] == 2
    assert result["cover_entry"] == "pages/2.jpg"
    assert result["pages"] == ["pages/2.jpg", "pages/10.jpg"]
    assert result["metadata_source"] == "ComicInfo.xml"
    assert result["metadata"]["series"] == "Batman"
    assert result["metadata"]["issue_number"] == "1"
    assert result["metadata"]["year"] == "2025"


def test_inspects_cbz_without_comicinfo() -> None:
    result = inspect_cbz(make_cbz({"001.png": b"page"}))
    assert result["valid"] is True
    assert result["page_count"] == 1
    assert result["metadata_source"] == "Filename"
    assert result["metadata"] == {
        "series": "uploaded",
        "pages": [{
            "image": 0, "type": "FrontCover", "double_page": False,
            "image_size": 0, "image_width": -1, "image_height": -1,
        }],
    }


def test_infers_metadata_from_filename_when_comicinfo_is_absent() -> None:
    result = inspect_cbz(
        make_cbz({"001.png": b"page"}),
        "Absolute Batman - Beyond Ark M 001 (2027) (Digital) (Shan-Empire).cbz",
    )
    assert result["metadata_source"] == "Filename"
    assert result["metadata_schema_valid"] is None
    assert result["metadata"] == {
        "year": "2027",
        "format": "Digital",
        "issue_number": "1",
        "title": "Beyond Ark M",
        "series": "Absolute Batman",
        "scan_information": "Shan-Empire",
        "pages": [{
            "image": 0, "type": "FrontCover", "double_page": False,
            "image_size": 0, "image_width": -1, "image_height": -1,
        }],
    }
    assert set(result["filename_derived_fields"]) == {
        "year", "format", "issue_number", "title", "series", "scan_information",
    }


@pytest.mark.parametrize(
    ("filename", "expected_issue"),
    [
        ("Batman 001.cbz", "1"),
        ("Batman #0007 (2025).cbz", "7"),
        ("Batman 000A.cbz", "0A"),
        ("Batman 000.1.cbz", "0.1"),
        ("Batman #-001.cbz", "-1"),
    ],
)
def test_strips_leading_zeroes_from_filename_issue_defaults(filename: str, expected_issue: str) -> None:
    result = inspect_cbz(make_cbz({"001.png": b"page"}), filename)
    assert result["metadata"]["issue_number"] == expected_issue


def test_filename_fills_missing_comicinfo_fields_without_overwriting_existing_values() -> None:
    xml = b"<ComicInfo><Series>Canonical Batman</Series><Number>99</Number><Year>2020</Year><Title></Title></ComicInfo>"
    result = inspect_cbz(
        make_cbz({"001.png": b"page", "ComicInfo.xml": xml}),
        "Batman - The Long Halloween #001 (2025).cbz",
    )

    assert result["metadata_source"] == "ComicInfo.xml"
    assert result["metadata"]["series"] == "Canonical Batman"
    assert result["metadata"]["issue_number"] == "99"
    assert result["metadata"]["year"] == "2020"
    assert result["metadata"]["title"] == "The Long Halloween"
    assert result["filename_derived_fields"] == ["title"]


def test_reports_filename_fields_filled_into_existing_comicinfo() -> None:
    result = inspect_cbz(
        make_cbz({"ComicInfo.xml": b"<ComicInfo><Publisher>DC Comics</Publisher></ComicInfo>"}),
        "Batman #001 (2025).cbz",
    )

    assert result["metadata_source"] == "ComicInfo.xml"
    assert result["metadata"]["series"] == "Batman"
    assert result["metadata"]["issue_number"] == "1"
    assert result["metadata"]["year"] == "2025"
    assert set(result["filename_derived_fields"]) == {"series", "issue_number", "year"}


def test_rejects_invalid_zip() -> None:
    with pytest.raises(ArchiveInspectionError, match="Unable to read CBZ"):
        inspect_cbz(BytesIO(b"not a zip file"))


def test_rejects_multiple_comicinfo_files() -> None:
    stream = make_cbz({"ComicInfo.xml": b"<ComicInfo />", "nested/ComicInfo.xml": b"<ComicInfo />"})
    with pytest.raises(ArchiveInspectionError, match="multiple ComicInfo"):
        inspect_cbz(stream)


def test_rejects_dtd_in_comicinfo() -> None:
    stream = make_cbz({
        "page.jpg": b"page",
        "ComicInfo.xml": b'<!DOCTYPE ComicInfo [<!ENTITY x "bad">]><ComicInfo />',
    })
    with pytest.raises(ArchiveInspectionError, match="DTD or entity"):
        inspect_cbz(stream)


def test_natural_sort_handles_numeric_and_text_filenames() -> None:
    stream = make_cbz({
        "pages/2.jpg": b"page two",
        "pages/cover.jpg": b"cover",
        "pages/10.jpg": b"page ten",
    })
    result = inspect_cbz(stream)
    assert result["pages"] == ["pages/2.jpg", "pages/10.jpg", "pages/cover.jpg"]


def test_rejects_utf16_dtd_in_comicinfo() -> None:
    xml = '<?xml version="1.0" encoding="UTF-16"?>\\n<!DOCTYPE ComicInfo [<!ENTITY x "bad">]><ComicInfo />'
    stream = make_cbz({"page.jpg": b"page", "ComicInfo.xml": xml.encode("utf-16")})
    with pytest.raises(ArchiveInspectionError, match="not valid XML"):
        inspect_cbz(stream)


def test_rejects_path_traversal_member() -> None:
    stream = make_cbz({"../outside.jpg": b"not extracted"})
    with pytest.raises(ArchiveInspectionError, match="path traversal"):
        inspect_cbz(stream)


def test_rejects_suspicious_compression_ratio() -> None:
    stream = make_cbz({"bomb.bin": b"A" * 2_000_000})
    with pytest.raises(ArchiveInspectionError, match="compression ratio"):
        inspect_cbz(stream)


class FakeRarInfo:
    def __init__(self, filename: str, data: bytes, password: bool = False):
        self.filename = filename
        self.file_size = len(data)
        self.password = password
        self.compress_size = len(data)

    def is_dir(self) -> bool:
        return False

    def needs_password(self) -> bool:
        return self.password


class FakeRarFile:
    entries: list[FakeRarInfo] = []
    contents: dict[str, bytes] = {}

    def __init__(self, file_obj, mode="r", errors="stop"):
        assert mode == "r"
        assert errors == "strict"
        self.file_obj = file_obj

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def infolist(self):
        return self.entries

    def open(self, info, mode="r"):
        assert mode == "r"
        return BytesIO(self.contents[info.filename])


def test_inspects_cbr_pages_and_comicinfo(monkeypatch) -> None:
    xml = b"<ComicInfo><Series>Batman</Series><Number>1</Number><Year>2025</Year></ComicInfo>"
    FakeRarFile.entries = [
        FakeRarInfo("pages/10.jpg", b"ten"),
        FakeRarInfo("pages/2.jpg", b"two"),
        FakeRarInfo("ComicInfo.xml", xml),
    ]
    FakeRarFile.contents = {
        "pages/10.jpg": b"ten",
        "pages/2.jpg": b"two",
        "ComicInfo.xml": xml,
    }
    monkeypatch.setattr(archive_inspector.rarfile, "RarFile", FakeRarFile)
    result = inspect_cbr(BytesIO(b"mock RAR"), "Batman 001.cbr")
    assert result["archive_type"] == "cbr"
    assert result["filename"] == "Batman 001.cbr"
    assert result["page_count"] == 2
    assert result["cover_entry"] == "pages/2.jpg"
    assert result["metadata"]["series"] == "Batman"
    assert result["metadata"]["year"] == "2025"
    assert result["metadata"]["pages"] == [
        {"image": 0, "type": "FrontCover", "double_page": False,
         "image_size": 0, "image_width": -1, "image_height": -1},
        {"image": 1, "type": "Story", "double_page": False,
         "image_size": 0, "image_width": -1, "image_height": -1},
    ]


def test_rejects_password_protected_cbr_comicinfo(monkeypatch) -> None:
    info = FakeRarInfo("ComicInfo.xml", b"<ComicInfo />", password=True)
    FakeRarFile.entries = [info]
    FakeRarFile.contents = {"ComicInfo.xml": b"<ComicInfo />"}
    monkeypatch.setattr(archive_inspector.rarfile, "RarFile", FakeRarFile)
    with pytest.raises(ArchiveInspectionError, match="password-protected"):
        inspect_cbr(BytesIO(b"mock RAR"))


def test_rejects_invalid_cbr() -> None:
    with pytest.raises(ArchiveInspectionError, match="Unable to read CBR"):
        inspect_cbr(BytesIO(b"not a RAR archive"))


def make_test_image(color: str = "red") -> bytes:
    image = Image.new("RGB", (900, 1400), color=color)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_extracts_bounded_jpeg_cover_preview_from_cbz() -> None:
    stream = make_cbz({"pages/001.png": make_test_image(), "pages/cover.png": make_test_image("blue")})
    preview = extract_cover_preview(stream, "sample.cbz")
    with Image.open(BytesIO(preview)) as image:
        assert image.format == "JPEG"
        assert image.width == 329
        assert image.height == 512


def test_cover_preview_falls_back_to_first_natural_page() -> None:
    stream = make_cbz({"pages/10.png": make_test_image(), "pages/2.png": make_test_image("blue")})
    preview = extract_cover_preview(stream, "sample.cbz")
    with Image.open(BytesIO(preview)) as image:
        assert image.format == "JPEG"


def test_cover_preview_can_inspect_second_and_third_pages() -> None:
    stream = make_cbz({
        "pages/10.png": make_test_image("green"),
        "pages/2.png": make_test_image("blue"),
        "pages/cover.png": make_test_image("red"),
    })
    first = extract_cover_preview(stream, "sample.cbz", page_index=0)
    second = extract_cover_preview(stream, "sample.cbz", page_index=1)
    third = extract_cover_preview(stream, "sample.cbz", page_index=2)
    with Image.open(BytesIO(first)) as image:
        assert image.format == "JPEG"
        assert image.getpixel((10, 10))[0] > image.getpixel((10, 10))[2]
    with Image.open(BytesIO(second)) as image:
        assert image.format == "JPEG"
        assert image.getpixel((10, 10))[2] > image.getpixel((10, 10))[0]
    with Image.open(BytesIO(third)) as image:
        assert image.format == "JPEG"


def test_cover_preview_rejects_page_index_beyond_supported_limit() -> None:
    with pytest.raises(ArchiveInspectionError, match="first eight"):
        extract_cover_preview(make_cbz({"001.png": make_test_image()}), "sample.cbz", page_index=8)


def test_cover_preview_rejects_archive_without_images() -> None:
    stream = make_cbz({"ComicInfo.xml": b"<ComicInfo />"})
    with pytest.raises(ArchiveInspectionError, match="does not contain a cover"):
        extract_cover_preview(stream, "sample.cbz")



def test_inspection_builds_default_page_records_without_reading_image_payloads() -> None:
    result = inspect_cbz(make_cbz({
        "pages/10.jpg": b"not decoded",
        "pages/2.jpg": b"also not decoded",
        "pages/1.jpg": b"still not decoded",
    }))

    assert result["pages"] == ["pages/1.jpg", "pages/2.jpg", "pages/10.jpg"]
    assert result["metadata"]["pages"] == [
        {"image": 0, "type": "FrontCover", "double_page": False,
         "image_size": 0, "image_width": -1, "image_height": -1},
        {"image": 1, "type": "Story", "double_page": False,
         "image_size": 0, "image_width": -1, "image_height": -1},
        {"image": 2, "type": "Story", "double_page": False,
         "image_size": 0, "image_width": -1, "image_height": -1},
    ]


def test_inspection_fills_missing_page_records_and_preserves_existing_order() -> None:
    xml = b"""<ComicInfo><Pages>
      <Page Image="2" Type="FrontCover" Bookmark="Opening"/>
      <Page Image="0" Type="Story" DoublePage="true"/>
    </Pages></ComicInfo>"""
    result = inspect_cbz(make_cbz({
        "pages/1.jpg": b"one",
        "pages/2.jpg": b"two",
        "pages/3.jpg": b"three",
        "ComicInfo.xml": xml,
    }))

    pages = result["metadata"]["pages"]
    assert [page["image"] for page in pages] == [2, 0, 3]
    assert pages[0]["type"] == "FrontCover"
    assert pages[0]["bookmark"] == "Opening"
    assert pages[1]["type"] == "Story"
    assert pages[1]["double_page"] is True
    assert pages[2]["double_page"] is False


def test_inspection_assigns_front_cover_only_when_existing_list_has_none() -> None:
    xml = b"""<ComicInfo><Pages>
      <Page Image="1" Type="Story"/>
    </Pages></ComicInfo>"""
    result = inspect_cbz(make_cbz({
        "pages/1.jpg": b"one",
        "pages/2.jpg": b"two",
        "ComicInfo.xml": xml,
    }))

    pages = result["metadata"]["pages"]
    assert [page["image"] for page in pages] == [1, 2]
    assert pages[0]["type"] == "FrontCover"
    assert pages[1]["type"] == "Story"


def test_inspector_exposes_structured_comicinfo_pages_and_full_fields() -> None:
    xml = b"""<ComicInfo>
      <Title>Batman Collection</Title><AlternateSeries>Batman</AlternateSeries>
      <AlternateNumber>2-7</AlternateNumber><Imprint>DC Black Label</Imprint>
      <BlackAndWhite>No</BlackAndWhite><Manga>No</Manga>
      <ScanInformation>Example scan group</ScanInformation>
      <Pages><Page Image="0" Type="FrontCover"/><Page Image="1" Type="Story" DoublePage="true"/></Pages>
    </ComicInfo>"""
    result = inspect_cbz(make_cbz({"001.jpg": b"page", "ComicInfo.xml": xml}))
    metadata = result["metadata"]
    assert metadata["alternate_series"] == "Batman"
    assert metadata["alternate_number"] == "2-7"
    assert metadata["imprint"] == "DC Black Label"
    assert metadata["black_and_white"] == "No"
    assert metadata["scan_information"] == "Example scan group"
    assert metadata["pages"] == [
        {
            "image": 0, "type": "FrontCover", "double_page": False,
            "image_size": 0, "image_width": -1, "image_height": -1,
        },
        {
            "image": 1, "type": "Story", "double_page": True,
            "image_size": 0, "image_width": -1, "image_height": -1,
        },
    ]


def test_reports_comicinfo_schema_compatibility() -> None:
    valid_xml = b"<ComicInfo><Series>Batman</Series><Number>1</Number></ComicInfo>"
    result = inspect_cbz(make_cbz({"ComicInfo.xml": valid_xml}))
    assert result["metadata_source"] == "ComicInfo.xml"
    assert result["metadata_schema_valid"] is True


def test_reports_comicinfo_that_does_not_match_schema() -> None:
    invalid_xml = b"<ComicInfo><AgeRating>12+</AgeRating></ComicInfo>"
    result = inspect_cbz(make_cbz({"ComicInfo.xml": invalid_xml}))
    assert result["metadata_source"] == "ComicInfo.xml"
    assert result["metadata_schema_valid"] is False


def test_schema_status_is_unknown_when_comicinfo_is_absent() -> None:
    result = inspect_cbz(make_cbz({"001.jpg": b"page"}))
    assert result["metadata_source"] == "Filename"
    assert result["metadata_schema_valid"] is None
    assert result["metadata"] == {
        "series": "uploaded",
        "pages": [{
            "image": 0, "type": "FrontCover", "double_page": False,
            "image_size": 0, "image_width": -1, "image_height": -1,
        }],
    }



def test_comicinfo_front_cover_designation_overrides_filename_order() -> None:
    front = make_test_image("blue")
    back = make_test_image("red")
    xml = b"""<ComicInfo><Pages>
      <Page Image="0" Type="BackCover"/>
      <Page Image="1" Type="FrontCover"/>
    </Pages></ComicInfo>"""
    stream = make_cbz({
        "pages/1.jpg": back,
        "pages/2.jpg": front,
        "ComicInfo.xml": xml,
    })

    result = inspect_cbz(stream, "sample.cbz")
    preview = extract_cover_preview(stream, "sample.cbz")

    assert result["cover_entry"] == "pages/2.jpg"
    with Image.open(BytesIO(preview)) as image:
        red, green, blue = image.getpixel((10, 10))
        assert blue > red


def test_front_cover_uses_archive_record_position_not_display_index() -> None:
    first = make_test_image("blue")
    second = make_test_image("red")
    xml = b"""<ComicInfo><Pages>
      <Page Image="1" Type="FrontCover"/>
      <Page Image="0" Type="Story"/>
    </Pages></ComicInfo>"""
    stream = make_cbz({
        "pages/1.jpg": first,
        "pages/2.jpg": second,
        "ComicInfo.xml": xml,
    })

    result = inspect_cbz(stream, "sample.cbz")
    archive_index, preview = extract_cover_preview(
        stream, "sample.cbz", with_page_index=True,
    )

    assert result["cover_entry"] == "pages/1.jpg"
    assert archive_index == 0
    with Image.open(BytesIO(preview)) as image:
        red, green, blue = image.getpixel((10, 10))
        assert blue > red


def test_cover_preview_reports_original_archive_page_index() -> None:
    back = make_test_image("red")
    front = make_test_image("blue")
    xml = b"""<ComicInfo><Pages>
      <Page Image="0" Type="BackCover"/>
      <Page Image="1" Type="FrontCover"/>
    </Pages></ComicInfo>"""
    stream = make_cbz({
        "pages/1.jpg": back,
        "pages/2.jpg": front,
        "ComicInfo.xml": xml,
    })

    page_index, preview = extract_cover_preview(
        stream, "sample.cbz", with_page_index=True,
    )

    assert page_index == 1
    with Image.open(BytesIO(preview)) as image:
        red, green, blue = image.getpixel((10, 10))
        assert blue > red



def test_cover_hashing_can_read_original_archive_image_bytes() -> None:
    original = make_test_image("blue")
    stream = make_cbz({"pages/001.png": original})

    extracted = extract_cover_image_bytes(stream, "sample.cbz")

    assert extracted == original


def test_extracts_higher_resolution_bounded_jpeg_for_cover_lightbox() -> None:
    stream = make_cbz({"pages/001.png": make_test_image()})
    cover = archive_inspector.extract_cover_lightbox(stream, "sample.cbz")
    with Image.open(BytesIO(cover)) as image:
        assert image.format == "JPEG"
        assert image.width == 900
        assert image.height == 1400


def test_cover_lightbox_respects_2400_pixel_bound() -> None:
    image = Image.new("RGB", (3000, 4000), color="purple")
    output = BytesIO()
    image.save(output, format="PNG")
    stream = make_cbz({"pages/001.png": output.getvalue()})
    cover = archive_inspector.extract_cover_lightbox(stream, "sample.cbz")
    with Image.open(BytesIO(cover)) as result:
        assert result.width == 1800
        assert result.height == 2400



@pytest.mark.parametrize("member_separator", ["/", "\\"])
def test_inspects_comicinfo_and_pages_with_windows_or_posix_member_paths(member_separator: str) -> None:
    comicinfo_name = member_separator.join(["metadata", "ComicInfo.xml"])
    page_name = member_separator.join(["pages", "001.jpg"])
    result = inspect_cbz(
        make_cbz({
            page_name: b"page",
            comicinfo_name: b"<ComicInfo><Series>Batman</Series><Number>1</Number></ComicInfo>",
        }),
        "Batman 001.cbz",
    )

    assert result["metadata_source"] == "ComicInfo.xml"
    assert result["metadata"]["series"] == "Batman"
    assert result["pages"] == [page_name]
    assert result["cover_entry"] == page_name


def test_rejects_duplicate_comicinfo_paths_with_mixed_separators() -> None:
    stream = make_cbz({
        "metadata/ComicInfo.xml": b"<ComicInfo />",
        "metadata\\ComicInfo.xml": b"<ComicInfo />",
    })

    with pytest.raises(ArchiveInspectionError, match="multiple ComicInfo"):
        inspect_cbz(stream)



def test_inspects_cbr_with_windows_style_member_paths(monkeypatch) -> None:
    xml = b"<ComicInfo><Series>Batman</Series><Number>1</Number></ComicInfo>"
    FakeRarFile.entries = [
        FakeRarInfo("pages\\001.jpg", b"page"),
        FakeRarInfo("metadata\\ComicInfo.xml", xml),
    ]
    FakeRarFile.contents = {
        "pages\\001.jpg": b"page",
        "metadata\\ComicInfo.xml": xml,
    }
    monkeypatch.setattr(archive_inspector.rarfile, "RarFile", FakeRarFile)

    result = inspect_cbr(BytesIO(b"mock RAR"), "Batman 001.cbr")

    assert result["metadata_source"] == "ComicInfo.xml"
    assert result["metadata"]["series"] == "Batman"
    assert result["pages"] == ["pages\\001.jpg"]
    assert result["cover_entry"] == "pages\\001.jpg"



def test_extract_page_preview_uses_archive_order_and_requested_bounds() -> None:
    first = BytesIO()
    Image.new("RGB", (1200, 1800), "red").save(first, format="JPEG")
    second = BytesIO()
    Image.new("RGB", (1800, 1200), "blue").save(second, format="JPEG")
    archive = make_cbz({"pages/10.jpg": second.getvalue(), "pages/2.jpg": first.getvalue()})

    thumbnail = Image.open(BytesIO(extract_page_preview(archive, "Batman.cbz", 0)))
    assert thumbnail.size == (147, 220)

    lightbox = Image.open(BytesIO(extract_page_preview(archive, "Batman.cbz", 1, lightbox=True)))
    assert lightbox.size == (900, 600)


def test_extract_page_preview_rejects_missing_archive_index() -> None:
    archive = make_cbz({"001.jpg": b"not an image"})
    with pytest.raises(ArchiveInspectionError, match="does not contain that page image"):
        extract_page_preview(archive, "Batman.cbz", 1)


def test_extract_page_preview_reads_selected_cbr_image_in_natural_order(monkeypatch) -> None:
    first = make_test_image()
    second = make_test_image("blue")
    FakeRarFile.entries = [
        FakeRarInfo("pages/10.jpg", second),
        FakeRarInfo("pages/2.jpg", first),
    ]
    FakeRarFile.contents = {
        "pages/10.jpg": second,
        "pages/2.jpg": first,
    }
    monkeypatch.setattr(archive_inspector.rarfile, "RarFile", FakeRarFile)

    preview = extract_page_preview(BytesIO(b"mock RAR"), "Batman.cbr", 0)
    with Image.open(BytesIO(preview)) as image:
        assert image.size == (141, 220)
        assert image.format == "JPEG"



def test_detect_double_page_candidates_uses_natural_order_and_records_page_dimensions() -> None:
    portrait = make_test_image()
    landscape_buffer = BytesIO()
    Image.new("RGB", (1800, 1200), "blue").save(landscape_buffer, format="JPEG")
    landscape = landscape_buffer.getvalue()
    square_buffer = BytesIO()
    Image.new("RGB", (1200, 1200), "green").save(square_buffer, format="JPEG")
    square = square_buffer.getvalue()
    archive = make_cbz({
        "pages/10.jpg": landscape,
        "pages/2.jpg": portrait,
        "pages/3.jpg": square,
        "pages/4.jpg": b"not an image",
    })

    result = inspect_double_page_candidates(archive, "Batman.cbz")

    assert result["scanned_count"] == 3
    assert result["skipped_count"] == 1
    assert result["pages"] == [
        {
            "archive_index": 0,
            "image_size": len(portrait),
            "image_width": 900,
            "image_height": 1400,
            "double_page": False,
        },
        {
            "archive_index": 1,
            "image_size": len(square),
            "image_width": 1200,
            "image_height": 1200,
            "double_page": True,
        },
        {
            "archive_index": 3,
            "image_size": len(landscape),
            "image_width": 1800,
            "image_height": 1200,
            "double_page": True,
        },
    ]


def test_detect_double_page_candidates_reads_cbr_in_natural_order(monkeypatch) -> None:
    portrait = make_test_image()
    landscape_buffer = BytesIO()
    Image.new("RGB", (1600, 1000), "green").save(landscape_buffer, format="JPEG")
    landscape = landscape_buffer.getvalue()
    FakeRarFile.entries = [
        FakeRarInfo("pages/10.jpg", landscape),
        FakeRarInfo("pages/2.jpg", portrait),
    ]
    FakeRarFile.contents = {
        "pages/10.jpg": landscape,
        "pages/2.jpg": portrait,
    }
    monkeypatch.setattr(archive_inspector.rarfile, "RarFile", FakeRarFile)

    result = inspect_double_page_candidates(BytesIO(b"mock RAR"), "Batman.cbr")

    assert result["scanned_count"] == 2
    assert result["skipped_count"] == 0
    assert [page["archive_index"] for page in result["pages"]] == [0, 1]
    assert [page["double_page"] for page in result["pages"]] == [False, True]
    assert result["pages"][1]["image_width"] == 1600
    assert result["pages"][1]["image_height"] == 1000
