"""Parse ComicVine identifiers and generic tagging/scraping provenance from Notes."""
from __future__ import annotations

import re
from dataclasses import dataclass


_ID_MAX = 2_147_483_647
_ISSUE_PATTERNS = (
    re.compile(r"\[\s*CVDB\s*[-:#]?\s*(\d+)\s*\]", re.I),
    re.compile(r"\[\s*Issue\s+ID\s+(\d+)\s*\]", re.I),
    re.compile(r"\[\s*comicvine\s*:\s*(?:issue\s*id\s*)?(\d+)\s*\]", re.I),
    re.compile(r"urn:comicvine:issue:(\d+)\b", re.I),
    re.compile(r"comicvine\.gamespot\.com/api/issue/4000-(\d+)", re.I),
    re.compile(r"comicvine\.gamespot\.com/[^\s\]]*/issue-?(\d+)", re.I),
)
_VOLUME_PATTERNS = (
    re.compile(r"\[\s*volume\s+id\s+(\d+)\s*\]", re.I),
    re.compile(r"urn:comicvine:volume:(\d+)\b", re.I),
    re.compile(r"comicvine\.gamespot\.com/api/volume/4050-(\d+)", re.I),
)


@dataclass(frozen=True, slots=True)
class ComicVineNoteEntry:
    """One recognized provenance record, retaining its source order."""

    application: str | None
    version: str | None
    tagged_at: str | None
    issue_id: int | None
    volume_id: int | None


# These phrases are deliberately generic. Do not maintain an application allowlist.
_PROVENANCE_START = re.compile(
    r"\b(?:Tagged\s+(?:with|by|metadata)|Scraped\s+(?:with|by|metadata))\b",
    re.I,
)
_COMICVINE_SOURCE = re.compile(r"\s+using\s+info\s+from\s+Comic\s*Vine\b", re.I)
_TIMESTAMP = re.compile(r"\s+on\s+(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})", re.I)
_VERSION = re.compile(r"\s+(\d+(?:[A-Za-z0-9._+-]*))(?=\s|$)")


def _valid_id(value: str) -> int | None:
    number = int(value)
    return number if 0 < number <= _ID_MAX else None


def _extract(patterns: tuple[re.Pattern[str], ...], notes: str | None) -> tuple[int, ...]:
    if not notes:
        return ()
    matches: list[tuple[int, int]] = []
    for pattern in patterns:
        for match in pattern.finditer(notes):
            value = _valid_id(match.group(1))
            if value is not None:
                matches.append((match.start(1), value))
    result: list[int] = []
    for _, value in sorted(matches):
        if value not in result:
            result.append(value)
    return tuple(result)


def extract_comicvine_issue_ids(notes: str | None) -> tuple[int, ...]:
    """Return unique ComicVine issue IDs in the order they occur in Notes."""
    return _extract(_ISSUE_PATTERNS, notes)


def extract_comicvine_volume_ids(notes: str | None) -> tuple[int, ...]:
    """Return unique ComicVine volume IDs in the order they occur in Notes."""
    return _extract(_VOLUME_PATTERNS, notes)


def _application_from_record(prefix: str, body: str) -> tuple[str | None, str | None, str | None]:
    """Extract an optional app, version, and timestamp from a provenance record."""
    normalized = body.strip()
    timestamp_match = _TIMESTAMP.search(normalized)
    tagged_at = timestamp_match.group(1) if timestamp_match else None
    if timestamp_match:
        normalized = normalized[:timestamp_match.start()].strip()
    source = _COMICVINE_SOURCE.search(normalized)
    if source:
        normalized = normalized[:source.start()].strip()

    # "Scraped metadata from ComicVine" identifies the source, not an app.
    if prefix.casefold() == "scraped metadata" and normalized.casefold().startswith("from comicvine"):
        return None, None, tagged_at

    normalized = re.sub(r"^(?:with|by)\s+", "", normalized, flags=re.I).strip()
    normalized = re.sub(r"^from\s+Comic\s*Vine\b", "", normalized, flags=re.I).strip()
    normalized = re.sub(r"\s*\[[^\]]+\]\s*$", "", normalized).strip()
    if not normalized:
        return None, None, tagged_at

    version_match = _VERSION.search(normalized)
    version = version_match.group(1) if version_match else None
    application = normalized[:version_match.start()].strip() if version_match else normalized
    return application or None, version, tagged_at


def parse_comicvine_note_entries(notes: str | None) -> tuple[ComicVineNoteEntry, ...]:
    """Parse recognized tagging/scraping provenance without changing Notes."""
    if not notes:
        return ()
    matches = list(_PROVENANCE_START.finditer(notes))
    entries: list[ComicVineNoteEntry] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(notes)
        segment = notes[match.start():end].strip()
        prefix_match = re.match(
            r"(Tagged\s+(?:with|by|metadata)|Scraped\s+(?:with|by|metadata))",
            segment, re.I,
        )
        if prefix_match is None:
            continue
        prefix = " ".join(prefix_match.group(1).casefold().split())
        body = segment[prefix_match.end():]
        application, version, tagged_at = _application_from_record(prefix, body)
        issue_match = next((pattern.search(segment) for pattern in _ISSUE_PATTERNS if pattern.search(segment)), None)
        volume_match = next((pattern.search(segment) for pattern in _VOLUME_PATTERNS if pattern.search(segment)), None)
        entries.append(ComicVineNoteEntry(
            application=application,
            version=version,
            tagged_at=tagged_at,
            issue_id=_valid_id(issue_match.group(1)) if issue_match else None,
            volume_id=_valid_id(volume_match.group(1)) if volume_match else None,
        ))
    return tuple(entries)
