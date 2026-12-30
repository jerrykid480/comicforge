"""Read legacy comic metadata and migrate it into ComicInfo v2.0."""

from __future__ import annotations

import copy
import json
import os
import shutil
import tempfile
import zipfile
from datetime import date
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from defusedxml import ElementTree as SafeET

from archive_manager.services.archive_safety import validate_archive_entries
from archive_manager.services.archive_transaction import install_staged_archive
from archive_manager.services.archive_entries import archive_member_path, comicinfo_entries
from archive_manager.services.comicinfo_xml import (
    ComicInfoXmlError,
    read_comicinfo_xml,
    serialize_comicinfo_xml,
)
from archive_manager.services.archive_inspector import inspect_cbz


MAX_LEGACY_METADATA_BYTES = 2 * 1024 * 1024
COMICBOOKINFO_KEY = "ComicBookInfo/1.0"

# ComicInfo.LanguageISO is an ISO 639-2/B language code. Common display names
# found in older ComicBookInfo and ACBF files are normalized here.
LANGUAGE_CODES = {
    "english": "eng", "eng": "eng", "en": "eng",
    "japanese": "jpn", "jpn": "jpn", "ja": "jpn",
    "french": "fre", "fra": "fre", "fre": "fre", "fr": "fre",
    "german": "ger", "deu": "ger", "ger": "ger", "de": "ger",
    "spanish": "spa", "spa": "spa", "es": "spa",
    "italian": "ita", "ita": "ita", "it": "ita",
    "portuguese": "por", "por": "por", "pt": "por",
    "russian": "rus", "rus": "rus", "ru": "rus",
    "chinese": "chi", "zho": "chi", "chi": "chi", "zh": "chi",
    "korean": "kor", "kor": "kor", "ko": "kor",
}


class LegacyMetadataError(ValueError):
    """Raised when legacy metadata cannot be migrated safely."""


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].casefold()


def _text(node: ET.Element | None) -> str | None:
    if node is None:
        return None
    value = " ".join("".join(node.itertext()).split())
    return value or None


def _join(values: list[str]) -> str | None:
    cleaned: list[str] = []
    for value in values:
        value = " ".join(str(value).split()).strip(" ,;")
        if value and value.casefold() not in {item.casefold() for item in cleaned}:
            cleaned.append(value)
    return ", ".join(cleaned) if cleaned else None


def _language(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value:
        return None
    return LANGUAGE_CODES.get(value.casefold()) or (value.casefold() if len(value) == 3 and value.isalpha() else None)


def _valid_int(value: Any, minimum: int = 0, maximum: int | None = None) -> str | None:
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    if number < minimum or (maximum is not None and number > maximum):
        return None
    return str(number)


def _date_fields(value: Any) -> dict[str, str]:
    if not isinstance(value, str):
        return {}
    raw = value.strip()
    try:
        parsed = date.fromisoformat(raw[:10])
        return {"year": str(parsed.year), "month": str(parsed.month), "day": str(parsed.day)}
    except ValueError:
        pass
    if len(raw) == 4 and raw.isdigit():
        return {"year": raw}
    if len(raw) == 7 and raw[4] == "-":
        try:
            year, month = int(raw[:4]), int(raw[5:7])
            if 1 <= month <= 12:
                return {"year": str(year), "month": str(month)}
        except ValueError:
            pass
    return {}


def _set(target: dict[str, Any], field: str, value: Any) -> None:
    if value is None:
        return
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return
    target[field] = value


def _credits(credits: Any) -> dict[str, str]:
    result: dict[str, list[str]] = {
        "writer": [], "penciller": [], "inker": [], "colorist": [],
        "letterer": [], "cover_artist": [], "editor": [],
    }
    if not isinstance(credits, list):
        return {}
    roles = {
        "writer": "writer", "author": "writer", "script": "writer",
        "penciller": "penciller", "pencil": "penciller", "artist": "penciller",
        "inker": "inker", "inking": "inker", "colorist": "colorist",
        "colourist": "colorist", "letterer": "letterer", "lettering": "letterer",
        "cover": "cover_artist", "coverartist": "cover_artist",
        "cover artist": "cover_artist", "editor": "editor",
    }
    for credit in credits:
        if not isinstance(credit, dict):
            continue
        person = credit.get("person")
        role = str(credit.get("role") or "").strip().casefold()
        field = roles.get(role)
        if field and isinstance(person, str) and person.strip():
            result[field].append(person)
    return {field: value for field, names in result.items() if (value := _join(names))}


def _comicbookinfo_data(raw: bytes) -> dict[str, Any] | None:
    if len(raw) > 65535:
        raise LegacyMetadataError("ComicBookInfo ZIP comment exceeds the ZIP comment limit")
    try:
        document = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(document, dict):
        return None
    data = document.get(COMICBOOKINFO_KEY)
    return data if isinstance(data, dict) else None


def parse_comicbookinfo(raw: bytes) -> dict[str, Any]:
    data = _comicbookinfo_data(raw)
    if data is None:
        return {}
    result: dict[str, Any] = {}
    for source, target in (
        ("series", "series"), ("title", "title"), ("publisher", "publisher"),
        ("issue", "issue_number"), ("numberOfIssues", "count"),
        ("volume", "volume"), ("publicationYear", "year"),
        ("publicationMonth", "month"), ("publicationDay", "day"),
        ("genre", "genre"), ("language", "language"),
    ):
        value = data.get(source)
        if target in {"issue_number", "count", "volume", "year", "month", "day"}:
            value = _valid_int(value, 1 if target in {"month", "day"} else 0,
                               12 if target == "month" else 31 if target == "day" else None)
        elif target == "language":
            value = _language(value)
        elif target == "genre" and isinstance(value, list):
            value = _join([str(item) for item in value])
        _set(result, target, value)
    rating = _valid_int(data.get("rating"), 0, 5)
    _set(result, "community_rating", rating)
    _set(result, "summary", data.get("comments"))
    result.update(_credits(data.get("credits")))
    return result

def _parse_xml(raw: bytes) -> ET.Element | None:
    if not raw or len(raw) > MAX_LEGACY_METADATA_BYTES:
        return None
    try:
        return SafeET.fromstring(raw, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    except Exception:
        return None


def parse_comet(raw: bytes) -> dict[str, Any]:
    root = _parse_xml(raw)
    if root is None or _local(root.tag) != "comet":
        return {}
    result: dict[str, Any] = {}
    scalar_map = {
        "title": "title", "series": "series", "issue": "issue_number",
        "volume": "volume", "publisher": "publisher", "description": "summary",
        "pages": "page_count", "format": "format", "language": "language",
    }
    repeated_map = {
        "genre": "genre", "character": "characters", "writer": "writer",
        "penciller": "penciller", "inker": "inker", "colorist": "colorist",
        "letterer": "letterer", "editor": "editor",
    }
    repeated: dict[str, list[str]] = {}
    for child in root:
        tag = _local(child.tag)
        value = _text(child)
        if tag in scalar_map and value:
            field = scalar_map[tag]
            if field in {"issue_number", "volume", "page_count"}:
                value = _valid_int(value)
            elif field == "language":
                value = _language(value)
            _set(result, field, value)
        elif tag in repeated_map and value:
            repeated.setdefault(repeated_map[tag], []).append(value)
        elif tag == "date" and value:
            result.update(_date_fields(value))
        elif tag == "rating" and value:
            # CoMet ratings are free text. Map only familiar labels with a
            # defensible ComicInfo v2.0 equivalent.
            rating_map = {
                "g": "G", "pg": "PG", "pg-13": "Teen",
                "r": "Mature 17+", "nc-17": "Adults Only 18+",
            }
            _set(result, "age_rating", rating_map.get(value.casefold()))
    for field, values in repeated.items():
        _set(result, field, _join(values))
    return result


def parse_acbf(raw: bytes) -> dict[str, Any]:
    root = _parse_xml(raw)
    if root is None or _local(root.tag) != "acbf":
        return {}
    result: dict[str, Any] = {}
    book_info = next((node for node in root.iter() if _local(node.tag) == "book-info"), None)
    publish_info = next((node for node in root.iter() if _local(node.tag) == "publish-info"), None)
    if book_info is None:
        return {}
    for node in book_info:
        tag = _local(node.tag)
        value = _text(node)
        if tag == "book-title":
            _set(result, "title", value)
        elif tag == "sequence":
            _set(result, "series", node.attrib.get("title"))
            _set(result, "volume", _valid_int(node.attrib.get("volume")))
        elif tag == "annotation":
            _set(result, "summary", value)
        elif tag == "genre" and value:
            result.setdefault("_genres", []).append(value)
        elif tag == "content-rating" and value:
            rating_map = {
                "everyone": "Everyone", "everyone 10+": "Everyone 10+",
                "teen": "Teen", "mature": "Mature 17+", "adults only": "Adults Only 18+",
            }
            _set(result, "age_rating", rating_map.get(value.casefold()))
        elif tag == "languages":
            for language_node in node.iter():
                language = _language(language_node.attrib.get("lang"))
                if language:
                    _set(result, "language", language)
                    break
        elif tag == "author":
            activity = node.attrib.get("activity", "").strip().casefold()
            names = [part for part in (
                _text(next((c for c in node if _local(c.tag) == "first-name"), None)),
                _text(next((c for c in node if _local(c.tag) == "middle-name"), None)),
                _text(next((c for c in node if _local(c.tag) == "last-name"), None)),
                _text(next((c for c in node if _local(c.tag) == "nickname"), None)),
            ) if part]
            name = " ".join(names)
            role_map = {
                "writer": "writer", "penciller": "penciller", "artist": "penciller",
                "inker": "inker", "colorist": "colorist", "letterer": "letterer",
                "coverartist": "cover_artist", "editor": "editor",
            }
            field = role_map.get(activity)
            if field and name:
                result.setdefault("_" + field, []).append(name)
    if publish_info is not None:
        for node in publish_info:
            tag = _local(node.tag)
            value = _text(node)
            if tag == "publisher":
                _set(result, "publisher", value)
            elif tag in {"publish-date", "date"} and value:
                result.update(_date_fields(value))
    genres = result.pop("_genres", [])
    if genres:
        result["genre"] = _join(genres) or result.get("genre")
    for field in ("writer", "penciller", "inker", "colorist", "letterer", "cover_artist", "editor"):
        values = result.pop("_" + field, [])
        if values:
            _set(result, field, _join(values))
    return result



def parse_metroninfo(raw: bytes) -> dict[str, Any]:
    """Map supported MetronInfo v1.x fields into application metadata."""
    root = _parse_xml(raw)
    if root is None or _local(root.tag) != "metroninfo":
        return {}
    result: dict[str, Any] = {}

    series = next((node for node in root if _local(node.tag) == "series"), None)
    if series is not None:
        for node in series:
            tag = _local(node.tag)
            value = _text(node)
            if tag == "name":
                _set(result, "series", value)
            elif tag == "volume":
                _set(result, "volume", _valid_int(value))
            elif tag == "format":
                _set(result, "format", value)
        # Series-level summary and dates describe the series, not this issue.

    publisher = next((node for node in root if _local(node.tag) == "publisher"), None)
    if publisher is not None:
        for node in publisher:
            tag = _local(node.tag)
            value = _text(node)
            if tag == "name":
                _set(result, "publisher", value)
            elif tag == "imprint":
                _set(result, "imprint", value)

    for node in root:
        tag = _local(node.tag)
        value = _text(node)
        if tag == "number":
            _set(result, "issue_number", value)
        elif tag == "alternativenumber":
            _set(result, "alternate_number", value)
        elif tag == "collectiontitle":
            _set(result, "series_group", value)
        elif tag == "mangavolume":
            _set(result, "volume", _valid_int(value))
        elif tag == "summary":
            _set(result, "summary", value)
        elif tag == "notes":
            _set(result, "notes", value)
        elif tag == "coverdate" and value:
            result.update(_date_fields(value))
        elif tag == "pagecount":
            _set(result, "page_count", _valid_int(value))
        elif tag in {"genres", "characters", "teams", "locations", "arcs"}:
            child_name = {
                "genres": "genre", "characters": "character", "teams": "team",
                "locations": "location", "arcs": "arc",
            }[tag]
            values: list[str] = []
            for child in node:
                if _local(child.tag) != child_name:
                    continue
                if tag == "arcs":
                    arc_name = next((part for part in child if _local(part.tag) == "name"), None)
                    item = _text(arc_name)
                else:
                    item = _text(child)
                if item:
                    values.append(item)
            field = {
                "genres": "genre", "characters": "characters", "teams": "teams",
                "locations": "locations", "arcs": "story_arc",
            }[tag]
            _set(result, field, _join(values))
        elif tag == "agerating" and value:
            rating_map = {
                "unknown": "Unknown", "everyone": "Everyone", "teen": "Teen",
                "teen plus": "Teen", "mature": "Mature 17+",
                "explicit": "Adults Only 18+", "adult": "Adults Only 18+",
            }
            _set(result, "age_rating", rating_map.get(value.casefold()))
        elif tag == "communityrating":
            average = next((part for part in node if _local(part.tag) == "averagerating"), None)
            if average is not None:
                try:
                    rating = float(_text(average) or "")
                    if 0 <= rating <= 5:
                        normalized = f"{rating:.2f}".rstrip("0").rstrip(".")
                        _set(result, "community_rating", normalized)
                except ValueError:
                    pass
        elif tag == "credits":
            role_fields = {
                "writer": "writer", "script": "writer", "story": "writer",
                "plot": "writer", "artist": "penciller", "penciller": "penciller",
                "illustrator": "penciller", "inker": "inker", "colorist": "colorist",
                "letterer": "letterer", "cover": "cover_artist", "editor": "editor",
            }
            credits: dict[str, list[str]] = {}
            for credit in node:
                if _local(credit.tag) != "credit":
                    continue
                creator = next((part for part in credit if _local(part.tag) == "creator"), None)
                name = _text(creator)
                if not name:
                    continue
                roles = next((part for part in credit if _local(part.tag) == "roles"), None)
                if roles is not None:
                    for role in roles:
                        if _local(role.tag) != "role":
                            continue
                        field = role_fields.get((_text(role) or "").casefold())
                        if field:
                            credits.setdefault(field, []).append(name)
            for field, names in credits.items():
                _set(result, field, _join(names))

    return result

def _merge(existing: dict[str, Any], sources: list[dict[str, Any]]) -> dict[str, Any]:
    merged = dict(existing)
    for source in sources:
        for field, value in source.items():
            if value is None or value == "":
                continue
            current = merged.get(field)
            if current is None or current == "":
                merged[field] = value
            elif field in {"writer", "penciller", "inker", "colorist", "letterer", "cover_artist", "editor", "genre", "characters", "teams", "locations"}:
                merged[field] = _join([str(current), str(value)])
    return merged


def _legacy_kind(raw: bytes, name: str) -> tuple[str | None, dict[str, Any]]:
    suffix = archive_member_path(name).suffix.casefold()
    if suffix == ".acbf":
        return "acbf", parse_acbf(raw)
    root = _parse_xml(raw)
    if root is not None and _local(root.tag) == "acbf":
        return "acbf", parse_acbf(raw)
    if root is not None and _local(root.tag) == "comet":
        return "comet", parse_comet(raw)
    if root is not None and _local(root.tag) == "metroninfo":
        return "metroninfo", parse_metroninfo(raw)
    return None, {}


def _install_staged_archive(staged: Path, source: Path) -> None:
    """Install a validated migration while preserving the original without copying it."""
    def validate_installed(path: Path) -> None:
        with zipfile.ZipFile(path, "r") as check:
            bad = check.testzip()
            if bad:
                raise LegacyMetadataError(f"Migrated archive failed CRC validation: {bad}")
            matches = comicinfo_entries(check.infolist())
            if len(matches) != 1:
                raise LegacyMetadataError("Migrated archive must contain exactly one ComicInfo.xml")
            xml = check.read(matches[0])
            read_comicinfo_xml(xml)
        with path.open("rb") as stream:
            inspection = inspect_cbz(stream, source.name)
        if inspection.get("metadata_schema_valid") is not True:
            raise LegacyMetadataError("Generated ComicInfo.xml did not pass ComicInfo v2.0 validation")

    install_staged_archive(staged, source, validator=validate_installed)


def migrate_cbz_legacy_metadata(path: str | Path, *, dry_run: bool = False) -> dict[str, Any]:
    """Atomically normalize embedded legacy metadata in a CBZ into ComicInfo v2.0.

    Existing ComicInfo values win. Missing values are filled from ComicBookInfo,
    MetronInfo, CoMet, then ACBF. MetronInfo is deliberately retained in the
    archive; other recognized legacy members and the ZIP comment are removed
    only after a valid ComicInfo v2.0 file has been staged and checked.
    """
    source = Path(path).resolve(strict=True)
    if source.suffix.casefold() != ".cbz" or not source.is_file():
        return {"migrated": False, "reason": "unsupported_archive"}
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".archive-manager-legacy-migration-", suffix=".cbz", dir=source.parent,
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with zipfile.ZipFile(source, "r") as original:
            entries = original.infolist()
            validate_archive_entries(entries)
            comment = original.comment
            comicinfo_matches = comicinfo_entries(entries)
            duplicate_comicinfo = len(comicinfo_matches) > 1
            if duplicate_comicinfo and not dry_run:
                return {"migrated": False, "reason": "multiple_comicinfo"}
            if duplicate_comicinfo:
                newest = max(
                    enumerate(comicinfo_matches),
                    key=lambda item: (tuple(item[1].date_time), item[0]),
                )[1]
                comicinfo_matches = [newest]
            legacy_members: dict[str, tuple[str, dict[str, Any]]] = {}
            for info in entries:
                if info.is_dir():
                    continue
                name = archive_member_path(info.filename).as_posix()
                suffix = archive_member_path(name).suffix.casefold()
                if suffix not in {".xml", ".acbf"}:
                    continue
                if info.file_size > MAX_LEGACY_METADATA_BYTES:
                    continue
                raw = original.read(info)
                kind, values = _legacy_kind(raw, name)
                if kind:
                    legacy_members[name] = (kind, values)
            comicbookinfo_data = _comicbookinfo_data(comment) if comment else None
            comicbookinfo = parse_comicbookinfo(comment) if comicbookinfo_data is not None else {}
            has_comicbookinfo = comicbookinfo_data is not None
            has_legacy = bool(has_comicbookinfo or legacy_members)
            if not has_legacy:
                return {
                    "migrated": False,
                    "reason": "no_legacy_metadata",
                    "duplicate_comicinfo": duplicate_comicinfo,
                }
            existing_xml = b"<ComicInfo />"
            if comicinfo_matches:
                info = comicinfo_matches[0]
                if info.file_size > MAX_LEGACY_METADATA_BYTES:
                    raise LegacyMetadataError("ComicInfo.xml exceeds the migration size limit")
                existing_xml = original.read(info)
                existing = read_comicinfo_xml(existing_xml)
            else:
                existing = {}
            sources = []
            if comicbookinfo:
                sources.append(comicbookinfo)
            for kind in ("metroninfo", "comet", "acbf"):
                sources.extend(values for member_kind, values in legacy_members.values() if member_kind == kind)
            merged = _merge(existing, sources)
            updates = {key: value for key, value in merged.items() if key in {
                "title", "series", "issue_number", "count", "volume", "alternate_series",
                "alternate_number", "alternate_count", "summary", "notes", "year", "month",
                "day", "writer", "penciller", "inker", "colorist", "letterer",
                "cover_artist", "editor", "publisher", "imprint", "genre", "web",
                "page_count", "language", "format", "black_and_white", "manga",
                "characters", "teams", "locations", "scan_information", "story_arc",
                "series_group", "age_rating", "community_rating", "main_character_or_team",
                "review", "official_series", "pages",
            }}
            comicinfo_xml = serialize_comicinfo_xml(updates)
            # Keep MetronInfo as a useful, evolving source format after import.
            removed_names = {
                name for name, (kind, _) in legacy_members.items()
                if kind != "metroninfo"
            }
            source_kinds = {kind for kind, _ in legacy_members.values()}
            source_formats = (
                (["ComicBookInfo"] if has_comicbookinfo else [])
                + (["MetronInfo"] if "metroninfo" in source_kinds else [])
                + (["CoMet"] if "comet" in source_kinds else [])
                + (["ACBF"] if "acbf" in source_kinds else [])
            )
            removed_formats = sorted(
                {kind for kind, _ in legacy_members.values() if kind != "metroninfo"}
                | ({"ComicBookInfo"} if has_comicbookinfo else set())
            )
            if dry_run:
                return {
                    "migrated": False,
                    "needs_repair": True,
                    "duplicate_comicinfo": duplicate_comicinfo,
                    "source_formats": source_formats,
                    "removed_formats": removed_formats,
                    "metadata": merged,
                }
            with zipfile.ZipFile(temporary, "w", allowZip64=True) as output:
                output.comment = b"" if has_comicbookinfo else comment
                wrote_comicinfo = False
                for info in entries:
                    name = archive_member_path(info.filename).as_posix()
                    if name in removed_names:
                        continue
                    if comicinfo_matches and info is comicinfo_matches[0]:
                        output.writestr(info, comicinfo_xml)
                        wrote_comicinfo = True
                    elif info.is_dir():
                        output.writestr(copy.copy(info), b"")
                    else:
                        # Copy retained archive members without allocating their
                        # complete uncompressed contents in memory.
                        with original.open(info, "r") as input_member:
                            with output.open(copy.copy(info), "w") as output_member:
                                shutil.copyfileobj(input_member, output_member, length=1024 * 1024)
                if not wrote_comicinfo:
                    output.writestr("ComicInfo.xml", comicinfo_xml)
        with zipfile.ZipFile(temporary, "r") as check:
            bad = check.testzip()
            if bad:
                raise LegacyMetadataError(f"Migrated archive failed CRC validation: {bad}")
            if has_comicbookinfo and check.comment:
                raise LegacyMetadataError("Legacy ZIP comment remains after migration")
            names = [item.filename.casefold() for item in check.infolist()]
            if any(name in {member.casefold() for member in removed_names} for name in names):
                raise LegacyMetadataError("Legacy metadata member remains after migration")
            if len(comicinfo_entries(check.infolist())) != 1:
                raise LegacyMetadataError("Migrated archive must contain exactly one ComicInfo.xml")
            xml = check.read(comicinfo_entries(check.infolist())[0])
            read_comicinfo_xml(xml)
        with temporary.open("rb") as stream:
            inspection = inspect_cbz(stream, source.name)
        if inspection.get("metadata_schema_valid") is not True:
            raise LegacyMetadataError("Generated ComicInfo.xml did not pass ComicInfo v2.0 validation")
        source_stat = source.stat()
        os.chmod(temporary, source_stat.st_mode & 0o7777)
        if hasattr(os, "chown") and os.geteuid() == 0:
            os.chown(temporary, source_stat.st_uid, source_stat.st_gid)
        _install_staged_archive(temporary, source)
        return {
            "migrated": True,
            "source_formats": source_formats,
            "removed_formats": removed_formats,
            "metadata": inspection.get("metadata") or {},
        }
    except (OSError, zipfile.BadZipFile, RuntimeError, ComicInfoXmlError, LegacyMetadataError) as exc:
        raise LegacyMetadataError(f"Unable to safely migrate legacy comic metadata: {exc}") from exc
    finally:
        temporary.unlink(missing_ok=True)
