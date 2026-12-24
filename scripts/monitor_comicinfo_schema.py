#!/usr/bin/env python3
"""Detect upstream stable ComicInfo XSD changes and prepare a review proposal."""
from __future__ import annotations

import hashlib
import json
import re
import urllib.request
import xml.etree.ElementTree as ET

from lxml import etree
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "backend/archive_manager/schemas/comicinfo/manifest.json"
CANDIDATE_ROOT = ROOT / "schema_updates/candidates"
REPORT_PATH = ROOT / "schema_updates/REPORT.md"
PROPOSAL_PATH = ROOT / "schema_updates/proposal.json"
REPOSITORY = "anansi-project/comicinfo"
API_TREE = f"https://api.github.com/repos/{REPOSITORY}/git/trees/main?recursive=1"
RAW_ROOT = f"https://raw.githubusercontent.com/{REPOSITORY}/main/"


def fetch(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "archive-manager-schema-monitor"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def validate_xsd(data: bytes, version: str) -> None:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
    try:
        schema_root = etree.fromstring(data, parser)
        etree.XMLSchema(schema_root)
    except (etree.XMLSyntaxError, etree.XMLSchemaParseError) as exc:
        raise RuntimeError(f"Upstream ComicInfo schema v{version} is not a compilable XSD: {exc}") from exc


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def schema_catalog(data: bytes) -> dict:
    root = ET.fromstring(data)
    ns = {"xs": "http://www.w3.org/2001/XMLSchema"}
    comic = root.find(".//xs:complexType[@name='ComicInfo']/xs:sequence", ns)
    elements = []
    if comic is not None:
        for item in comic.findall("xs:element", ns):
            elements.append({
                "name": item.get("name"),
                "type": item.get("type", "anonymous"),
                "min_occurs": item.get("minOccurs", "1"),
                "max_occurs": item.get("maxOccurs", "1"),
                "default": item.get("default"),
            })
    page_type = root.find(".//xs:complexType[@name='ComicPageInfo']", ns)
    attributes = []
    if page_type is not None:
        for item in page_type.findall("xs:attribute", ns):
            attributes.append({
                "name": item.get("name"),
                "type": item.get("type"),
                "required": item.get("use") == "required",
                "default": item.get("default"),
            })
    enumerations = {}
    for simple in root.findall(".//xs:simpleType", ns):
        values = [entry.get("value") for entry in simple.findall(".//xs:enumeration", ns)]
        if values:
            enumerations[simple.get("name") or "anonymous"] = values
    return {"elements": elements, "page_attributes": attributes, "enumerations": enumerations}


def snake_case(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def main() -> int:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    approved = manifest["approved_write_version"]
    approved_path = ROOT / manifest["approved_schema_path"]
    approved_bytes = approved_path.read_bytes()
    tree = json.loads(fetch(API_TREE))
    stable_paths = {}
    draft_paths = {}
    for entry in tree.get("tree", []):
        path = entry.get("path", "")
        stable_match = re.fullmatch(r"schema/v([0-9]+(?:\.[0-9]+)*)/ComicInfo\.xsd", path)
        draft_match = re.fullmatch(r"drafts/v([0-9]+(?:\.[0-9]+)*)/ComicInfo\.xsd", path)
        if stable_match:
            stable_paths[stable_match.group(1)] = path
        elif draft_match:
            draft_paths[draft_match.group(1)] = path
    if not stable_paths:
        raise RuntimeError("Upstream repository did not expose any stable schema XSD paths")

    latest = max(stable_paths, key=version_key)
    latest_draft = max(draft_paths, key=version_key) if draft_paths else None
    candidates = [
        (version, path, "new stable version")
        for version, path in sorted(stable_paths.items(), key=lambda item: version_key(item[0]))
        if version_key(version) > version_key(approved)
    ]
    approved_path_upstream = stable_paths.get(approved, f"schema/v{approved}/ComicInfo.xsd")
    approved_upstream = fetch(RAW_ROOT + approved_path_upstream)
    if digest(approved_upstream) != digest(approved_bytes):
        candidates.append((approved, approved_path_upstream,
                           "upstream changed the currently approved version"))

    if not candidates and not draft_paths:
        print(f"No schema changes detected. Approved write version remains v{approved}.")
        return 0

    reports = []
    proposal_versions = {}
    for version, upstream_path, reason in candidates:
        content = fetch(RAW_ROOT + upstream_path)
        validate_xsd(content, version)
        target = CANDIDATE_ROOT / f"v{version}" / "ComicInfo.xsd"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        old_catalog = schema_catalog(approved_bytes)
        new_catalog = schema_catalog(content)
        old_elements = {item["name"]: item for item in old_catalog["elements"]}
        new_elements = {item["name"]: item for item in new_catalog["elements"]}
        old_names, new_names = set(old_elements), set(new_elements)
        old_page_attrs = {item["name"]: item for item in old_catalog["page_attributes"]}
        new_page_attrs = {item["name"]: item for item in new_catalog["page_attributes"]}
        old_attrs, new_attrs = set(old_page_attrs), set(new_page_attrs)
        changed_elements = {
            name: {"before": old_elements[name], "after": new_elements[name]}
            for name in sorted(old_names & new_names) if old_elements[name] != new_elements[name]
        }
        changed_page_attributes = {
            name: {"before": old_page_attrs[name], "after": new_page_attrs[name]}
            for name in sorted(old_attrs & new_attrs) if old_page_attrs[name] != new_page_attrs[name]
        }
        changed_enums = {}
        for name in sorted(set(old_catalog["enumerations"]) | set(new_catalog["enumerations"])):
            before = set(old_catalog["enumerations"].get(name, []))
            after = set(new_catalog["enumerations"].get(name, []))
            if before != after:
                changed_enums[name] = {
                    "added": sorted(after - before),
                    "removed": sorted(before - after),
                }
        reports.append({
            "version": version,
            "reason": reason,
            "schema_path": upstream_path,
            "sha256": digest(content),
            "added_elements": sorted(new_names - old_names),
            "removed_elements": sorted(old_names - new_names),
            "added_page_attributes": sorted(new_attrs - old_attrs),
            "removed_page_attributes": sorted(old_attrs - new_attrs),
            "changed_elements": changed_elements,
            "changed_page_attributes": changed_page_attributes,
            "changed_enumerations": changed_enums,
        })
        proposal_versions[version] = {
            "source_schema": upstream_path,
            "sha256": digest(content),
            "proposed_field_mappings": {
                item["name"]: snake_case(item["name"]) for item in new_catalog["elements"]
            },
            "schema_catalog": new_catalog,
        }

    PROPOSAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    PROPOSAL_PATH.write_text(json.dumps({
        "approved_write_version": approved,
        "latest_upstream_stable_version": latest,
        "latest_upstream_draft_version": latest_draft,
        "draft_schema_paths": draft_paths,
        "production_write_version_changed": False,
        "proposals": proposal_versions,
    }, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# ComicInfo schema update report", "",
        f"- Approved production write version: **v{approved}**",
        f"- Latest upstream stable version: **v{latest}**",
        "- Production write version changed automatically: **No**", "",
        "## Detected changes", "",
    ]
    for item in reports:
        lines.extend([
            f"### v{item['version']}: {item['reason']}", "",
            f"- Added elements: {', '.join(item['added_elements']) or 'None'}",
            f"- Removed elements: {', '.join(item['removed_elements']) or 'None'}",
            f"- Added page attributes: {', '.join(item['added_page_attributes']) or 'None'}",
            f"- Removed page attributes: {', '.join(item['removed_page_attributes']) or 'None'}",
            f"- Changed element definitions: {json.dumps(item['changed_elements'], sort_keys=True) if item['changed_elements'] else 'None'}",
            f"- Changed page-attribute definitions: {json.dumps(item['changed_page_attributes'], sort_keys=True) if item['changed_page_attributes'] else 'None'}",
            f"- Changed enumerations: {json.dumps(item['changed_enumerations'], sort_keys=True) if item['changed_enumerations'] else 'None'}",
            f"- Candidate XSD: {CANDIDATE_ROOT.relative_to(ROOT)}/v{item['version']}/ComicInfo.xsd",
            f"- SHA-256: {item['sha256']}", "",
        ])
    if draft_paths:
        lines.extend(["## Draft schemas (informational only)", ""])
        for version, path in sorted(draft_paths.items(), key=lambda item: version_key(item[0])):
            lines.append(f"- v{version}: {path}. Drafts are monitored but are never production write targets.")
        lines.append("")
    lines.extend([
        "## Review requirements", "",
        "This is a proposal only. Review the XSD and generated field catalog, implement or reject model/serializer changes, add compatibility tests, and explicitly update the approved write version only after review.",
        "Candidate schemas are not used for production writes.", "",
    ])
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Prepared schema update proposal for {len(reports)} upstream change(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
