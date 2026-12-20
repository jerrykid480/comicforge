from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from comicsmith.services.archive_inspector import (
    ArchiveInspectionError,
    inspect_cbz,
)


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
        "ComicInfo.xml": (
            b"<ComicInfo><Series>Batman</Series><Number>1</Number>"
            b"<Year>2025</Year><Publisher>DC Comics</Publisher></ComicInfo>"
        ),
    })

    result = inspect_cbz(stream, "Batman 001.cbz")

    assert result["filename"] == "Batman 001.cbz"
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
    assert result["metadata"] is None


def test_rejects_invalid_zip() -> None:
    with pytest.raises(ArchiveInspectionError, match="Unable to read CBZ"):
        inspect_cbz(BytesIO(b"not a zip file"))


def test_rejects_multiple_comicinfo_files() -> None:
    stream = make_cbz({
        "ComicInfo.xml": b"<ComicInfo />",
        "nested/ComicInfo.xml": b"<ComicInfo />",
    })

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
    stream = make_cbz({
        "page.jpg": b"page",
        "ComicInfo.xml": xml.encode("utf-16"),
    })

    with pytest.raises(ArchiveInspectionError, match="not valid XML"):
        inspect_cbz(stream)
