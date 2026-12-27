from __future__ import annotations

from pathlib import Path, PurePosixPath
from types import SimpleNamespace
from zipfile import ZipInfo

from archive_manager.services.archive_entries import (
    IMAGE_EXTENSIONS,
    archive_member_path,
    comicinfo_entries,
    image_page_entries,
    is_archive_regular_file,
    is_comicinfo_entry,
    is_macos_metadata_path,
    natural_sort_key,
    natural_sorted,
)


def test_archive_member_path_normalizes_windows_separators() -> None:
    assert archive_member_path(r"pages\\001.jpg") == PurePosixPath("pages/001.jpg")
    assert archive_member_path("pages/001.jpg") == PurePosixPath("pages/001.jpg")


def test_macos_metadata_detection_only_excludes_root_metadata_folder() -> None:
    assert is_macos_metadata_path("__MACOSX/._001.jpg")
    assert is_macos_metadata_path(r"__MACOSX\\._001.jpg")
    assert not is_macos_metadata_path("pages/__MACOSX/001.jpg")
    assert not is_macos_metadata_path("macosx/._001.jpg")


def test_comicinfo_detection_is_case_insensitive_and_separator_independent() -> None:
    root = ZipInfo("ComicInfo.xml")
    nested = ZipInfo(r"metadata\\comicinfo.XML")
    directory = ZipInfo("metadata/ComicInfo.xml/")
    directory.external_attr = (0o40755 << 16) | 0x10

    assert is_comicinfo_entry(root)
    assert is_comicinfo_entry(nested)
    assert not is_comicinfo_entry(directory)
    assert comicinfo_entries([root, nested, directory]) == [root, nested]


def test_image_page_entries_share_extension_and_macos_rules() -> None:
    page = ZipInfo(r"pages\\001.JPG")
    unsupported = ZipInfo("pages/readme.txt")
    macos = ZipInfo("__MACOSX/._002.jpg")
    directory = ZipInfo("pages/")
    directory.external_attr = (0o40755 << 16) | 0x10

    assert ".jpg" in IMAGE_EXTENSIONS
    assert image_page_entries([page, unsupported, macos, directory]) == [page]


def test_natural_sort_key_is_public_and_case_insensitive() -> None:
    names = ["page10.jpg", "Page2.jpg", "page1.jpg"]
    assert natural_sorted(names) == ["page1.jpg", "Page2.jpg", "page10.jpg"]
    assert sorted(names, key=natural_sort_key) == ["page1.jpg", "Page2.jpg", "page10.jpg"]


def test_entry_helpers_support_rar_style_name_and_isdir_protocol() -> None:
    entry = SimpleNamespace(filename=r"pages\\003.webp", isdir=lambda: False)
    directory = SimpleNamespace(filename="pages/", isdir=lambda: True)

    assert image_page_entries([entry, directory]) == [entry]
    assert not is_comicinfo_entry(directory)
    non_file = SimpleNamespace(filename="pages/004.jpg", isdir=lambda: False, is_file=lambda: False)
    assert not is_archive_regular_file(non_file)
    assert image_page_entries([non_file]) == []


def test_inspector_uses_shared_page_filter_and_natural_order() -> None:
    from io import BytesIO
    from zipfile import ZIP_DEFLATED, ZipFile

    from archive_manager.services.archive_inspector import inspect_cbz

    stream = BytesIO()
    with ZipFile(stream, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("page10.jpg", b"page")
        archive.writestr("page2.jpg", b"page")
        archive.writestr("__MACOSX/._page1.jpg", b"junk")
        archive.writestr("nested/__MACOSX/page3.jpg", b"page")
    stream.seek(0)

    result = inspect_cbz(stream, "pages.cbz")

    assert result["pages"] == ["nested/__MACOSX/page3.jpg", "page2.jpg", "page10.jpg"]


def test_archive_entry_literals_are_centralized() -> None:
    backend = Path(__file__).parents[1] / "archive_manager" / "services"
    consumers = (
        "archive_inspector.py",
        "cbz_writer.py",
        "legacy_metadata.py",
        "metadata_save.py",
    )
    forbidden = (
        "__MACOSX/",
        "IMAGE_EXTENSIONS",
        're.split(r"(\\\\d+)"',
        "PurePosixPath(",
        '.casefold() == "comicinfo.xml"',
        '.replace("\\\\", "/")',
    )

    for filename in consumers:
        source = (backend / filename).read_text(encoding="utf-8")
        for literal in forbidden:
            assert literal not in source, f"{filename} duplicates archive-entry rule: {literal}"
