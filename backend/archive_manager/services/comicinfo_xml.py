"""ComicInfo.xml parsing and clean v2.0 serialization.

Legacy files are readable, but every metadata save emits only supported stable
v2.0 elements and attributes. Unknown and draft-only data is discarded.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree as StdElementTree
from defusedxml import ElementTree

from archive_manager.services.comicinfo_schema import SchemaValidationError, validate_comicinfo_xml
from archive_manager.services.metadata_contract import DECIMAL_RULES, ENUM_FIELDS, FIELD_TAGS, NUMERIC_RULES, PAGE_TYPES, READ_ONLY_EXTENSION_TAGS

MAX_COMICINFO_BYTES = 2 * 1024 * 1024

YES_NO = set(ENUM_FIELDS["black_and_white"])
MANGA = set(ENUM_FIELDS["manga"])
AGE_RATINGS = set(ENUM_FIELDS["age_rating"])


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
        attrs: dict[str, str] = {}
        for raw_name, raw_value in child.attrib.items():
            name = raw_name.casefold()
            if name in attrs:
                raise ComicInfoXmlError(f"ComicInfo Page contains duplicate {raw_name} attributes")
            attrs[name] = raw_value
        try:
            image = int(attrs["image"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ComicInfoXmlError("ComicInfo Page requires an integer Image attribute") from exc
        page: dict[str, object] = {"image": image}
        if "type" in attrs:
            page["type"] = attrs["type"]
        if "doublepage" in attrs:
            raw_boolean = attrs["doublepage"].strip().casefold()
            if raw_boolean not in {"true", "false", "1", "0"}:
                raise ComicInfoXmlError("Page DoublePage must be true, false, 1, or 0")
            page["double_page"] = raw_boolean in {"true", "1"}
        for attr, key in (("imagesize", "image_size"), ("imagewidth", "image_width"),
                          ("imageheight", "image_height")):
            if attr in attrs:
                try:
                    page[key] = int(attrs[attr])
                except ValueError as exc:
                    raise ComicInfoXmlError(f"ComicInfo Page {attr} must be an integer") from exc
        for attr, key in (("key", "key"), ("bookmark", "bookmark")):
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
    numeric_rule = NUMERIC_RULES.get(field)
    if numeric_rule:
        try:
            number = int(text)
        except ValueError as exc:
            raise ComicInfoXmlError(f"ComicInfo field {field} must be an integer") from exc
        if numeric_rule.get("minimum") is not None and number < numeric_rule["minimum"]:
            raise ComicInfoXmlError(f"ComicInfo {field} must be at least {numeric_rule['minimum']}")
        if numeric_rule.get("maximum") is not None and number > numeric_rule["maximum"]:
            raise ComicInfoXmlError(f"ComicInfo {field} must be at most {numeric_rule['maximum']}")
        return str(number)
    allowed = ENUM_FIELDS.get(field)
    if allowed and text not in allowed:
        raise ComicInfoXmlError(f"ComicInfo {FIELD_TAGS[field]} is not a recognized ComicInfo v2.0 value")
    decimal_rule = DECIMAL_RULES.get(field)
    if decimal_rule:
        try:
            rating = Decimal(text)
        except InvalidOperation as exc:
            raise ComicInfoXmlError(f"ComicInfo {FIELD_TAGS[field]} must be a decimal") from exc
        if rating < Decimal(decimal_rule["minimum"]) or rating > Decimal(decimal_rule["maximum"]):
            raise ComicInfoXmlError(f"ComicInfo {FIELD_TAGS[field]} must be between {decimal_rule['minimum']} and {decimal_rule['maximum']}")
        if max(0, -rating.as_tuple().exponent) > decimal_rule["max_decimal_places"]:
            raise ComicInfoXmlError(f"ComicInfo {FIELD_TAGS[field]} must have at most {decimal_rule['max_decimal_places']} decimals")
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


def update_comicinfo_xml(xml_bytes: bytes, updates: dict[str, object | None]) -> bytes:
    """Apply updates and build a brand-new canonical ComicInfo v2.0 document.

    Existing XML is parsed into normalized values only. No source XML elements,
    attributes, namespaces, ordering, or formatting are carried into the output.
    Recognized values not included in updates are retained.
    """
    source_root = _parse(xml_bytes)
    known_fields = dict(FIELD_TAGS)
    known_fields["pages"] = "Pages"

    # Reject ambiguous duplicate supported fields before converting the source
    # document to a dictionary, where duplicate values would otherwise collapse.
    recognized_tags = {tag.casefold() for tag in known_fields.values()}
    seen: set[str] = set()
    for child in source_root:
        name = _local_name(child.tag).casefold()
        if name in recognized_tags:
            if name in seen:
                label = next((tag for tag in known_fields.values() if tag.casefold() == name), name)
                raise ComicInfoXmlError(f"ComicInfo.xml contains duplicate {label} elements")
            seen.add(name)

    values = read_comicinfo_xml(xml_bytes)
    for field, value in updates.items():
        if field not in known_fields:
            raise ComicInfoXmlError(f"Unsupported ComicInfo field: {field}")
        # None means no change. Empty text explicitly clears a field.
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            values.pop(field, None)
        else:
            values[field] = value

    namespace = source_root.tag[1:].split("}", 1)[0] if source_root.tag.startswith("{") else ""
    def qualified(name: str) -> str:
        return f"{{{namespace}}}{name}" if namespace else name

    root = StdElementTree.Element(qualified("ComicInfo"))

    # Build every supported scalar field from normalized values, never by
    # reusing or modifying an Element from the source document.
    for field, tag_name in FIELD_TAGS.items():
        value = values.get(field)
        if value is None:
            continue
        element = StdElementTree.Element(qualified(tag_name))
        text = _validate_scalar(field, value)
        element.text = text if text else None
        root.append(element)

    pages_value = values.get("pages")
    if pages_value is not None:
        pages = _validate_pages(pages_value)
        pages_element = StdElementTree.Element(qualified("Pages"))
        for page in pages:
            page_element = StdElementTree.Element(qualified("Page"))
            page_element.set("Image", str(page["image"]))
            if "type" in page:
                page_element.set("Type", str(page["type"]))
            if "double_page" in page:
                page_element.set("DoublePage", "true" if page["double_page"] else "false")
            for key, attribute in (
                ("image_size", "ImageSize"), ("image_width", "ImageWidth"),
                ("image_height", "ImageHeight"), ("key", "Key"),
                ("bookmark", "Bookmark"),
            ):
                if key in page:
                    page_element.set(attribute, str(page[key]))
            pages_element.append(page_element)
        root.append(pages_element)

    # Pages belongs immediately after AgeRating in the pinned v2.0 sequence.
    order = {tag.casefold(): index for index, tag in enumerate(FIELD_TAGS.values())}
    order["pages"] = order["agerating"] + 0.5
    root[:] = sorted(
        list(root),
        key=lambda child: order.get(_local_name(child.tag).casefold(), len(order)),
    )

    result = StdElementTree.tostring(
        root, encoding="utf-8", xml_declaration=True, short_empty_elements=True
    )
    _parse(result)
    try:
        validate_comicinfo_xml(result, "2.0")
    except SchemaValidationError as exc:
        raise ComicInfoXmlError(f"ComicInfo.xml does not conform to schema v2.0: {exc}") from exc
    return result
