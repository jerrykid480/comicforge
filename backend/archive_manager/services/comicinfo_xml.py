"""ComicInfo.xml parsing and clean v2.0 serialization.

Legacy files are readable, but every metadata save emits only supported stable
v2.0 elements and attributes. Unknown and draft-only data is discarded.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree as StdElementTree
from defusedxml import ElementTree

from archive_manager.services.comicinfo_schema import SchemaValidationError, validate_comicinfo_xml

MAX_COMICINFO_BYTES = 2 * 1024 * 1024
FIELD_TAGS = {
    "title": "Title", "series": "Series", "issue_number": "Number",
    "count": "Count", "volume": "Volume", "alternate_series": "AlternateSeries",
    "alternate_number": "AlternateNumber", "alternate_count": "AlternateCount",
    "summary": "Summary", "notes": "Notes", "year": "Year", "month": "Month",
    "day": "Day", "writer": "Writer", "penciller": "Penciller", "inker": "Inker",
    "colorist": "Colorist", "letterer": "Letterer", "cover_artist": "CoverArtist",
    "editor": "Editor", "publisher": "Publisher", "imprint": "Imprint",
    "genre": "Genre", "web": "Web", "page_count": "PageCount",
    "language": "LanguageISO", "format": "Format", "black_and_white": "BlackAndWhite",
    "manga": "Manga", "characters": "Characters", "teams": "Teams",
    "locations": "Locations", "scan_information": "ScanInformation",
    "story_arc": "StoryArc", "series_group": "SeriesGroup", "age_rating": "AgeRating",
    "community_rating": "CommunityRating", "main_character_or_team": "MainCharacterOrTeam",
    "review": "Review",
}
READ_ONLY_EXTENSION_TAGS = {"gtin": "GTIN", "story_arc_number": "StoryArcNumber"}
PAGE_TYPES = {"FrontCover", "InnerCover", "Roundup", "Story", "Advertisement",
              "Editorial", "Letters", "Preview", "BackCover", "Other", "Deleted"}
YES_NO = {"Unknown", "No", "Yes"}
MANGA = {"Unknown", "No", "Yes", "YesAndRightToLeft"}
AGE_RATINGS = {"Unknown", "Adults Only 18+", "Early Childhood", "Everyone",
               "Everyone 10+", "G", "Kids to Adults", "M", "MA15+", "Mature 17+",
               "PG", "R18+", "Rating Pending", "Teen", "X18+"}


class ComicInfoXmlError(ValueError):
    """Raised when ComicInfo XML cannot be safely parsed or updated."""


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _parse(xml_bytes: bytes):
    if len(xml_bytes) > MAX_COMICINFO_BYTES:
        raise ComicInfoXmlError("ComicInfo.xml exceeds the 2 MiB safety limit")
    try:
        root = ElementTree.fromstring(xml_bytes, forbid_dtd=True,
                                      forbid_entities=True, forbid_external=True)
    except Exception as exc:
        detail = str(exc)
        if any(token in type(exc).__name__.casefold() for token in ("dtdforbidden", "entitiesforbidden", "externalreferenceforbidden")):
            detail = f"prohibited DTD or entity declaration: {detail}"
        raise ComicInfoXmlError(f"ComicInfo.xml is not valid XML: {detail}") from exc
    if _local_name(root.tag).casefold() != "comicinfo":
        raise ComicInfoXmlError("XML root element must be ComicInfo")
    return root


def _parse_pages(element) -> list[dict[str, object]]:
    pages = []
    for child in element:
        if _local_name(child.tag).casefold() != "page":
            continue
        attrs = child.attrib
        try:
            image = int(attrs["Image"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ComicInfoXmlError("ComicInfo Page requires an integer Image attribute") from exc
        page: dict[str, object] = {"image": image}
        if "Type" in attrs:
            page["type"] = attrs["Type"]
        if "DoublePage" in attrs:
            page["double_page"] = attrs["DoublePage"].casefold() in {"true", "1"}
        for attr, key in (("ImageSize", "image_size"), ("ImageWidth", "image_width"),
                          ("ImageHeight", "image_height")):
            if attr in attrs:
                try:
                    page[key] = int(attrs[attr])
                except ValueError as exc:
                    raise ComicInfoXmlError(f"ComicInfo Page {attr} must be an integer") from exc
        for attr, key in (("Key", "key"), ("Bookmark", "bookmark")):
            if attr in attrs:
                page[key] = attrs[attr]
        pages.append(page)
    return pages


def read_comicinfo_xml(xml_bytes: bytes) -> dict[str, object]:
    """Read normalized v2.0 metadata plus recognized draft extensions."""
    root = _parse(xml_bytes)
    by_tag = {tag.casefold(): field for field, tag in FIELD_TAGS.items()}
    by_tag.update({tag.casefold(): field for field, tag in READ_ONLY_EXTENSION_TAGS.items()})
    values: dict[str, object] = {}
    for child in root:
        tag = _local_name(child.tag).casefold()
        if tag == "pages":
            values["pages"] = _parse_pages(child)
            continue
        field = by_tag.get(tag)
        if field:
            value = "".join(child.itertext()).strip()
            values[field] = value or None
    return values


def _validate_scalar(field: str, value: object) -> str:
    if not isinstance(value, (str, int, float, Decimal)):
        raise ComicInfoXmlError(f"ComicInfo field {field} must be a string or number")
    text = str(value)
    if field in {"count", "volume", "alternate_count", "year", "month", "day", "page_count"}:
        try:
            number = int(text)
        except ValueError as exc:
            raise ComicInfoXmlError(f"ComicInfo field {field} must be an integer") from exc
        if field == "month" and not 1 <= number <= 12:
            raise ComicInfoXmlError("ComicInfo month must be between 1 and 12")
        if field == "day" and not 1 <= number <= 31:
            raise ComicInfoXmlError("ComicInfo day must be between 1 and 31")
        if field == "page_count" and number < 0:
            raise ComicInfoXmlError("ComicInfo page_count cannot be negative")
        return str(number)
    if field == "black_and_white" and text not in YES_NO:
        raise ComicInfoXmlError("BlackAndWhite must be Unknown, No, or Yes")
    if field == "manga" and text not in MANGA:
        raise ComicInfoXmlError("Manga must be Unknown, No, Yes, or YesAndRightToLeft")
    if field == "age_rating" and text not in AGE_RATINGS:
        raise ComicInfoXmlError("AgeRating is not a recognized ComicInfo v2.0 value")
    if field == "community_rating":
        try:
            rating = Decimal(text)
        except InvalidOperation as exc:
            raise ComicInfoXmlError("CommunityRating must be a decimal from 0 to 5") from exc
        if rating < 0 or rating > 5 or max(0, -rating.as_tuple().exponent) > 2:
            raise ComicInfoXmlError("CommunityRating must be between 0 and 5 with at most 2 decimals")
    return text


def _validate_pages(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        raise ComicInfoXmlError("ComicInfo pages must be a list of page objects")
    result, seen = [], set()
    for page in value:
        if not isinstance(page, dict):
            raise ComicInfoXmlError("Each ComicInfo page must be an object")
        image = page.get("image")
        if isinstance(image, bool) or not isinstance(image, int) or image < 0 or image in seen:
            raise ComicInfoXmlError("Page image indexes must be unique non-negative integers")
        seen.add(image)
        normalized: dict[str, object] = {"image": image}
        page_type = page.get("type", "")
        if not isinstance(page_type, str) or (page_type and any(t not in PAGE_TYPES for t in page_type.split())):
            raise ComicInfoXmlError("Page Type contains an unsupported ComicInfo page type")
        if page_type:
            normalized["type"] = page_type
        double_page = page.get("double_page")
        if double_page is not None:
            if not isinstance(double_page, bool):
                raise ComicInfoXmlError("Page DoublePage must be a boolean")
            normalized["double_page"] = double_page
        for key in ("image_size", "image_width", "image_height"):
            if key in page:
                number = page[key]
                if isinstance(number, bool) or not isinstance(number, int):
                    raise ComicInfoXmlError(f"Page {key} must be an integer")
                normalized[key] = number
        for key in ("key", "bookmark"):
            if key in page:
                if not isinstance(page[key], str):
                    raise ComicInfoXmlError(f"Page {key} must be text")
                normalized[key] = page[key]
        result.append(normalized)
    return result


def _insert_in_schema_order(root, element, tag_name: str) -> None:
    order = {tag.casefold(): index for index, tag in enumerate(FIELD_TAGS.values())}
    order["pages"] = order["agerating"] + 1
    target = order.get(tag_name.casefold())
    if target is None:
        root.append(element)
        return
    for index, child in enumerate(list(root)):
        existing = order.get(_local_name(child.tag).casefold())
        if existing is not None and existing >= target:
            root.insert(index, element)
            return
    root.append(element)


def update_comicinfo_xml(xml_bytes: bytes, updates: dict[str, object | None]) -> bytes:
    """Update known fields and serialize a clean stable ComicInfo v2.0 document.

Recognized fields not included in ``updates`` retain their existing values.
Unknown elements, root attributes, draft-only extensions, and unsupported
attributes are discarded as part of the save.
"""
    root = _parse(xml_bytes)
    namespace = root.tag[1:].split("}", 1)[0] if root.tag.startswith("{") else ""
    known_fields = dict(FIELD_TAGS)
    known_fields["pages"] = "Pages"
    for field, value in updates.items():
        if field not in known_fields:
            raise ComicInfoXmlError(f"Unsupported ComicInfo field: {field}")
        tag_name = known_fields[field]
        qualified_tag = f"{{{namespace}}}{tag_name}" if namespace else tag_name
        matches = [child for child in list(root)
                   if _local_name(child.tag).casefold() == tag_name.casefold()]
        # An explicit null or whitespace-only string means the user cleared
        # this field. Remove the XML element rather than emitting an empty
        # element (which is invalid for numeric and enumerated fields).
        # None means the caller did not provide this field. An explicit
        # empty string means the user cleared it and should remove its element.
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            if len(matches) > 1:
                raise ComicInfoXmlError(f"ComicInfo.xml contains duplicate {tag_name} elements")
            for match in matches:
                root.remove(match)
            continue
        if len(matches) > 1:
            raise ComicInfoXmlError(f"ComicInfo.xml contains duplicate {tag_name} elements")
        element = matches[0] if matches else StdElementTree.Element(qualified_tag)
        if field == "pages":
            pages = _validate_pages(value)
            existing_pages = {}
            unknown_children = []
            for child in list(element):
                if _local_name(child.tag).casefold() == "page":
                    try:
                        existing_pages[int(child.attrib.get("Image"))] = child
                    except (TypeError, ValueError):
                        unknown_children.append(child)
                else:
                    unknown_children.append(child)
            for child in list(element):
                element.remove(child)
            page_tag = f"{{{namespace}}}Page" if namespace else "Page"
            for page in pages:
                page_element = existing_pages.get(int(page["image"]))
                if page_element is None:
                    page_element = StdElementTree.Element(page_tag)
                page_element.set("Image", str(page["image"]))
                if "type" in page:
                    page_element.set("Type", str(page["type"]))
                else:
                    page_element.attrib.pop("Type", None)
                if "double_page" in page:
                    page_element.set("DoublePage", "true" if page["double_page"] else "false")
                else:
                    page_element.attrib.pop("DoublePage", None)
                for key, attr in (("image_size", "ImageSize"), ("key", "Key"),
                                  ("bookmark", "Bookmark"), ("image_width", "ImageWidth"),
                                  ("image_height", "ImageHeight")):
                    if key in page:
                        page_element.set(attr, str(page[key]))
                    elif attr in page_element.attrib:
                        del page_element.attrib[attr]
                element.append(page_element)
            for child in unknown_children:
                element.append(child)
        else:
            text = _validate_scalar(field, value)
            element.text = text if text else None
        if not matches:
            _insert_in_schema_order(root, element, tag_name)
    # A save is a normalization boundary: retain only stable v2.0 fields.
    root.attrib.clear()
    allowed_tags = {tag.casefold() for tag in FIELD_TAGS.values()} | {"pages"}
    for child in list(root):
        child_name = _local_name(child.tag).casefold()
        if child_name not in allowed_tags:
            root.remove(child)
            continue
        if child_name == "pages":
            for page_element in list(child):
                if _local_name(page_element.tag).casefold() != "page":
                    child.remove(page_element)
                    continue
                allowed_attributes = {"image", "type", "doublepage", "imagesize",
                                      "imagewidth", "imageheight", "key", "bookmark"}
                for attribute in list(page_element.attrib):
                    if attribute.casefold() not in allowed_attributes:
                        del page_element.attrib[attribute]
                # Legacy ComicInfo files may contain Python-style booleans
                # such as "False". XML Schema boolean values are lowercase
                # true/false (or 1/0), so normalize retained page attributes
                # even when the Pages field itself was not edited.
                for attribute in list(page_element.attrib):
                    if attribute.casefold() == "doublepage":
                        raw_value = page_element.attrib[attribute].strip().casefold()
                        if raw_value in {"true", "1"}:
                            page_element.set(attribute, "true")
                        elif raw_value in {"false", "0"}:
                            page_element.set(attribute, "false")
                        else:
                            raise ComicInfoXmlError(
                                "Page DoublePage must be true, false, 1, or 0"
                            )

    # Normalize retained fields into the exact sequence required by v2.0.
    order = {tag.casefold(): index for index, tag in enumerate(FIELD_TAGS.values())}
    order["pages"] = order["agerating"] + 0.5
    seen = set()
    for child in list(root):
        name = _local_name(child.tag).casefold()
        if name in seen:
            raise ComicInfoXmlError(f"ComicInfo.xml contains duplicate {name} elements")
        seen.add(name)
    root[:] = sorted(
        list(root),
        key=lambda child: order.get(_local_name(child.tag).casefold(), len(order)),
    )

    result = StdElementTree.tostring(root, encoding="utf-8", xml_declaration=True,
                                     short_empty_elements=True)
    _parse(result)
    try:
        validate_comicinfo_xml(result, "2.0")
    except SchemaValidationError as exc:
        raise ComicInfoXmlError(f"ComicInfo.xml does not conform to schema v2.0: {exc}") from exc
    return result
