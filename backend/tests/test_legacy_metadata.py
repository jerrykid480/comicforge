from __future__ import annotations

import json
import zipfile
from pathlib import Path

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


def test_migration_writes_comicinfo_and_removes_legacy_formats(tmp_path: Path) -> None:
    path = tmp_path / "sample.cbz"
    comicbookinfo = json.dumps({
        "ComicBookInfo/1.0": {"series": "Batman", "issue": 2}
    }).encode()
    _make_cbz(path, {
        "pages/001.jpg": b"page",
        "CoMet.xml": b"<comet><title>Issue title</title><publisher>DC</publisher></comet>",
        "sample.acbf": b'<ACBF xmlns="http://www.acbf.info/xml/acbf/1.1"><meta-data><book-info><book-title>Ignored title</book-title></book-info></meta-data><body/><data/></ACBF>',
    }, comicbookinfo)

    result = migrate_cbz_legacy_metadata(path)

    assert result["migrated"] is True
    assert set(result["removed_formats"]) == {"ComicBookInfo", "acbf", "comet"}
    with zipfile.ZipFile(path) as archive:
        names = [name.casefold() for name in archive.namelist()]
        assert "comicinfo.xml" in names
        assert "comet.xml" not in names
        assert "sample.acbf" not in names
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


def test_migration_retains_metroninfo_after_import(tmp_path: Path) -> None:
    path = tmp_path / "metron.cbz"
    metron_xml = b"""<MetronInfo><Series><Name>Batman</Name></Series>
      <Number>12</Number><Summary>Imported summary.</Summary></MetronInfo>"""
    _make_cbz(path, {
        "pages/001.jpg": b"page",
        "MetronInfo.xml": metron_xml,
    })

    result = migrate_cbz_legacy_metadata(path)

    assert result["migrated"] is True
    assert "metroninfo" not in result["removed_formats"]
    with zipfile.ZipFile(path) as archive:
        assert archive.read("MetronInfo.xml") == metron_xml
        assert b"<Series>Batman</Series>" in archive.read("ComicInfo.xml")
        assert b"<Summary>Imported summary.</Summary>" in archive.read("ComicInfo.xml")
