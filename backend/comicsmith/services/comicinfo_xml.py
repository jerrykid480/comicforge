"""Safe, loss-minimizing ComicInfo.xml updates.

Unknown elements, attributes, namespaces, comments, and processing instructions
are retained where ElementTree supports them. Only explicitly supplied fields
are changed. None means leave the existing value untouched; an empty string
clears the element text.
"""
from __future__ import annotations

from xml.etree import ElementTree as StdElementTree

from defusedxml import ElementTree

MAX_COMICINFO_BYTES = 2 * 1024 * 1024

FIELD_TAGS = {
    "series": "Series",
    "issue_number": "Number",
    "title": "Title",
    "publisher": "Publisher",
    "year": "Year",
    "month": "Month",
    "day": "Day",
    "volume": "Volume",
    "count": "Count",
    "writer": "Writer",
    "penciller": "Penciller",
    "inker": "Inker",
    "colorist": "Colorist",
    "letterer": "Letterer",
    "cover_artist": "CoverArtist",
    "editor": "Editor",
    "summary": "Summary",
    "genre": "Genre",
    "format": "Format",
    "age_rating": "AgeRating",
    "language": "LanguageISO",
    "web": "Web",
    "characters": "Characters",
    "teams": "Teams",
    "locations": "Locations",
    "story_arc": "StoryArc",
    "series_group": "SeriesGroup",
    "notes": "Notes",
    "isbn": "ISBN",
    "gtin": "GTIN",
    "imprint": "Imprint",
    "scan_information": "ScanInformation",
}


class ComicInfoXmlError(ValueError):
    """Raised when ComicInfo XML cannot be safely updated."""


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _parse(xml_bytes: bytes):
    if len(xml_bytes) > MAX_COMICINFO_BYTES:
        raise ComicInfoXmlError("ComicInfo.xml exceeds the 2 MiB safety limit")
    try:
        root = ElementTree.fromstring(
            xml_bytes,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except Exception as exc:
        raise ComicInfoXmlError(f"ComicInfo.xml is not safe, valid XML: {exc}") from exc
    if _local_name(root.tag).casefold() != "comicinfo":
        raise ComicInfoXmlError("XML root element must be ComicInfo")
    return root


def update_comicinfo_xml(xml_bytes: bytes, updates: dict[str, object | None]) -> bytes:
    """Update selected normalized fields while retaining unrecognized XML."""
    root = _parse(xml_bytes)
    namespace = root.tag[1:].split("}", 1)[0] if root.tag.startswith("{") else ""
    known_fields = {key: tag for key, tag in FIELD_TAGS.items()}

    for field, value in updates.items():
        if field not in known_fields:
            raise ComicInfoXmlError(f"Unsupported ComicInfo field: {field}")
        if value is None:
            continue
        if not isinstance(value, (str, int, float)):
            raise ComicInfoXmlError(f"ComicInfo field {field} must be a string or number")

        tag_name = known_fields[field]
        qualified_tag = f"{{{namespace}}}{tag_name}" if namespace else tag_name
        matches = [
            child for child in list(root)
            if _local_name(child.tag).casefold() == tag_name.casefold()
        ]
        if len(matches) > 1:
            raise ComicInfoXmlError(f"ComicInfo.xml contains duplicate {tag_name} elements")
        element = matches[0] if matches else StdElementTree.SubElement(root, qualified_tag)
        text = str(value)
        element.text = text if text else None

    result = StdElementTree.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
        short_empty_elements=True,
    )
    _parse(result)
    return result
