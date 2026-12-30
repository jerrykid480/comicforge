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
    extension_values: dict[str, object] = {}
    for child in root:
        tag = _local_name(child.tag).casefold()
        if tag == "pages":
            values["pages"] = _parse_pages(child)
            continue
        field = by_tag.get(tag)
        if field:
            value = "".join(child.itertext()).strip() or None
            if field in READ_ONLY_EXTENSION_TAGS:
                extension_values[field] = value
            else:
                values[field] = value
    normalized = normalize_comicinfo_metadata(values)
    normalized.update(extension_values)
    return normalized


def _validate_scalar(field: str, value: object, *, validate: bool) -> str:
    if not isinstance(value, (str, int, float, Decimal)):
        raise ComicInfoXmlError(f"ComicInfo field {field} must be a string or number")
    if isinstance(value, bool):
        raise ComicInfoXmlError(f"ComicInfo field {field} must be a string or number")
    text = str(value).strip()
    numeric_rule = NUMERIC_RULES.get(field)
    if numeric_rule:
        try:
            number = int(text)
        except ValueError as exc:
            if validate:
                raise ComicInfoXmlError(f"ComicInfo field {field} must be an integer") from exc
            return text
        if numeric_rule.get("minimum") is not None and number < numeric_rule["minimum"]:
            if validate:
                raise ComicInfoXmlError(f"ComicInfo {field} must be at least {numeric_rule['minimum']}")
            return text
        if numeric_rule.get("maximum") is not None and number > numeric_rule["maximum"]:
            if validate:
                raise ComicInfoXmlError(f"ComicInfo {field} must be at most {numeric_rule['maximum']}")
            return text
        return str(number)
    allowed = ENUM_FIELDS.get(field)
    if allowed and text not in allowed and validate:
        raise ComicInfoXmlError(f"ComicInfo {FIELD_TAGS[field]} is not a recognized ComicInfo v2.0 value")
    decimal_rule = DECIMAL_RULES.get(field)
    if decimal_rule:
        try:
            rating = Decimal(text)
        except InvalidOperation as exc:
            if validate:
                raise ComicInfoXmlError(f"ComicInfo {FIELD_TAGS[field]} must be a decimal") from exc
            return text
        if not rating.is_finite():
            if validate:
                raise ComicInfoXmlError(f"ComicInfo {FIELD_TAGS[field]} must be between {decimal_rule['minimum']} and {decimal_rule['maximum']}")
            return text
        outside_rating_range = (
            rating < Decimal(decimal_rule["minimum"])
            or rating > Decimal(decimal_rule["maximum"])
        )
        if outside_rating_range:
            if validate:
                raise ComicInfoXmlError(f"ComicInfo {FIELD_TAGS[field]} must be between {decimal_rule['minimum']} and {decimal_rule['maximum']}")
            return text
        if max(0, -rating.as_tuple().exponent) > decimal_rule["max_decimal_places"]:
            if validate:
                raise ComicInfoXmlError(f"ComicInfo {FIELD_TAGS[field]} must have at most {decimal_rule['max_decimal_places']} decimals")
            return text
        return format(rating, "f")
    return text


def normalize_comicinfo_metadata(
    value: object, *, validate: bool = False,
) -> dict[str, object | None]:
    """Return supported ComicInfo values in their canonical application form.

    Inspection uses non-blocking normalization so invalid legacy values remain
    visible alongside the schema-validation result. Serialization and save
    verification enable strict validation at this same normalization boundary.
    """
    if not isinstance(value, dict):
        raise ComicInfoXmlError("ComicInfo metadata must be an object")
    known_fields = set(FIELD_TAGS) | {"pages"}
    unsupported = set(value) - known_fields
    if unsupported:
        raise ComicInfoXmlError(f"Unsupported ComicInfo field: {sorted(unsupported)[0]}")

    normalized: dict[str, object | None] = {}
    for field, raw_value in value.items():
        if field == "pages":
            normalized[field] = None if raw_value is None else normalize_comicinfo_pages(raw_value)
        elif raw_value is None or (isinstance(raw_value, str) and not raw_value.strip()):
            normalized[field] = None
        else:
            normalized[field] = _validate_scalar(field, raw_value, validate=validate)
    return normalized


def normalize_comicinfo_pages(value: object) -> list[dict[str, object]]:
    """Validate and normalize page records to the values preserved in ComicInfo.xml."""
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
        # These values are the defaults declared by ComicInfo v2.0. Keep them
        # in the canonical record even when XML omits the corresponding attrs.
        normalized: dict[str, object] = {
            "image": image,
            "type": "Story",
            "double_page": False,
            "image_size": 0,
            "image_width": -1,
            "image_height": -1,
        }
        page_type = page.get("type", "Story")
        if not isinstance(page_type, str):
            raise ComicInfoXmlError("Page Type contains an unsupported ComicInfo page type")
        page_type = " ".join(page_type.split()) or "Story"
        if any(token not in PAGE_TYPES for token in page_type.split()):
            raise ComicInfoXmlError("Page Type contains an unsupported ComicInfo page type")
        normalized["type"] = page_type
        double_page = page.get("double_page", False)
        if double_page is not None and not isinstance(double_page, bool):
            raise ComicInfoXmlError("Page DoublePage must be a boolean")
        normalized["double_page"] = double_page if double_page is not None else False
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
                if page[key].strip():
                    normalized[key] = page[key]
        result.append(normalized)
    return result


def serialize_comicinfo_xml(metadata: dict[str, object | None]) -> bytes:
    """Serialize the complete current editor metadata state into a new v2.0 document.

    This function deliberately accepts values only. It never opens, parses, or
    merges an existing ComicInfo.xml document. Missing, None, and blank scalar
    values are omitted from the newly generated document.
    """
    normalized = normalize_comicinfo_metadata(metadata, validate=True)
    root = StdElementTree.Element("ComicInfo")

    for field, tag_name in FIELD_TAGS.items():
        value = normalized.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            continue
        element = StdElementTree.Element(tag_name)
        element.text = str(value) if value else None
        root.append(element)

    pages = normalized.get("pages")
    if isinstance(pages, list) and pages:
            pages_element = StdElementTree.Element("Pages")
            for page in pages:
                page_element = StdElementTree.Element("Page")
                page_element.set("Image", str(page["image"]))
                if page["type"] != "Story":
                    page_element.set("Type", str(page["type"]))
                if page["double_page"] is not False:
                    page_element.set("DoublePage", "true")
                for key, attribute, default in (
                    ("image_size", "ImageSize", 0),
                    ("image_width", "ImageWidth", -1),
                    ("image_height", "ImageHeight", -1),
                    ("key", "Key", ""),
                    ("bookmark", "Bookmark", ""),
                ):
                    if page.get(key, default) != default:
                        page_element.set(attribute, str(page[key]))
                pages_element.append(page_element)
            root.append(pages_element)

    order = {tag.casefold(): index for index, tag in enumerate(FIELD_TAGS.values())}
    order["pages"] = order["agerating"] + 0.5
    root[:] = sorted(
        list(root),
        key=lambda child: order.get(_local_name(child.tag).casefold(), len(order)),
    )

    result = StdElementTree.tostring(
        root, encoding="utf-8", xml_declaration=True, short_empty_elements=True
    )
    try:
        validate_comicinfo_xml(result, "2.0")
    except SchemaValidationError as exc:
        raise ComicInfoXmlError(f"ComicInfo.xml does not conform to schema v2.0: {exc}") from exc
    return result
