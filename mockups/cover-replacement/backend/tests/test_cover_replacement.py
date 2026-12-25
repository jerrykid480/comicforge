from __future__ import annotations

import io
import os
import shutil
import stat
import subprocess
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections import Counter
from pathlib import Path

import pytest
from PIL import Image

from archive_manager.services import cover_replacement as cr
from archive_manager.services.archive_inspector import extract_cover_image_bytes
from archive_manager.services.comicinfo_xml import read_comicinfo_xml


def image_bytes(width=300, height=450, color=(200, 30, 30), fmt="JPEG") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buffer, fmt)
    return buffer.getvalue()


NEW_COVER = image_bytes(color=(20, 60, 200))
OLD_COVER = image_bytes(width=900, height=450, color=(200, 30, 30))  # a wraparound spread


def comicinfo(count, pages=None, page_count=True):
    root = ET.Element("ComicInfo")
    ET.SubElement(root, "Series").text = "Mock"
    ET.SubElement(root, "Number").text = "1"
    if page_count:
        ET.SubElement(root, "PageCount").text = str(count)
    if pages is not None:
        container = ET.SubElement(root, "Pages")
        for attrs in pages:
            ET.SubElement(container, "Page", {k: str(v) for k, v in attrs.items()})
    return ET.tostring(root)


def identity_pages(count):
    pages = []
    for i in range(count):
        record = {"Image": i, "Type": "FrontCover" if i == 0 else "Story"}
        if i == 3:
            record["DoublePage"] = "true"
        if i == 2:
            record["Bookmark"] = "Chapter"
        if i == count - 1:
            record["Type"] = "BackCover"
        pages.append(record)
    return pages


def build(path: Path, names, *, compression=zipfile.ZIP_STORED, xml=None, xml_first=False,
          extra=None, comment=b"", page_data=None) -> dict[str, bytes]:
    data = {}
    with zipfile.ZipFile(path, "w", compression) as archive:
        archive.comment = comment
        if xml is not None and xml_first:
            archive.writestr("ComicInfo.xml", xml)
        for index, name in enumerate(names):
            payload = (page_data or {}).get(name) or (OLD_COVER if index == 0 else os.urandom(2000))
            data[name] = payload
            archive.writestr(name, payload)
        for name, payload in (extra or {}).items():
            archive.writestr(name, payload)
        if xml is not None and not xml_first:
            archive.writestr("ComicInfo.xml", xml)
    return data


def read_pages(path: Path):
    with zipfile.ZipFile(path) as archive:
        return archive.namelist(), {n: archive.read(n) for n in archive.namelist()}


def stage(tmp_path, source, **kwargs):
    staged = tmp_path / "staged.cbz"
    plan = cr.stage_cover_replacement(source, staged, kwargs.pop("cover", NEW_COVER), **kwargs)
    return plan, staged


# ----------------------------------------------------------------------------- core behaviour

def test_adds_cover_shifts_pages_and_updates_metadata(tmp_path):
    names = [f"{i:03d}.jpg" for i in range(1, 11)]
    source = tmp_path / "in.cbz"
    original = build(source, names, xml=comicinfo(10, identity_pages(10)))
    plan, staged = stage(tmp_path, source)

    order, contents = read_pages(staged)
    assert order == [f"{i:03d}.jpg" for i in range(1, 12)] + ["ComicInfo.xml"]  # physical order == reading order
    assert contents["001.jpg"] == NEW_COVER
    assert contents["002.jpg"] == original["001.jpg"]  # old cover is page two
    for i in range(2, 11):
        assert contents[f"{i + 1:03d}.jpg"] == original[f"{i:03d}.jpg"]

    saved = read_comicinfo_xml(contents["ComicInfo.xml"])
    pages = saved["pages"]
    assert [p["image"] for p in pages] == list(range(11))
    assert pages[0]["type"] == "FrontCover" and pages[1]["type"] == "InnerCover"
    assert pages[4].get("double_page") is True and pages[3].get("bookmark") == "Chapter"  # moved with their pages
    assert pages[-1]["type"] == "BackCover"
    assert saved["page_count"] == "11"

    with staged.open("rb") as stream:
        assert extract_cover_image_bytes(stream, "staged.cbz") == NEW_COVER
    assert plan.page_count == 11


def test_source_is_never_modified(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg", "002.jpg"], xml=comicinfo(2, identity_pages(2)))
    before = source.read_bytes()
    stage(tmp_path, source)
    assert source.read_bytes() == before


@pytest.mark.parametrize("names", [
    ["000.jpg", "001.jpg", "002.jpg"],              # zero-based
    ["1.jpg", "2.jpg", "10.jpg"],                   # unpadded
    ["Batman 044 - 01.jpg", "Batman 044 - 02.jpg"],  # prefixed
    ["a.jpg", "b.jpg", "c.jpg"],                    # text names
    ["00.jpg", "01.jpg"],
])
def test_any_naming_pattern_is_renumbered(tmp_path, names):
    source = tmp_path / "in.cbz"
    original = build(source, names)
    plan, staged = stage(tmp_path, source)
    order, contents = read_pages(staged)
    assert order == ["001.jpg", "002.jpg", "003.jpg", "004.jpg"][: len(names) + 1]
    assert contents["001.jpg"] == NEW_COVER
    expected = [original[n] for n in sorted(names, key=cr._natural_key)]
    assert [contents[n] for n in order[1:]] == expected


def test_each_page_keeps_its_own_extension_and_cover_uses_its_format(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["p1.JPG", "p2.png", "p3.webp"])
    png_cover = image_bytes(fmt="PNG")
    plan, staged = stage(tmp_path, source, cover=png_cover)
    order, _ = read_pages(staged)
    assert order == ["001.png", "002.JPG", "003.png", "004.webp"]


def test_page_crcs_are_unchanged_apart_from_the_new_page(tmp_path):
    names = [f"{i:03d}.jpg" for i in range(1, 8)]
    source = tmp_path / "in.cbz"
    build(source, names, xml=comicinfo(7, identity_pages(7)))
    _plan, staged = stage(tmp_path, source)
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(staged) as after:
        old = Counter(i.CRC for i in before.infolist() if i.filename.endswith(".jpg"))
        new = Counter(i.CRC for i in after.infolist() if i.filename.endswith(".jpg"))
    assert new - old == Counter({zlib.crc32(NEW_COVER) & 0xFFFFFFFF: 1})
    assert old - new == Counter()


def test_zip_comment_and_non_page_entries_survive(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg", "002.jpg"], comment=b"scanned by me",
          extra={"créditos.txt": b"thanks", "notes/readme.txt": b"hello"})
    _plan, staged = stage(tmp_path, source)
    with zipfile.ZipFile(staged) as archive:
        assert archive.comment == b"scanned by me"
        assert archive.read("créditos.txt") == b"thanks"
        assert archive.read("notes/readme.txt") == b"hello"


# ----------------------------------------------------------------------------- ComicInfo handling

def test_no_comicinfo_is_not_created(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg", "002.jpg"])
    _plan, staged = stage(tmp_path, source)
    assert "ComicInfo.xml" not in zipfile.ZipFile(staged).namelist()


def test_comicinfo_without_pages_only_updates_page_count(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg", "002.jpg"], xml=comicinfo(2))
    plan, staged = stage(tmp_path, source)
    saved = read_comicinfo_xml(zipfile.ZipFile(staged).read("ComicInfo.xml"))
    assert saved["page_count"] == "3" and "pages" not in saved
    assert plan.notes


def test_comicinfo_in_the_middle_is_moved_to_the_end(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg", "002.jpg"], xml=comicinfo(2, identity_pages(2)), xml_first=True)
    _plan, staged = stage(tmp_path, source)
    assert zipfile.ZipFile(staged).namelist()[-1] == "ComicInfo.xml"


def test_image_dimensions_are_added_only_when_the_file_already_records_them(tmp_path):
    pages = [dict(p, ImageWidth=900, ImageHeight=1350) for p in identity_pages(3)]
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg", "002.jpg", "003.jpg"], xml=comicinfo(3, pages))
    _plan, staged = stage(tmp_path, source)
    records = read_comicinfo_xml(zipfile.ZipFile(staged).read("ComicInfo.xml"))["pages"]
    assert records[0]["image_width"] == 300 and records[0]["image_height"] == 450
    assert "image_size" not in records[0]


def test_old_cover_type_is_selectable(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg", "002.jpg"], xml=comicinfo(2, identity_pages(2)))
    _plan, staged = stage(tmp_path, source, old_cover_type="Story")
    assert read_comicinfo_xml(zipfile.ZipFile(staged).read("ComicInfo.xml"))["pages"][1]["type"] == "Story"


def test_invalid_old_cover_type_is_rejected(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg"])
    with pytest.raises(cr.CoverReplacementError) as info:
        stage(tmp_path, source, old_cover_type="Nonsense")
    assert info.value.code == "invalid_page_type"


@pytest.mark.parametrize("pages, code", [
    ([{"Image": 0}, {"Image": 1}], "page_count_mismatch"),  # records for 2 of 3 images
    ([{"Image": 1}, {"Image": 0}, {"Image": 2}], "page_mapping_not_identity"),  # reordered (ComicTagger style)
    ([{"Image": 0}, {"Image": 2}, {"Image": 3}], "page_mapping_not_identity"),  # gap
])
def test_unreliable_page_records_are_refused_not_guessed(tmp_path, pages, code):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg", "002.jpg", "003.jpg"], xml=comicinfo(3, pages))
    staged = tmp_path / "staged.cbz"
    with pytest.raises(cr.CoverReplacementError) as info:
        cr.stage_cover_replacement(source, staged, NEW_COVER)
    assert info.value.code == code
    assert not staged.exists()


def test_duplicate_comicinfo_is_refused(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg"], xml=comicinfo(1), extra={"sub/ComicInfo.xml": comicinfo(1)})
    with pytest.raises(cr.CoverReplacementError) as info:
        stage(tmp_path, source)
    assert info.value.code == "multiple_comicinfo"


# ----------------------------------------------------------------------------- archive layout and encoding

@pytest.mark.parametrize("method", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED, zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA])
def test_pages_are_moved_raw_for_every_compression_method(tmp_path, method):
    names = [f"{i:03d}.jpg" for i in range(1, 6)]
    source = tmp_path / "in.cbz"
    original = build(source, names, compression=method, xml=comicinfo(5, identity_pages(5)))
    _plan, staged = stage(tmp_path, source)
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(staged) as after:
        for i, name in enumerate(names, start=2):
            old, new = before.getinfo(name), after.getinfo(f"{i:03d}.jpg")
            assert (new.compress_type, new.compress_size, new.CRC) == (old.compress_type, old.compress_size, old.CRC)
            assert after.read(new) == original[name]
        assert after.testzip() is None


def test_streamed_source_with_data_descriptors(tmp_path):
    class NoSeek(io.RawIOBase):
        def __init__(self, handle):
            self.handle = handle
        def writable(self):
            return True
        def write(self, data):
            return self.handle.write(data)
    source = tmp_path / "streamed.cbz"
    with source.open("wb") as handle, zipfile.ZipFile(NoSeek(handle), "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("001.jpg", OLD_COVER)
        archive.writestr("002.jpg", os.urandom(5000))
    with zipfile.ZipFile(source) as check:
        assert check.getinfo("001.jpg").flag_bits & 0x08  # really uses a data descriptor
    _plan, staged = stage(tmp_path, source)
    with zipfile.ZipFile(staged) as archive:
        assert archive.testzip() is None
        assert archive.read("002.jpg") == OLD_COVER


def test_more_than_999_pages_widens_the_numbering(tmp_path):
    names = [f"{i:04d}.jpg" for i in range(1, 1101)]
    source = tmp_path / "in.cbz"
    build(source, names, page_data={n: b"x" for n in names[1:]})
    plan, staged = stage(tmp_path, source)
    order = zipfile.ZipFile(staged).namelist()
    assert order[0] == "0001.jpg" and order[-1] == "1101.jpg" and len(order) == 1101


def test_single_subfolder_is_kept_and_multiple_folders_are_refused(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["Batman/001.jpg", "Batman/002.jpg"])
    _plan, staged = stage(tmp_path, source)
    assert zipfile.ZipFile(staged).namelist() == ["Batman/001.jpg", "Batman/002.jpg", "Batman/003.jpg"]
    multi = tmp_path / "multi.cbz"
    build(multi, ["A/001.jpg", "B/002.jpg"])
    with pytest.raises(cr.CoverReplacementError) as info:
        cr.stage_cover_replacement(multi, tmp_path / "multi-staged.cbz", NEW_COVER)
    assert info.value.code == "pages_in_multiple_folders"


def test_collision_with_a_non_page_entry_is_refused(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg"], extra={"002.JPG.txt": b"x"})
    plan, _ = stage(tmp_path, source)  # different name: fine
    clash = tmp_path / "clash.cbz"
    with zipfile.ZipFile(clash, "w") as archive:
        archive.writestr("001.jpg", OLD_COVER)
        archive.writestr("002.gif.bak", b"x")
    cr.plan_cover_replacement(["001.jpg"], None, None, cr.validate_cover_image(NEW_COVER), other_names=["002.gif.bak"])
    with pytest.raises(cr.CoverReplacementError) as info:
        cr.plan_cover_replacement(["x.jpg"], None, None, cr.validate_cover_image(NEW_COVER), other_names=["002.jpg"])
    assert info.value.code == "name_collision"


def test_encrypted_entries_are_refused_and_nothing_is_left_behind(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg", "002.jpg"])
    raw = bytearray(source.read_bytes())
    with zipfile.ZipFile(source) as archive:
        offset = archive.getinfo("002.jpg").header_offset
    raw[offset + 6] |= 0x01                       # local header: encrypted flag
    position = 0
    while (position := raw.find(b"PK\x01\x02", position)) != -1:
        name_length = int.from_bytes(raw[position + 28:position + 30], "little")
        if raw[position + 46:position + 46 + name_length] == b"002.jpg":
            raw[position + 8] |= 0x01             # central directory: encrypted flag
        position += 4
    source.write_bytes(raw)
    with zipfile.ZipFile(source) as check:
        assert check.getinfo("002.jpg").flag_bits & 0x1
    staged = tmp_path / "staged.cbz"
    with pytest.raises(cr.CoverReplacementError) as info:
        cr.stage_cover_replacement(source, staged, NEW_COVER)
    assert info.value.code == "encrypted_entry" and not staged.exists()


def test_archive_with_no_images_is_refused(tmp_path):
    source = tmp_path / "in.cbz"
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("readme.txt", b"x")
    with pytest.raises(cr.CoverReplacementError) as info:
        stage(tmp_path, source)
    assert info.value.code == "no_pages"


def test_staged_path_must_not_exist(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg"])
    existing = tmp_path / "taken.cbz"
    existing.write_bytes(b"keep me")
    with pytest.raises(cr.CoverReplacementError):
        cr.stage_cover_replacement(source, existing, NEW_COVER)
    assert existing.read_bytes() == b"keep me"


# ----------------------------------------------------------------------------- image validation and preview

@pytest.mark.parametrize("fmt, extension", [("JPEG", ".jpg"), ("PNG", ".png"), ("WEBP", ".webp")])
def test_supported_image_formats(fmt, extension):
    assert cr.validate_cover_image(image_bytes(fmt=fmt)).extension == extension


@pytest.mark.parametrize("data, code", [
    (b"", "invalid_image"),
    (b"not an image at all", "invalid_image"),
    (image_bytes(fmt="GIF"), "unsupported_image_format"),
    (image_bytes(width=20, height=20), "invalid_image"),
    (image_bytes()[:200], "invalid_image"),  # truncated
])
def test_bad_cover_images_are_rejected(data, code):
    with pytest.raises(cr.CoverReplacementError) as info:
        cr.validate_cover_image(data)
    assert info.value.code == code


def test_describe_current_cover(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg", "002.jpg"], xml=comicinfo(2, identity_pages(2)))
    info = cr.describe_current_cover(source)
    assert info["cover_name"] == "001.jpg" and info["page_count"] == 2
    assert info["looks_like_wraparound"] is True and info["suggested_old_cover_type"] == "InnerCover"
    assert info["page_mapping"] == "identity" and info["can_replace"] is True
    reordered = tmp_path / "re.cbz"
    build(reordered, ["001.jpg", "002.jpg"], xml=comicinfo(2, [{"Image": 1}, {"Image": 0}]))
    assert cr.describe_current_cover(reordered)["can_replace"] is False


def test_progress_is_reported_and_finishes(tmp_path):
    source = tmp_path / "in.cbz"
    build(source, ["001.jpg", "002.jpg", "003.jpg"])
    seen = []
    stage(tmp_path, source, progress_callback=lambda done, total: seen.append((done, total)))
    assert seen and seen[-1] == (1, 1) and all(0 <= d <= t for d, t in seen)


# ----------------------------------------------------------------------------- install / rollback

@pytest.fixture
def library(tmp_path, monkeypatch):
    root = tmp_path / "comics"
    root.mkdir()
    monkeypatch.setenv("ARCHIVE_MANAGER_COMICS_DIR", str(root))
    return root


def test_replace_cover_installs_and_cleans_up(library):
    comic = library / "Batman 001.cbz"
    names = [f"{i:03d}.jpg" for i in range(1, 6)]
    build(comic, names, compression=zipfile.ZIP_DEFLATED, xml=comicinfo(5, identity_pages(5)))
    os.chmod(comic, 0o640)
    seen = []
    result = cr.replace_cover("Batman 001.cbz", NEW_COVER, on_installed=seen.append)
    assert result["path"] == "Batman 001.cbz" and result["page_count"] == 6 and not result["converted_from_cbr"]
    assert seen == [comic]
    assert zipfile.ZipFile(comic).read("001.jpg") == NEW_COVER
    assert stat.S_IMODE(comic.stat().st_mode) == 0o640
    assert [p.name for p in library.iterdir()] == ["Batman 001.cbz"]  # no staging or rollback files left


def test_failed_final_validation_restores_the_original(library, monkeypatch):
    comic = library / "Batman 001.cbz"
    build(comic, ["001.jpg", "002.jpg"], xml=comicinfo(2, identity_pages(2)))
    original = comic.read_bytes()
    calls = {"n": 0}
    real = cr.validate_cbz_integrity

    def flaky(path, **kwargs):
        calls["n"] += 1
        if calls["n"] >= 2:  # let the staged check pass, fail the post-install check
            raise cr.CBZWriteError("simulated failure after install")
        return real(path, **kwargs)

    monkeypatch.setattr(cr, "validate_cbz_integrity", flaky)
    with pytest.raises(cr.CoverReplacementError):
        cr.replace_cover("Batman 001.cbz", NEW_COVER)
    assert comic.read_bytes() == original
    assert [p.name for p in library.iterdir()] == ["Batman 001.cbz"]


def test_refusal_leaves_the_comic_untouched(library):
    comic = library / "Odd.cbz"
    build(comic, ["001.jpg", "002.jpg"], xml=comicinfo(2, [{"Image": 1}, {"Image": 0}]))
    original = comic.read_bytes()
    with pytest.raises(cr.CoverReplacementError) as info:
        cr.replace_cover("Odd.cbz", NEW_COVER)
    assert info.value.code == "page_mapping_not_identity"
    assert comic.read_bytes() == original and [p.name for p in library.iterdir()] == ["Odd.cbz"]


def test_non_comic_and_missing_paths_are_rejected(library):
    (library / "notes.txt").write_text("x")
    for bad in ("notes.txt", "missing.cbz"):
        with pytest.raises(cr.CoverReplacementError):
            cr.replace_cover(bad, NEW_COVER)


@pytest.mark.skipif(not shutil.which("rar"), reason="the rar tool is needed to build a CBR fixture")
@pytest.mark.parametrize("solid", [True, False])
def test_cbr_is_converted_then_gets_the_cover(library, tmp_path, solid):
    pages = tmp_path / "pages"
    pages.mkdir()
    for i in range(1, 7):
        (pages / f"{i:03d}.jpg").write_bytes(OLD_COVER if i == 1 else os.urandom(3000))
    (pages / "ComicInfo.xml").write_bytes(comicinfo(6, identity_pages(6)))
    comic = library / "Old.cbr"
    subprocess.run(["rar", "a", "-idq", "-ep1", "-ma5", "-s" if solid else "-s-", str(comic), str(pages / "*")], check=True)
    result = cr.replace_cover("Old.cbr", NEW_COVER)
    assert result["converted_from_cbr"] and result["path"] == "Old.cbz"
    assert sorted(p.name for p in library.iterdir()) == ["Old.cbz"]  # CBR removed only after success
    archive = zipfile.ZipFile(library / "Old.cbz")
    assert archive.read("001.jpg") == NEW_COVER and archive.namelist()[-1] == "ComicInfo.xml"
    assert read_comicinfo_xml(archive.read("ComicInfo.xml"))["page_count"] == "7"


@pytest.mark.skipif(not shutil.which("rar"), reason="the rar tool is needed to build a CBR fixture")
def test_cbr_conversion_refuses_to_overwrite_an_existing_cbz(library, tmp_path):
    pages = tmp_path / "pages"
    pages.mkdir()
    (pages / "001.jpg").write_bytes(OLD_COVER)
    comic = library / "Old.cbr"
    subprocess.run(["rar", "a", "-idq", "-ep1", "-ma5", str(comic), str(pages / "*")], check=True)
    (library / "Old.cbz").write_bytes(b"existing")
    with pytest.raises(cr.CoverReplacementError) as info:
        cr.replace_cover("Old.cbr", NEW_COVER)
    assert info.value.code == "destination_exists" and comic.exists()
