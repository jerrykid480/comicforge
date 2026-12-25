from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from archive_manager.services import cbz_writer, metadata_save
from archive_manager.services.cbz_writer import CBZWriteError, stage_cbz_without_comicinfo, stage_cbr_without_comicinfo


def make_cbz(path: Path) -> None:
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.comment = b"preserve this comment"
        archive.writestr("001.jpg", b"page one")
        archive.writestr("002.jpg", b"page two")
        archive.writestr("ComicInfo.xml", b"<ComicInfo><Series>Batman</Series></ComicInfo>")
        archive.writestr("metadata/ComicInfo.xml", b"<ComicInfo><Series>Duplicate</Series></ComicInfo>")
        archive.writestr("readme.txt", b"preserve this file")


def test_stage_cbz_without_comicinfo_removes_all_metadata_and_preserves_other_files(tmp_path: Path) -> None:
    source = tmp_path / "comic.cbz"
    staged = tmp_path / "staged.cbz"
    make_cbz(source)
    original = source.read_bytes()

    stage_cbz_without_comicinfo(source, staged)

    assert source.read_bytes() == original
    with ZipFile(staged) as archive:
        assert archive.comment == b"preserve this comment"
        assert archive.namelist() == ["001.jpg", "002.jpg", "readme.txt"]
        assert archive.read("001.jpg") == b"page one"
        assert archive.read("002.jpg") == b"page two"
        assert archive.read("readme.txt") == b"preserve this file"
        assert archive.testzip() is None


def test_stage_cbz_without_comicinfo_rejects_archive_without_tags(tmp_path: Path) -> None:
    source = tmp_path / "comic.cbz"
    staged = tmp_path / "staged.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page")

    with pytest.raises(CBZWriteError, match="does not contain ComicInfo.xml"):
        stage_cbz_without_comicinfo(source, staged)

    assert source.exists()
    assert not staged.exists()


class FakeRarInfo:
    def __init__(self, filename: str, data: bytes):
        self.filename = filename
        self.data = data
        self.file_size = len(data)
        self.compress_size = max(1, len(data))
        self.date_time = (2020, 1, 2, 3, 4, 6)

    def is_dir(self) -> bool:
        return False

    def needs_password(self) -> bool:
        return False


class FakeRarFile:
    entries: list[FakeRarInfo] = []

    def __init__(self, *_args, **_kwargs):
        self._entries = self.entries

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def infolist(self):
        return self._entries

    def open(self, info, mode="r"):
        return BytesIO(info.data)


def test_stage_cbr_without_comicinfo_preserves_pages_and_omits_xml(tmp_path: Path, monkeypatch) -> None:
    import rarfile

    source = tmp_path / "comic.cbr"
    staged = tmp_path / "staged.cbz"
    source.write_bytes(b"fake rar archive")
    FakeRarFile.entries = [
        FakeRarInfo("001.jpg", b"page one"),
        FakeRarInfo("002.jpg", b"page two"),
        FakeRarInfo("ComicInfo.xml", b"<ComicInfo><Series>Batman</Series></ComicInfo>"),
    ]
    monkeypatch.setattr(rarfile, "RarFile", FakeRarFile)
    monkeypatch.setattr(cbz_writer, "inspect_cbr", lambda *_args: {
        "metadata_source": "ComicInfo.xml",
        "page_count": 2,
        "pages": ["001.jpg", "002.jpg"],
    })

    stage_cbr_without_comicinfo(source, staged)

    with ZipFile(staged) as archive:
        assert archive.namelist() == ["001.jpg", "002.jpg"]
        assert archive.read("001.jpg") == b"page one"
        assert archive.read("002.jpg") == b"page two"
        assert archive.testzip() is None
    assert source.read_bytes() == b"fake rar archive"


def test_delete_comicinfo_updates_cbz_in_place_and_returns_inspection(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "comic.cbz"
    make_cbz(source)
    monkeypatch.setattr(metadata_save, "safe_mapped_path", lambda _relative: source)
    monkeypatch.setattr(metadata_save, "configured_root", lambda: tmp_path)

    progress: list[tuple[int, int]] = []
    result = metadata_save.delete_comicinfo(
        "comic.cbz",
        progress_callback=lambda completed, total: progress.append((completed, total)),
    )

    assert progress
    assert progress[-1][0] == progress[-1][1]
    assert result["ok"] is True
    assert result["path"] == "comic.cbz"
    assert result["xml_action"] == "deleted"
    assert result["write_method"] == "CBZ copy-and-patch"
    assert result["write_priority"] == "Preferred"
    assert result["write_priority"] == "Preferred"
    assert result["converted_from_cbr"] is False
    assert result["inspection"]["metadata_source"] != "ComicInfo.xml"
    with ZipFile(source) as archive:
        assert "ComicInfo.xml" not in archive.namelist()
        assert "metadata/ComicInfo.xml" not in archive.namelist()
        assert archive.read("001.jpg") == b"page one"
        assert archive.read("readme.txt") == b"preserve this file"


def test_delete_comicinfo_does_not_overwrite_existing_cbz_for_cbr(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "comic.cbr"
    destination = tmp_path / "comic.cbz"
    source.write_bytes(b"original cbr")
    destination.write_bytes(b"existing cbz")
    monkeypatch.setattr(metadata_save, "safe_mapped_path", lambda _relative: source)

    from fastapi import HTTPException

    with pytest.raises(HTTPException) as error:
        metadata_save.delete_comicinfo("comic.cbr")

    assert error.value.status_code == 409
    assert source.read_bytes() == b"original cbr"
    assert destination.read_bytes() == b"existing cbz"



def test_delete_comicinfo_reports_direct_cbr_conversion_method(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "comic.cbr"
    source.write_bytes(b"original cbr")
    monkeypatch.setattr(metadata_save, "safe_mapped_path", lambda _relative: source)
    monkeypatch.setattr(metadata_save, "configured_root", lambda: tmp_path)

    def stage_without_xml(_source: Path, staged: Path, progress_callback=None) -> Path:
        with ZipFile(staged, "w", ZIP_DEFLATED) as archive:
            archive.writestr("001.jpg", b"page bytes")
        return staged

    monkeypatch.setattr(metadata_save, "stage_cbr_without_comicinfo", stage_without_xml)

    result = metadata_save.delete_comicinfo("comic.cbr")

    assert result["xml_action"] == "deleted"
    assert result["write_method"] == "CBR → CBZ (7-Zip direct)"
    assert result["write_priority"] == "Preferred"
    assert result["write_priority"] == "Preferred"
    assert result["path"] == "comic.cbz"
    assert not source.exists()
    assert (tmp_path / "comic.cbz").is_file()
