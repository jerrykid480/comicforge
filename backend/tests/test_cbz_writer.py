from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from PIL import Image

import pytest

from archive_manager.services.cbz_writer import (
    CBZWriteError,
    stage_cbz_metadata_update,
    stage_cbr_as_cbz_metadata_update,
    stage_cbz_cover_replacement,
    validate_cbz_integrity,
)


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


def test_metadata_save_ignores_duplicate_legacy_xml_fields_and_uses_editor_values(tmp_path: Path) -> None:
    source = tmp_path / "legacy-duplicates.cbz"
    staged = tmp_path / "staged.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page")
        archive.writestr(
            "ComicInfo.xml",
            b"<ComicInfo><Writer>Old</Writer><writer>Older casing</writer><Series>Old Series</Series></ComicInfo>",
        )

    stage_cbz_metadata_update(
        source, staged,
        {"series": "Current Series", "writer": "", "title": "New Issue"},
    )

    with ZipFile(staged, "r") as archive:
        xml = archive.read("ComicInfo.xml")
    assert b"<Series>Current Series</Series>" in xml
    assert b"<Title>New Issue</Title>" in xml
    assert b"<Writer>" not in xml
    assert b"Old Series" not in xml
    assert b"Older casing" not in xml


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


def test_converts_cbr_to_cbz_without_changing_page_bytes(tmp_path: Path, monkeypatch) -> None:
    import rarfile

    source = tmp_path / "Batman 001.cbr"
    source.write_bytes(b"fake rar source")
    staged = tmp_path / "staged.cbz"
    pages = [
        FakeRarInfo("001.jpg", b"original page one bytes"),
        FakeRarInfo("002.jpg", b"original page two bytes"),
        FakeRarInfo("ComicInfo.xml", b"<ComicInfo><Series>Batman</Series><Number>1</Number></ComicInfo>"),
    ]
    FakeRarFile.entries = pages
    monkeypatch.setattr(rarfile, "RarFile", FakeRarFile)

    result = stage_cbr_as_cbz_metadata_update(
        source, staged, {"series": "Detective Comics", "issue_number": "2"},
    )

    assert result == staged
    assert source.read_bytes() == b"fake rar source"
    with ZipFile(staged, "r") as archive:
        assert archive.read("001.jpg") == b"original page one bytes"
        assert archive.read("002.jpg") == b"original page two bytes"
        assert archive.getinfo("001.jpg").compress_type == ZIP_STORED
        xml = archive.read("ComicInfo.xml")
    assert b"<Series>Detective Comics</Series>" in xml
    assert b"<Number>2</Number>" in xml


def test_cbr_conversion_rejects_unsafe_archive_paths(tmp_path: Path, monkeypatch) -> None:
    import rarfile

    source = tmp_path / "unsafe.cbr"
    source.write_bytes(b"fake rar source")
    FakeRarFile.entries = [FakeRarInfo("../escape.jpg", b"page")]
    monkeypatch.setattr(rarfile, "RarFile", FakeRarFile)

    with pytest.raises(CBZWriteError, match="Unable to convert CBR"):
        stage_cbr_as_cbz_metadata_update(source, tmp_path / "staged.cbz", {"title": "Updated"})

    assert source.exists()
    assert not (tmp_path / "staged.cbz").exists()


def test_validate_cbz_integrity_checks_every_member_and_page_order(tmp_path: Path) -> None:
    archive_path = tmp_path / "comic.cbz"
    make_cbz(archive_path)

    result = validate_cbz_integrity(archive_path, expected_pages=["001.jpg", "002.jpg"])

    assert result["valid"] is True
    assert result["page_count"] == 2


def test_validate_cbz_integrity_rejects_page_order_mismatch(tmp_path: Path) -> None:
    archive_path = tmp_path / "comic.cbz"
    make_cbz(archive_path)

    with pytest.raises(CBZWriteError, match="page names or reading order"):
        validate_cbz_integrity(archive_path, expected_pages=["002.jpg", "001.jpg"])


def test_validate_cbz_integrity_rejects_corrupted_archive(tmp_path: Path) -> None:
    archive_path = tmp_path / "comic.cbz"
    make_cbz(archive_path)
    damaged = bytearray(archive_path.read_bytes())
    damaged[len(damaged) // 2] ^= 0xFF
    archive_path.write_bytes(damaged)

    with pytest.raises(CBZWriteError, match="integrity validation failed|CRC validation"):
        validate_cbz_integrity(archive_path)


def test_repairs_duplicate_comicinfo_by_retaining_newest_entry(tmp_path: Path, monkeypatch) -> None:
    from datetime import datetime
    from zipfile import ZipInfo
    from archive_manager.services.cbz_writer import repair_cbz_multiple_comicinfo

    source = tmp_path / "duplicates.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page bytes")
        older = ZipInfo("ComicInfo.xml", date_time=(2020, 1, 1, 0, 0, 0))
        middle = ZipInfo("legacy/ComicInfo.xml", date_time=(2021, 3, 4, 5, 6, 8))
        newer = ZipInfo("nested/ComicInfo.xml", date_time=(2024, 5, 6, 7, 8, 10))
        archive.writestr(older, b"<ComicInfo><Series>Old Series</Series></ComicInfo>")
        archive.writestr(middle, b"<ComicInfo><Series>Middle Series</Series></ComicInfo>")
        archive.writestr(newer, b"<ComicInfo><Series>Newest Series</Series></ComicInfo>")

    def reject_crc_scan(self):
        raise AssertionError("duplicate metadata repair must not scan unchanged page CRCs")

    monkeypatch.setattr(ZipFile, "testzip", reject_crc_scan)
    result = repair_cbz_multiple_comicinfo(source)

    assert result["metadata"]["series"] == "Newest Series"
    assert result["comicinfo_repair"]["removed"] == ["ComicInfo.xml", "legacy/ComicInfo.xml"]
    assert result["comicinfo_repair"]["kept"] == "nested/ComicInfo.xml"
    assert result["comicinfo_repair"]["normalized_path"] == "ComicInfo.xml"
    with ZipFile(source, "r") as archive:
        assert [name for name in archive.namelist() if name.casefold().endswith("comicinfo.xml")] == ["ComicInfo.xml"]
        assert archive.read("ComicInfo.xml") == b"<ComicInfo><Series>Newest Series</Series></ComicInfo>"
        assert archive.read("001.jpg") == b"page bytes"


def test_duplicate_comicinfo_repair_does_not_replace_archive_if_newest_xml_is_invalid(tmp_path: Path) -> None:
    from zipfile import ZipInfo
    from archive_manager.services.cbz_writer import repair_cbz_multiple_comicinfo

    source = tmp_path / "invalid-newest.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page bytes")
        archive.writestr(ZipInfo("ComicInfo.xml", date_time=(2020, 1, 1, 0, 0, 0)), b"<ComicInfo><Series>Older</Series></ComicInfo>")
        archive.writestr(ZipInfo("nested/ComicInfo.xml", date_time=(2024, 1, 1, 0, 0, 0)), b"<not-comicinfo />")
    original = source.read_bytes()

    with pytest.raises(CBZWriteError, match="safely"):
        repair_cbz_multiple_comicinfo(source)

    assert source.read_bytes() == original



def test_stages_metadata_update_when_comicinfo_uses_windows_separators(tmp_path: Path) -> None:
    source = tmp_path / "windows-paths.cbz"
    staged = tmp_path / "staged.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("pages\\001.jpg", b"page bytes")
        archive.writestr(
            "metadata\\ComicInfo.xml",
            b"<ComicInfo><Series>Old Series</Series><Number>1</Number></ComicInfo>",
        )

    stage_cbz_metadata_update(source, staged, {"series": "Batman", "issue_number": "2"})

    with ZipFile(staged, "r") as archive:
        assert b"<Series>Batman</Series>" in archive.read("ComicInfo.xml")
        assert "metadata\\ComicInfo.xml" not in archive.namelist()
        assert archive.read("pages\\001.jpg") == b"page bytes"
    result = validate_cbz_integrity(staged)
    assert result["metadata_source"] == "ComicInfo.xml"
    assert result["metadata"]["series"] == "Batman"
    assert result["pages"] == ["pages\\001.jpg"]



def test_metadata_patch_preserves_page_records_and_appends_comicinfo(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "large.cbz"
    staged = tmp_path / "staged.cbz"
    page_payload = b"page-payload-" * 50000
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", page_payload)
        archive.writestr("ComicInfo.xml", b"<ComicInfo><Series>Old</Series></ComicInfo>")
        archive.writestr("002.jpg", b"second page")
    original_records = {
        info.filename: (info.CRC, info.file_size, info.compress_size)
        for info in ZipFile(source).infolist() if info.filename.endswith(".jpg")
    }

    def reject_crc_scan(self):
        raise AssertionError("metadata-only patch must not scan every page CRC")

    monkeypatch.setattr(ZipFile, "testzip", reject_crc_scan)
    stage_cbz_metadata_update(source, staged, {"series": "New Series"})

    with ZipFile(staged) as archive:
        infos = archive.infolist()
        assert infos[-1].filename == "ComicInfo.xml"
        assert archive.read("001.jpg") == page_payload
        assert archive.read("ComicInfo.xml").find(b"New Series") >= 0
        updated_records = {
            info.filename: (info.CRC, info.file_size, info.compress_size)
            for info in infos if info.filename.endswith(".jpg")
        }
    assert updated_records == original_records


def test_metadata_removal_patches_archive_without_crc_scan(tmp_path: Path, monkeypatch) -> None:
    from archive_manager.services.cbz_writer import stage_cbz_without_comicinfo

    source = tmp_path / "comic.cbz"
    staged = tmp_path / "without-info.cbz"
    make_cbz(source)

    def reject_crc_scan(self):
        raise AssertionError("metadata-only removal must not scan every page CRC")

    monkeypatch.setattr(ZipFile, "testzip", reject_crc_scan)
    stage_cbz_without_comicinfo(source, staged)

    with ZipFile(staged) as archive:
        assert "ComicInfo.xml" not in archive.namelist()
        assert archive.read("001.jpg") == b"page one bytes"
        assert archive.read("002.jpg") == b"page two bytes"


def test_cbr_conversion_prefers_bsdtar_and_sets_utf8_locale(tmp_path: Path, monkeypatch) -> None:
    import archive_manager.services.cbz_writer as writer_module

    source = tmp_path / "fast.cbr"
    source.write_bytes(b"fake rar source")
    staged = tmp_path / "fast.cbz"
    FakeRarFile.entries = [
        FakeRarInfo("pages/001.jpg", b"page one"),
        FakeRarInfo("pages/002.jpg", b"page two"),
        FakeRarInfo("ComicInfo.xml", b"<ComicInfo><Series>Old</Series></ComicInfo>"),
    ]
    monkeypatch.setattr("rarfile.RarFile", FakeRarFile)
    observed = {}
    conversion_methods: list[str] = []
    crc_scans = 0
    inspections = 0
    original_testzip = ZipFile.testzip
    original_inspect = writer_module.inspect_cbz

    def count_crc_scan(archive):
        nonlocal crc_scans
        crc_scans += 1
        return original_testzip(archive)

    def count_inspection(stream, filename):
        nonlocal inspections
        inspections += 1
        return original_inspect(stream, filename)

    monkeypatch.setattr(ZipFile, "testzip", count_crc_scan)
    monkeypatch.setattr(writer_module, "inspect_cbz", count_inspection)

    def fake_run(args, **kwargs):
        observed["args"] = args
        observed["env"] = kwargs["env"]
        with ZipFile(Path(args[2]), "w", ZIP_STORED) as archive:
            for entry in FakeRarFile.entries:
                archive.writestr(entry.filename, entry.data)

    monkeypatch.setattr(writer_module.subprocess, "run", fake_run)
    writer_module.stage_cbr_as_cbz_metadata_update(
        source,
        staged,
        {"series": "Updated Series"},
        conversion_method_callback=conversion_methods.append,
    )

    assert conversion_methods == ["CBR → CBZ (bsdtar)"]
    assert observed["args"][0] == "bsdtar"
    assert observed["args"][-1] == f"@{source.resolve()}"
    assert observed["env"]["LANG"] == "C.UTF-8"
    assert observed["env"]["LC_ALL"] == "C.UTF-8"
    assert crc_scans == 1
    assert inspections == 1
    with ZipFile(staged) as archive:
        assert archive.namelist()[-1] == "ComicInfo.xml"
        assert archive.read("pages/001.jpg") == b"page one"
        assert b"<Series>Updated Series</Series>" in archive.read("ComicInfo.xml")
        assert archive.getinfo("pages/001.jpg").compress_type == ZIP_STORED


def test_cbr_conversion_falls_back_to_rarfile_when_bsdtar_fails(tmp_path: Path, monkeypatch) -> None:
    import archive_manager.services.cbz_writer as writer_module

    source = tmp_path / "fallback.cbr"
    source.write_bytes(b"fake rar source")
    staged = tmp_path / "fallback.cbz"
    FakeRarFile.entries = [
        FakeRarInfo("001.jpg", b"page one"),
        FakeRarInfo("ComicInfo.xml", b"<ComicInfo><Series>Old</Series></ComicInfo>"),
    ]
    monkeypatch.setattr("rarfile.RarFile", FakeRarFile)
    crc_scans = 0
    inspections = 0
    original_testzip = ZipFile.testzip
    original_inspect = writer_module.inspect_cbz

    def count_crc_scan(archive):
        nonlocal crc_scans
        crc_scans += 1
        return original_testzip(archive)

    def count_inspection(stream, filename):
        nonlocal inspections
        inspections += 1
        return original_inspect(stream, filename)

    monkeypatch.setattr(ZipFile, "testzip", count_crc_scan)
    monkeypatch.setattr(writer_module, "inspect_cbz", count_inspection)
    monkeypatch.setattr(
        writer_module, "_run_bsdtar_conversion",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("libarchive failure")),
    )
    conversion_methods: list[str] = []

    writer_module.stage_cbr_as_cbz_metadata_update(
        source,
        staged,
        {"series": "Fallback Series"},
        conversion_method_callback=conversion_methods.append,
    )
    assert conversion_methods == ["CBR → CBZ (7-Zip fallback)"]
    assert crc_scans == 1
    assert inspections == 1

    assert source.exists()
    with ZipFile(staged) as archive:
        assert archive.read("001.jpg") == b"page one"
        assert b"<Series>Fallback Series</Series>" in archive.read("ComicInfo.xml")


def test_cbr_conversion_falls_back_when_bsdtar_validation_fails(tmp_path: Path, monkeypatch) -> None:
    import archive_manager.services.cbz_writer as writer_module

    source = tmp_path / "invalid-fast-path.cbr"
    source.write_bytes(b"fake rar source")
    staged = tmp_path / "invalid-fast-path.cbz"
    FakeRarFile.entries = [
        FakeRarInfo("001.jpg", b"page one"),
        FakeRarInfo("ComicInfo.xml", b"<ComicInfo><Series>Old</Series></ComicInfo>"),
    ]
    monkeypatch.setattr("rarfile.RarFile", FakeRarFile)
    crc_scans = 0
    inspections = 0
    original_testzip = ZipFile.testzip
    original_inspect = writer_module.inspect_cbz

    def count_crc_scan(archive):
        nonlocal crc_scans
        crc_scans += 1
        return original_testzip(archive)

    def fail_first_inspection(stream, filename):
        nonlocal inspections
        inspections += 1
        if inspections == 1:
            raise CBZWriteError("simulated bsdtar output validation failure")
        return original_inspect(stream, filename)

    def fake_bsdtar(_source_path, temporary_path):
        with ZipFile(temporary_path, "w", ZIP_STORED) as archive:
            for entry in FakeRarFile.entries:
                archive.writestr(entry.filename, entry.data)

    monkeypatch.setattr(ZipFile, "testzip", count_crc_scan)
    monkeypatch.setattr(writer_module, "inspect_cbz", fail_first_inspection)
    monkeypatch.setattr(writer_module, "_run_bsdtar_conversion", fake_bsdtar)
    conversion_methods: list[str] = []

    writer_module.stage_cbr_as_cbz_metadata_update(
        source,
        staged,
        {"series": "Fallback after validation"},
        conversion_method_callback=conversion_methods.append,
    )

    assert conversion_methods == ["CBR → CBZ (7-Zip fallback)"]
    assert crc_scans == 2
    assert inspections == 2
    with ZipFile(staged) as archive:
        assert archive.read("001.jpg") == b"page one"
        assert b"<Series>Fallback after validation</Series>" in archive.read("ComicInfo.xml")


def test_cbr_conversion_cleans_temporary_files_when_both_backends_fail(tmp_path: Path, monkeypatch) -> None:
    import archive_manager.services.cbz_writer as writer_module

    source = tmp_path / "broken.cbr"
    source.write_bytes(b"fake rar source")
    staged = tmp_path / "broken.cbz"
    FakeRarFile.entries = [FakeRarInfo("001.jpg", b"page one")]
    monkeypatch.setattr("rarfile.RarFile", FakeRarFile)
    monkeypatch.setattr(
        writer_module, "_run_bsdtar_conversion",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("bsdtar failure")),
    )
    monkeypatch.setattr(
        writer_module, "_convert_cbr_with_rarfile",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("rarfile failure")),
    )

    with pytest.raises(CBZWriteError, match="Unable to convert CBR"):
        writer_module.stage_cbr_as_cbz_metadata_update(source, staged, {"title": "Test"})

    assert source.exists()
    assert not staged.exists()
    assert list(tmp_path.glob(".archive-manager-cbr-convert-*.cbz")) == []



def _jpeg_bytes(size: tuple[int, int] = (80, 120)) -> bytes:
    output = BytesIO()
    Image.new("RGB", size, "white").save(output, format="JPEG")
    return output.getvalue()


def test_cover_replacement_preserves_member_name_order_and_other_payloads(tmp_path: Path) -> None:
    source = tmp_path / "cover.cbz"
    staged = tmp_path / "staged.cbz"
    original_cover = _jpeg_bytes((40, 60))
    replacement = _jpeg_bytes((120, 180))
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", original_cover)
        archive.writestr("002.jpg", b"unchanged page payload")
        archive.writestr(
            "ComicInfo.xml",
            b'<ComicInfo><Pages><Page Image="0" Type="FrontCover" ImageSize="1" ImageWidth="40" ImageHeight="60"/></Pages></ComicInfo>',
        )
    original_archive = source.read_bytes()

    stage_cbz_cover_replacement(
        source, staged, "001.jpg", replacement,
        updates={"series": "Batman", "pages": [
            {"image": 0, "type": "FrontCover", "image_size": 1,
             "image_width": 40, "image_height": 60},
            {"image": 1, "type": "Story"},
        ]},
    )

    assert source.read_bytes() == original_archive
    with ZipFile(staged, "r") as archive:
        assert archive.namelist() == ["002.jpg", "001.jpg", "ComicInfo.xml"]
        assert archive.read("001.jpg") == replacement
        assert archive.read("002.jpg") == b"unchanged page payload"
        inspection = validate_cbz_integrity(staged)
    page = inspection["metadata"]["pages"][0]
    assert page["image"] == 0
    assert page["image_size"] == len(replacement)
    assert page["image_width"] == 120
    assert page["image_height"] == 180
    assert inspection["cover_entry"] == "001.jpg"
    assert inspection["pages"] == ["001.jpg", "002.jpg"]


def test_cover_replacement_refuses_multiple_image_folders_without_modifying_source(tmp_path: Path) -> None:
    source = tmp_path / "multi-folder.cbz"
    staged = tmp_path / "staged.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", _jpeg_bytes())
        archive.writestr("pages/002.jpg", _jpeg_bytes())
    original = source.read_bytes()

    with pytest.raises(CBZWriteError, match="multiple folders"):
        stage_cbz_cover_replacement(source, staged, "001.jpg", _jpeg_bytes())

    assert source.read_bytes() == original
    assert not staged.exists()


def test_cover_replacement_refuses_duplicate_member_paths(tmp_path: Path) -> None:
    source = tmp_path / "duplicate.cbz"
    staged = tmp_path / "staged.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", _jpeg_bytes())
        archive.writestr("001.jpg", _jpeg_bytes((90, 140)))
    with pytest.raises(CBZWriteError, match="duplicate file paths"):
        stage_cbz_cover_replacement(source, staged, "001.jpg", _jpeg_bytes())
    assert not staged.exists()


def test_duplicate_comicinfo_repair_restores_original_if_installed_archive_fails_validation(
    tmp_path: Path, monkeypatch,
) -> None:
    from zipfile import ZipInfo

    import archive_manager.services.cbz_writer as writer_module
    from archive_manager.services.cbz_writer import repair_cbz_multiple_comicinfo

    source = tmp_path / "repair-validation-failure.cbz"
    with ZipFile(source, "w", ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", b"page bytes")
        archive.writestr(ZipInfo("ComicInfo.xml", date_time=(2020, 1, 1, 0, 0, 0)), b"<ComicInfo><Series>Older</Series></ComicInfo>")
        archive.writestr(ZipInfo("nested/ComicInfo.xml", date_time=(2024, 1, 1, 0, 0, 0)), b"<ComicInfo><Series>Newest</Series></ComicInfo>")
    original = source.read_bytes()

    def reject_installed_archive(*_args, **_kwargs):
        raise CBZWriteError("simulated final-path validation failure")

    monkeypatch.setattr(writer_module, "inspect_cbz", reject_installed_archive)

    with pytest.raises(CBZWriteError, match="final-path validation failure"):
        repair_cbz_multiple_comicinfo(source)

    assert source.read_bytes() == original
    assert list(tmp_path.glob(".archive-manager-repair-comicinfo-*.cbz")) == []
    assert list(tmp_path.glob(".archive-manager-rollback-*.cbz")) == []
