"""Pinned upstream XSD validation for ComicInfo output."""
from __future__ import annotations

from functools import lru_cache
from importlib.resources import files

from lxml import etree


COMICINFO_SCHEMA_VERSION = "2.0"


class SchemaValidationError(ValueError):
    """Raised when ComicInfo XML does not satisfy the selected XSD."""


@lru_cache(maxsize=4)
def _compiled_schema(version: str) -> etree.XMLSchema:
    if not version.replace(".", "").isdigit():
        raise SchemaValidationError(f"Unsupported ComicInfo schema version: {version}")
    resource = files("archive_manager").joinpath("schemas", "comicinfo", f"v{version}", "ComicInfo.xsd")
    try:
        parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
        return etree.XMLSchema(etree.parse(str(resource), parser))
    except (OSError, etree.XMLSyntaxError, etree.XMLSchemaParseError) as exc:
        raise SchemaValidationError(f"Unable to load pinned ComicInfo schema v{version}: {exc}") from exc


def validate_comicinfo_xml(xml_bytes: bytes, version: str = COMICINFO_SCHEMA_VERSION) -> None:
    """Validate XML against a repository-pinned schema, never a network resource."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
    try:
        document = etree.fromstring(xml_bytes, parser)
        # OfficialSeries and OfficialIssue are narrowly supported ComicForge
        # extensions, not fields in the upstream ComicInfo v2.0 XSD. Validate
        # the standard document after removing only these recognized elements.
        for extension_tag in ("OfficialSeries", "OfficialIssue"):
            extension_elements = [
                child for child in document
                if etree.QName(child).localname.casefold() == extension_tag.casefold()
            ]
            if len(extension_elements) > 1:
                raise SchemaValidationError(
                    f"ComicInfo.xml contains duplicate {extension_tag} elements"
                )
            if any(len(child) or child.attrib for child in extension_elements):
                raise SchemaValidationError(f"{extension_tag} must contain plain text")
            for child in extension_elements:
                document.remove(child)
        _compiled_schema(version).assertValid(document)
    except (etree.XMLSyntaxError, etree.DocumentInvalid) as exc:
        detail = str(exc.error_log.last_error) if getattr(exc, "error_log", None) else str(exc)
        raise SchemaValidationError(detail) from exc
