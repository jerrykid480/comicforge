from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from archive_manager.services import legacy_metadata
from archive_manager.services.comicinfo_xml import read_comicinfo_xml

from archive_manager.services.legacy_metadata import (
    migrate_cbz_legacy_metadata,
    parse_acbf,
    parse_comet,
    parse_comicbookinfo,
    parse_metroninfo,
)


def _make_cbz(path: Path, members: dict[str, bytes], comment: bytes = b"") -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.comment = comment
        for name, data in members.items():
            archive.writestr(name, data)


def test_maps_comicbookinfo_fields_and_credits() -> None:
    raw = json.dumps({
        "ComicBookInfo/1.0": {
            "series": "Batman", "title": "The Long Halloween",
            "issue": 1, "volume": 2, "publicationYear": 2025,
            "publicationMonth": 6, "language": "English",
            "credits": [
                {"person": "Jeph Loeb", "role": "Writer"},
                {"person": "Tim Sale", "role": "Penciller"},
            ],
            "rating": 5, "comments": "A mystery.",
        }
    }).encode()
    metadata = parse_comicbookinfo(raw)
    assert metadata["series"] == "Batman"
    assert metadata["title"] == "The Long Halloween"
    assert metadata["issue_number"] == "1"
    assert metadata["volume"] == "2"
    assert metadata["year"] == "2025"
    assert metadata["month"] == "6"
    assert metadata["language"] == "eng"
    assert metadata["writer"] == "Jeph Loeb"
    assert metadata["penciller"] == "Tim Sale"
    assert metadata["community_rating"] == "5"
    assert metadata["summary"] == "A mystery."


def test_maps_comet_fields_and_multiple_creators() -> None:
    metadata = parse_comet(b"""<comet xmlns:comet="http://www.denvog.com/comet/">
      <title>Issue title</title><series>Batman</series><issue>3</issue>
      <date>2024-02-15</date><writer>Writer One</writer><writer>Writer Two</writer>
      <character>Batman</character><language>eng</language>
    </comet>""")
    assert metadata["title"] == "Issue title"
    assert metadata["series"] == "Batman"
    assert metadata["issue_number"] == "3"
    assert metadata["year"] == "2024"
    assert metadata["month"] == "2"
    assert metadata["day"] == "15"
    assert metadata["writer"] == "Writer One, Writer Two"
    assert metadata["characters"] == "Batman"
    assert metadata["language"] == "eng"


def test_maps_acbf_book_and_publish_metadata() -> None:
    metadata = parse_acbf(b"""<ACBF xmlns="http://www.acbf.info/xml/acbf/1.1">
      <meta-data><book-info>
        <author activity="Writer"><first-name>Alan</first-name><last-name>Moore</last-name></author>
        <book-title>Watchmen</book-title><genre>Science Fiction</genre>
        <sequence title="Watchmen" volume="1"/>
        <annotation><p>A story.</p></annotation>
        <languages><text-layer lang="en"/></languages>
      </book-info><publish-info><publisher>DC Comics</publisher><publish-date>1986-09-01</publish-date></publish-info></meta-data>
      <body/><data/>
    </ACBF>""")
    assert metadata["title"] == "Watchmen"
    assert metadata["series"] == "Watchmen"
    assert metadata["volume"] == "1"
    assert metadata["writer"] == "Alan Moore"
    assert metadata["genre"] == "Science Fiction"
    assert metadata["summary"] == "A story."
    assert metadata["language"] == "eng"
    assert metadata["publisher"] == "DC Comics"
    assert metadata["year"] == "1986"



def test_maps_metroninfo_fields_and_creator_roles() -> None:
    metadata = parse_metroninfo(b"""<MetronInfo>
      <Series><Name>Batman</Name><Volume>3</Volume><Format>Ongoing</Format></Series>
      <Number>12</Number><CoverDate>2024-06-01</CoverDate>
      <Summary>A new story.</Summary><PageCount>32</PageCount>
      <Publisher><Name>DC Comics</Name><Imprint>DC</Imprint></Publisher>
      <Genres><Genre>Superhero</Genre></Genres>
      <Characters><Character>Batman</Character></Characters>
      <Credits><Credit><Creator>Writer One</Creator><Roles><Role>Writer</Role></Roles></Credit></Credits>
    </MetronInfo>""")
    assert metadata["series"] == "Batman"
    assert metadata["volume"] == "3"
    assert metadata["issue_number"] == "12"
    assert metadata["year"] == "2024"
    assert metadata["month"] == "6"
    assert metadata["publisher"] == "DC Comics"
    assert metadata["imprint"] == "DC"
    assert metadata["genre"] == "Superhero"
    assert metadata["characters"] == "Batman"
    assert metadata["writer"] == "Writer One"
    assert metadata["page_count"] == "32"


def test_dry_run_previews_legacy_migration_without_modifying_archive(tmp_path: Path) -> None:
    path = tmp_path / "preview.cbz"
    _make_cbz(path, {
        "pages/001.jpg": b"page",
        "CoMet.xml": b"<comet><series>Batman</series><title>Imported title</title></comet>",
    })
    original = path.read_bytes()

    result = migrate_cbz_legacy_metadata(path, dry_run=True)

    assert result["migrated"] is False
    assert result["needs_repair"] is True
    assert result["source_formats"] == ["CoMet"]
    assert result["removed_formats"] == ["comet"]
    assert result["metadata"]["series"] == "Batman"
    assert result["metadata"]["title"] == "Imported title"
    assert path.read_bytes() == original


def test_migration_reports_all_sources_and_removes_all_legacy_formats(tmp_path: Path) -> None:
    path = tmp_path / "sample.cbz"
    comicbookinfo = json.dumps({
        "ComicBookInfo/1.0": {"series": "Batman", "issue": 2}
    }).encode()
    _make_cbz(path, {
        "pages/001.jpg": b"page",
        "CoMet.xml": b"<comet><title>Issue title</title><publisher>DC</publisher></comet>",
        "sample.acbf": b'<ACBF xmlns="http://www.acbf.info/xml/acbf/1.1"><meta-data><book-info><book-title>Ignored title</book-title></book-info></meta-data><body/><data/></ACBF>',
        "MetronInfo.xml": b"<MetronInfo><Series><Name>Batman</Name></Series></MetronInfo>",
    }, comicbookinfo)

    result = migrate_cbz_legacy_metadata(path)

    assert result["migrated"] is True
    assert result["source_formats"] == ["ComicBookInfo", "MetronInfo", "CoMet", "ACBF"]
    assert set(result["removed_formats"]) == {"ComicBookInfo", "acbf", "comet", "metroninfo"}
    with zipfile.ZipFile(path) as archive:
        names = [name.casefold() for name in archive.namelist()]
        assert "comicinfo.xml" in names
        assert "comet.xml" not in names
        assert "sample.acbf" not in names
        assert "metroninfo.xml" not in names
        assert archive.comment == b""
        xml = archive.read("ComicInfo.xml")
        assert b"<Series>Batman</Series>" in xml
        assert b"<Number>2</Number>" in xml
        assert b"<Title>Issue title</Title>" in xml


def test_existing_comicinfo_values_take_precedence(tmp_path: Path) -> None:
    path = tmp_path / "existing.cbz"
    _make_cbz(path, {
        "ComicInfo.xml": b"<ComicInfo><Series>Existing</Series></ComicInfo>",
        "legacy.xml": b"<comet><series>Legacy</series><title>New title</title></comet>",
    })
    migrate_cbz_legacy_metadata(path)
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("ComicInfo.xml")
        assert b"<Series>Existing</Series>" in xml
        assert b"<Title>New title</Title>" in xml


def test_migration_preserves_existing_official_series_and_page_metadata(tmp_path: Path) -> None:
    path = tmp_path / "legacy-with-existing-fields.cbz"
    existing_xml = (
        b'<ComicInfo><Series>Existing</Series>'
        b'<OfficialSeries>Official Existing Name</OfficialSeries>'
        b'<Pages><Page Image="0" Type="FrontCover" ImageSize="1234"/></Pages></ComicInfo>'
    )
    _make_cbz(path, {
        "ComicInfo.xml": existing_xml,
        "legacy.xml": b'<comet xmlns:comet="http://www.denvog.com/comet/"><title>Imported title</title></comet>',
        "pages/001.jpg": b"page",
    })

    result = migrate_cbz_legacy_metadata(path)

    assert result["migrated"] is True
    with zipfile.ZipFile(path) as archive:
        metadata = read_comicinfo_xml(archive.read("ComicInfo.xml"))
    assert metadata["series"] == "Existing"
    assert metadata["official_series"] == "Official Existing Name"
    assert metadata["title"] == "Imported title"
    assert metadata["pages"] == [{"image": 0, "type": "FrontCover", "double_page": False, "image_size": 1234, "image_width": -1, "image_height": -1}]


def test_migration_removes_metroninfo_after_successful_import(tmp_path: Path) -> None:
    path = tmp_path / "metron.cbz"
    metron_xml = b"""<MetronInfo><Series><Name>Batman</Name></Series>
      <Number>12</Number><Summary>Imported summary.</Summary></MetronInfo>"""
    _make_cbz(path, {
        "pages/001.jpg": b"page",
        "MetronInfo.xml": metron_xml,
    })

    result = migrate_cbz_legacy_metadata(path)

    assert result["migrated"] is True
    assert result["source_formats"] == ["MetronInfo"]
    assert "metroninfo" in result["removed_formats"]
    with zipfile.ZipFile(path) as archive:
        names = [name.casefold() for name in archive.namelist()]
        assert "metroninfo.xml" not in names
        comicinfo = archive.read("ComicInfo.xml")
        assert b"<Series>Batman</Series>" in comicinfo
        assert b"<Summary>Imported summary.</Summary>" in comicinfo


def test_migration_streams_retained_members_without_reading_them_whole(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "large-member.cbz"
    payload = b"comic-page-data" * 300_000
    _make_cbz(path, {
        "pages/large.bin": payload,
        "legacy.xml": b"<comet><title>Imported title</title></comet>",
    })

    original_read = zipfile.ZipFile.read

    def reject_full_read(archive: zipfile.ZipFile, name: str | zipfile.ZipInfo, *args: object, **kwargs: object) -> bytes:
        member_name = name.filename if isinstance(name, zipfile.ZipInfo) else name
        if member_name == "pages/large.bin":
            raise AssertionError("retained archive member was read in one allocation")
        return original_read(archive, name, *args, **kwargs)

    monkeypatch.setattr(zipfile.ZipFile, "read", reject_full_read)
    result = migrate_cbz_legacy_metadata(path)

    assert result["migrated"] is True
    with zipfile.ZipFile(path) as archive:
        with archive.open("pages/large.bin") as member:
            copied = bytearray()
            while chunk := member.read(64 * 1024):
                copied.extend(chunk)
        assert bytes(copied) == payload


def test_migration_preserves_original_with_a_hard_link_without_copying(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from archive_manager.services import archive_transaction

    path = tmp_path / "hardlink-rollback.cbz"
    _make_cbz(path, {
        "pages/001.jpg": b"page",
        "legacy.xml": b"<comet><title>Imported title</title></comet>",
    })
    original_link = archive_transaction.os.link
    links: list[tuple[Path, Path]] = []

    def record_link(source: str | Path, destination: str | Path, **kwargs: object) -> None:
        links.append((Path(source), Path(destination)))
        original_link(source, destination, **kwargs)

    monkeypatch.setattr(archive_transaction.os, "link", record_link)
    result = migrate_cbz_legacy_metadata(path)

    assert result["migrated"] is True
    assert len(links) == 1
    assert links[0][0] == path
    assert links[0][1].parent == path.parent
    assert not links[0][1].exists()
    assert list(tmp_path.glob(".archive-manager-rollback-*.cbz")) == []


def test_migration_restores_original_if_staged_install_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "restore-original.cbz"
    original_members = {
        "pages/001.jpg": b"original page",
        "legacy.xml": b"<comet><title>Imported title</title></comet>",
    }
    _make_cbz(path, original_members)
    original_archive = path.read_bytes()
    original_replace = legacy_metadata.os.replace
    calls = 0

    def fail_staged_install(source: str | Path, destination: str | Path) -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise OSError("simulated staged install failure")
        original_replace(source, destination)

    monkeypatch.setattr(legacy_metadata.os, "replace", fail_staged_install)
    with pytest.raises(legacy_metadata.LegacyMetadataError, match="simulated staged install failure"):
        migrate_cbz_legacy_metadata(path)

    assert path.read_bytes() == original_archive
    assert len(list(tmp_path.glob(".*.legacy-migration-rollback-*.cbz"))) == 0
