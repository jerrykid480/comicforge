"""Publication classification and identification evidence extraction."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from pathlib import PurePath
from typing import Any, Mapping
from enum import StrEnum


class PublicationType(StrEnum):
    SINGLE_ISSUE = "single_issue"
    ANNUAL = "annual"
    ONE_SHOT = "one_shot"
    TRADE_PAPERBACK = "trade_paperback"
    COMPENDIUM = "compendium"
    OMNIBUS = "omnibus"
    HARDCOVER = "hardcover"
    DELUXE_EDITION = "deluxe_edition"
    ABSOLUTE_EDITION = "absolute_edition"
    COMPLETE_COLLECTION = "complete_collection"
    GRAPHIC_NOVEL = "graphic_novel"
    MANGA_OMNIBUS = "manga_omnibus"
    BOX_SET = "box_set"
    ANNUAL_COLLECTION = "annual_collection"
    COLLECTED_EDITION = "collected_edition"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class IssueRange:
    """A normalized range while preserving the exact source string."""
    raw: str
    start: str
    end: str


@dataclass(frozen=True)
class IdentificationEvidence:
    """Source values and provenance-ready clues for later candidate ranking."""
    filename: str
    directory_names: tuple[str, ...]
    series: str | None
    issue_number: str | None
    issue_range: IssueRange | None
    title: str | None
    publisher: str | None
    year: str | None
    volume: str | None
    format: str | None
    publication_type: str
    notes: str | None
    comicvine_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        if self.issue_range is not None:
            result["issue_range"] = asdict(self.issue_range)
        return result


_RANGE_RE = re.compile(
    r"^\s*(\d+(?:\.\d+)?)\s*(?:-|–|\bto\b)\s*(\d+(?:\.\d+)?)\s*$",
    re.IGNORECASE,
)
_COMICVINE_PATTERNS = (
    re.compile(r"comicvine(?:\s*(?:id|volume|issue))?\s*[:=#]\s*(\d+)", re.IGNORECASE),
    re.compile(r"https?://(?:www\.)?comicvine\.gamespot\.com/[^\s<>\"]*?/4000-(\d+)", re.IGNORECASE),
    re.compile(r"comicvine\.gamespot\.com/[^\s<>\"]*?/4000-(\d+)", re.IGNORECASE),
)


def parse_issue_range(value: object) -> IssueRange | None:
    """Parse numeric collected-issue ranges without converting them to one issue."""
    if value is None:
        return None
    raw = str(value)
    match = _RANGE_RE.fullmatch(raw)
    if not match:
        return None
    start, end = match.groups()
    try:
        if Decimal(start) > Decimal(end):
            return None
    except InvalidOperation:
        return None
    return IssueRange(raw=raw, start=start, end=end)


def extract_comicvine_ids(notes: object) -> tuple[str, ...]:
    """Read explicitly labelled ComicVine IDs and ComicVine URLs.

    Unlabelled numbers are ignored to avoid treating arbitrary notes, ISBNs,
    or issue references as provider identifiers.
    """
    if not notes:
        return ()
    text = str(notes)
    found: list[str] = []
    for pattern in _COMICVINE_PATTERNS:
        for match in pattern.finditer(text):
            value = match.group(1)
            if value not in found:
                found.append(value)
    return tuple(found)


def classify_publication(
    *,
    filename: str = "",
    title: str = "",
    format_name: str = "",
    issue_number: str = "",
) -> PublicationType:
    """Classify publication form using explicit format/title hints first."""
    text = " ".join((format_name, title, filename)).casefold()
    compact = re.sub(r"[^a-z0-9]+", " ", text)
    rules = (
        (PublicationType.MANGA_OMNIBUS, r"\bmanga omnibus\b"),
        (PublicationType.ABSOLUTE_EDITION, r"\babsolute(?: edition)?\b"),
        (PublicationType.COMPENDIUM, r"\bcompendium\b"),
        (PublicationType.OMNIBUS, r"\bomnibus\b"),
        (PublicationType.BOX_SET, r"\bbox set\b"),
        (PublicationType.ANNUAL_COLLECTION, r"\bannual collection\b"),
        (PublicationType.COMPLETE_COLLECTION, r"\bcomplete collection\b"),
        (PublicationType.DELUXE_EDITION, r"\bdeluxe(?: edition)?\b"),
        (PublicationType.TRADE_PAPERBACK, r"\b(?:trade paperback|tpb)\b"),
        (PublicationType.HARDCOVER, r"\b(?:hardcover|hard cover|hc edition)\b"),
        (PublicationType.GRAPHIC_NOVEL, r"\bgraphic novel\b"),
    )
    for publication_type, pattern in rules:
        if re.search(pattern, compact):
            return publication_type
    if parse_issue_range(issue_number):
        return PublicationType.COLLECTED_EDITION
    if re.search(r"\bannual\b", compact):
        return PublicationType.ANNUAL
    if re.search(r"\bone[ -]?shot\b", compact):
        return PublicationType.ONE_SHOT
    if issue_number.strip():
        return PublicationType.SINGLE_ISSUE
    return PublicationType.UNKNOWN


def build_identification_evidence(
    filename: str,
    directory_names: tuple[str, ...] | list[str] = (),
    metadata: Mapping[str, object] | object | None = None,
) -> IdentificationEvidence:
    """Combine archive filename, directory context, and ComicInfo clues."""
    if metadata is None:
        values: Mapping[str, object] = {}
    elif isinstance(metadata, Mapping):
        values = metadata
    else:
        values = {
            key: getattr(metadata, key)
            for key in (
                "series", "issue_number", "title", "publisher", "year",
                "volume", "format", "notes",
            )
            if hasattr(metadata, key)
        }

    def value(name: str) -> str | None:
        raw = values.get(name)
        if raw is None:
            return None
        normalized = str(raw).strip()
        return normalized or None

    issue_number = value("issue_number")
    title = value("title")
    format_name = value("format")
    notes = value("notes")
    issue_range = parse_issue_range(issue_number)
    publication_type = classify_publication(
        filename=filename,
        title=title or "",
        format_name=format_name or "",
        issue_number=issue_number or "",
    )
    return IdentificationEvidence(
        filename=PurePath(filename).name,
        directory_names=tuple(str(part) for part in directory_names if str(part).strip()),
        series=value("series"),
        issue_number=issue_number,
        issue_range=issue_range,
        title=title,
        publisher=value("publisher"),
        year=value("year"),
        volume=value("volume"),
        format=format_name,
        publication_type=publication_type.value,
        notes=notes,
        comicvine_ids=extract_comicvine_ids(notes),
    )
