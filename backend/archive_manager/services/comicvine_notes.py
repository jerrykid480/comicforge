"""Parse ComicVine provenance and identifiers from ComicInfo Notes.

InkTag and ComicTagger append human-readable provenance lines. Keep these
records intact in ComicInfo; this module only reads and normalizes them.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from archive_manager.product_identity import PRODUCT_NAME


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
    """One tagged provenance entry, retaining its source order."""

    application: str | None
    version: str | None
    tagged_at: str | None
    issue_id: int | None
    volume_id: int | None


# Recognize provenance by its wording, not by a maintained list of application
# names. Third-party tools can use this format without requiring code changes.
_PROVENANCE = re.compile(
    r"Tagged\\s+with\\s+(?P<app>.+?)"
    r"(?:\\s+(?P<version>\\d[^\\s]*))?\\s+"
    r"using\\s+info\\s+from\\s+Comic\\s*Vine"
    r"(?:\\s+on\\s+(?P<date>\\d{4}-\\d{2}-\\d{2}\\s+\\d{2}:\\d{2}:\\d{2}))?"
    r"|Scraped\\s+metadata\\s+from\\s+Comic\\s*Vine",
    re.I,
)
_PROVENANCE_START = re.compile(
    r"Tagged\\s+with\\s+|Scraped\\s+metadata\\s+from\\s+Comic\\s*Vine",
    re.I,
)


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


def parse_comicvine_note_entries(notes: str | None) -> tuple[ComicVineNoteEntry, ...]:
    """Parse InkTag/ComicTagger provenance lines without modifying Notes."""
    if not notes:
        return ()
    entries: list[ComicVineNoteEntry] = []
    for match in _PROVENANCE.finditer(notes):
        # Limit identifiers to the current provenance record, not later history.
        next_match = _PROVENANCE_START.search(notes, match.end())
        end = next_match.start() if next_match else len(notes)
        segment = notes[match.start():end]
        issue_match = _ISSUE_PATTERNS[0].search(segment)
        if issue_match is None:
            issue_match = re.search(r"\[\s*Issue\s+ID\s+(\d+)\s*\]", segment, re.I)
        volume_match = _VOLUME_PATTERNS[0].search(segment)
        entries.append(ComicVineNoteEntry(
            application=match.groupdict().get("app"),
            version=match.groupdict().get("version"),
            tagged_at=match.groupdict().get("date"),
            issue_id=_valid_id(issue_match.group(1)) if issue_match else None,
            volume_id=_valid_id(volume_match.group(1)) if volume_match else None,
        ))
    return tuple(entries)
