from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from comicsmith.services.cbz_writer import CBZWriteError, stage_cbz_metadata_update


def make_cbz(path: Path, *, with_metadata: bool = True) -> None:
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.comment = b"comic archive comment"
        archive.writestr("001.jpg", b"page one bytes")
        archive.writestr("002.jpg", b"page two bytes")
        if with_metadata:
            archive.writestr(
                "ComicInfo.xml",
                b'<ComicInfo custom="keep"><Series>Old Series</Series><Number>1</Number><CustomField>retain</CustomField><GTIN>123</GTIN></ComicInfo>',
            )


def test_stages_cbz_metadata_update_without_changing_source(tmp_path: Path) -> None:
    source = tmp_path / "comic.cbz"
    staged = tmp_path / "staged.cbz"
    make_cbz(source)
    original_bytes = source.read_bytes()

    result = stage_cbz_metadata_update(
        source,
        staged,
        {"series": "New Series", "issue_number": "2", "title": "New Title"},
    )

    assert result == staged
    assert source.read_bytes() == original_bytes
    with ZipFile(staged, "r") as archive:
        assert archive.comment == b"comic archive comment"
        assert archive.read("001.jpg") == b"page one bytes"
        assert archive.read("002.jpg") == b"page two bytes"
        xml = archive.read("ComicInfo.xml")
    assert b'custom="keep"' not in xml
    assert b"<Series>New Series</Series>" in xml
    assert b"<Number>2</Number>" in xml
    assert b"<CustomField>retain</CustomField>" not in xml
    assert b"<GTIN>123</GTIN>" not in xml
    assert b"<Title>New Title</Title>" in xml


def test_adds_comicinfo_when_missing(tmp_path: Path) -> None:
    source = tmp_path / "without-info.cbz"
    staged = tmp_path / "staged.cbz"
    make_cbz(source, with_metadata=False)

    stage_cbz_metadata_update(source, staged, {"series": "Batman", "issue_number": "1"})

    with ZipFile(staged, "r") as archive:
        assert b"<Series>Batman</Series>" in archive.read("ComicInfo.xml")


def test_refuses_to_overwrite_existing_staged_path(tmp_path: Path) -> None:
    source = tmp_path / "comic.cbz"
    staged = tmp_path / "staged.cbz"
    make_cbz(source)
    staged.write_bytes(b"existing")

    with pytest.raises(CBZWriteError, match="already exists"):
        stage_cbz_metadata_update(source, staged, {"title": "Updated"})
    assert staged.read_bytes() == b"existing"


def test_refuses_cbr_writes(tmp_path: Path) -> None:
    source = tmp_path / "comic.cbr"
    source.write_bytes(b"not written")
    staged = tmp_path / "staged.cbr"

    with pytest.raises(CBZWriteError, match="CBZ files only"):
        stage_cbz_metadata_update(source, staged, {"title": "Updated"})
