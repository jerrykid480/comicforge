"""Staged parser for common comic archive filenames.

The extraction order follows ComicTagger's filename parser: normalize the
archive name, locate the issue token, then derive series, volume, year, count,
and release metadata from the remaining filename. application-specific
publisher, format, title, and series-year clues are layered on top.
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath
from urllib.parse import unquote

_EXTENSION_RE = re.compile(r"\.(?:cbz|cbr)$", re.IGNORECASE)
_GROUP_RE = re.compile(r"\s*([\[(])([^\])]*)([\])])\s*$")
_YEAR_RE = re.compile(r"^(?:19|20)\d{2}$")
_VOLUME_RE = re.compile(r"^(?:v|vol\.?|volume)\s*(\d+)$", re.IGNORECASE)
_COUNT_RE = re.compile(r"^of\s+(\d+)$", re.IGNORECASE)
_FORMATS = {
    "digital": "Digital", "tpb": "Trade Paperback",
    "trade paperback": "Trade Paperback", "hc": "Hard Cover",
    "hardcover": "Hard Cover", "hard cover": "Hard Cover",
    "graphic novel": "Graphic Novel", "annual": "Annual",
    "one-shot": "One-Shot", "one shot": "One-Shot",
    "special": "Special", "oneshot": "One-Shot",
    "manga": "Manga", "ogn": "Graphic Novel", "gn": "Graphic Novel",
    "os": "One-Shot",
}
_RELEASE_MARKERS = {"c2c", "c2c scan", "complete"}
_ISSUE_TOKEN = r"(?:[A-Za-z]{1,2})?-?\d+(?:\.\d+)?(?:-\d+)?[A-Za-z]{0,3}"
_BARE_YEAR_RE = re.compile(r"^(?:19|20)\d{2}$")
_SPECIAL_MARKERS = (
    (r"one[ -]?shot", "One-Shot"),
    (r"trade[ -]?paperback|tpb", "Trade Paperback"),
    (r"hard[ -]?cover|hardcover|hc", "Hard Cover"),
    (r"graphic[ -]?novel|ogn|gn", "Graphic Novel"),
    (r"annual", "Annual"),
    (r"special", "Special"),
    (r"manga", "Manga"),
    (r"os", "One-Shot"),
)


def _clean_words(value: str) -> str:
    value = value.replace("_", " ")
    value = re.sub(r"(?<=[A-Za-z])\.(?=[A-Za-z])", " ", value)
    return re.sub(r"\s+", " ", value).strip(" ._- ")


def _normalize_filename(filename: str) -> str:
    """Apply ComicTagger's path, extension, URL, plus, and delimiter cleanup."""
    name = PurePosixPath(filename.replace("\\", "/")).name
    stem = unquote(_EXTENSION_RE.sub("", name)).replace("+", " ").strip()
    if stem.count("_28") > 1 and stem.count("_29") > 1:
        stem = stem.replace("_28", "(").replace("_29", ")")
    return stem


def _split_release_delimiter(stem: str) -> tuple[str, str | None]:
    """Separate the searchable filename from --/__/ release remainder."""
    year_match = re.search(r"--((?:19|20)\d{2})--", stem)
    publication_year = year_match.group(1) if year_match else None
    core = re.split(r"(?:--|__)", stem, maxsplit=1)[0].rstrip(" ._-")
    return core, publication_year


def _take_trailing_groups(value: str) -> tuple[str, list[tuple[str, str]]]:
    groups: list[tuple[str, str]] = []
    remaining = value.rstrip()
    while True:
        match = _GROUP_RE.search(remaining)
        if not match:
            break
        groups.insert(0, (match.group(1), match.group(2).strip()))
        remaining = remaining[:match.start()].rstrip()
    return remaining, groups


def _issue_search_text(value: str) -> str:
    """Mirror ComicTagger's cleanup before issue-token detection."""
    value = re.sub(r"\(.*?\)|\[.*?\]", lambda m: " " * len(m.group()), value)
    value = re.sub(r"(?i)of\s+\d+", lambda m: " " * len(m.group()), value)
    # Preserve signs and compound issue separators while normalizing ordinary
    # filename punctuation, so "-1" and "100-2" remain single tokens.
    value = re.sub(r"-(?=\d)", "§", value)
    value = re.sub(r"(?<=\d)-(?=\d)", "¤", value)
    value = re.sub(r"[-_]", " ", value)
    return value.replace("§", "-").replace("¤", "-")


def _find_issue_token(value: str, *, include_first_word: bool = False) -> tuple[str, int, int] | None:
    """Find an issue using ComicTagger's ordered candidate strategies.

    Explicit hash markers are searched right-to-left. If none match, only the
    final word is considered as a bare numeric issue. A final fallback accepts
    arbitrary hash-prefixed tokens, as ComicTagger does for unusual numbering.
    """
    cleaned = _issue_search_text(value)
    words = list(re.finditer(r"\S+", cleaned))
    if len(words) <= 1:
        # The application additionally supports an attached marker such as
        # "Batman#1A", which ComicTagger's first-word exclusion misses.
        attached = re.search(r"#-?(?:\d*\.\d+|\d+)\w*|#\S+", value, re.IGNORECASE)
        if attached:
            return attached.group()[1:], attached.start(), attached.end()
        # When parsing a separated title section, its sole word can be the
        # bare issue number (for example, "Batman - 1").
        if include_first_word and words:
            bare = re.fullmatch(r"-?(?:\d*\.\d+|\d+)(?:-\d+)?\w*", words[0].group())
            if bare and not _BARE_YEAR_RE.fullmatch(bare.group()):
                return bare.group(), words[0].start(), words[0].end()
        return None
    if not include_first_word:
        words = words[1:]  # ComicTagger skips the first word in a complete filename.

    numeric_hash = re.compile(r"#-?(?:\d*\.\d+|\d+)\w*", re.IGNORECASE)
    for word in reversed(words):
        match = numeric_hash.match(word.group())
        if match:
            token = match.group() [1:]
            return token, word.start(), word.start() + len(match.group())

    last = words[-1]
    bare = re.match(r"-?(?:\d*\.\d+|\d+)(?:-\d+)?\w*", last.group())
    if bare:
        token = bare.group()
        if not _BARE_YEAR_RE.fullmatch(token):
            return token, last.start(), last.start() + len(token)

    for word in reversed(words):
        if word.group().startswith("#") and len(word.group()) > 1:
            token = word.group()[1:]
            return token, word.start(), word.end()
    return None


def _extract_issue(value: str, *, include_first_word: bool = False) -> tuple[str, str | None]:
    """Return the text before an issue token and the identified issue token."""
    found = _find_issue_token(value, include_first_word=include_first_word)
    if not found:
        trailing = re.search(rf"(?:^|[\s._-])#?({_ISSUE_TOKEN})$", value, re.IGNORECASE)
        if not trailing or _BARE_YEAR_RE.fullmatch(trailing.group(1)):
            return _clean_words(value), None
        return _clean_words(value[:trailing.start()]), trailing.group(1)

    issue, start, end = found
    # Keep the original string's title/remainder while dropping the issue token.
    before = value[:start]
    return _clean_words(before), issue


def _extract_groups(groups: list[tuple[str, str]], inferred: dict[str, str]) -> tuple[bool, list[str]]:
    format_seen = False
    release_groups: list[str] = []
    for _, raw_group in groups:
        group = raw_group.strip()
        if not group:
            continue
        if _YEAR_RE.fullmatch(group) and "year" not in inferred:
            inferred["year"] = group
            continue
        volume_year = re.fullmatch(r"((?:19|20)\d{2})(?:-((?:19|20)\d{2})?)?", group)
        if volume_year and "series_year" not in inferred:
            inferred["series_year"] = volume_year.group(1)
            continue
        publisher = {"dc": "DC Comics", "dc comics": "DC Comics", "marvel": "Marvel"}.get(group.casefold())
        if publisher and "publisher" not in inferred:
            inferred["publisher"] = publisher
            continue
        count = _COUNT_RE.fullmatch(group)
        if count and "count" not in inferred:
            inferred["count"] = count.group(1)
            continue
        volume = _VOLUME_RE.fullmatch(group)
        if volume and "volume" not in inferred:
            inferred["volume"] = volume.group(1)
            continue
        combined = re.fullmatch(r"digital\s*[-:]\s*(.+)", group, re.IGNORECASE)
        if combined:
            inferred["format"] = "Digital"
            format_seen = True
            release_groups.append(combined.group(1).strip())
            continue
        normalized = re.sub(r"\s+", " ", group.casefold()).strip()
        if normalized in _FORMATS:
            inferred["format"] = _FORMATS[normalized]
            format_seen = True
        elif normalized in _RELEASE_MARKERS or format_seen or release_groups:
            release_groups.append(group)
    return format_seen, release_groups


def _extract_inline_count(core: str, inferred: dict[str, str]) -> str:
    match = re.search(r"(?:^|\s)of\s+(\d+)\s*$", core, re.IGNORECASE)
    if match:
        inferred.setdefault("count", match.group(1))
        return core[:match.start()].rstrip()
    return core


def _extract_inline_series_year(core: str, inferred: dict[str, str]) -> str:
    """Extract a bare series-start year immediately before an inline annual/special marker."""
    series_part, separator, title_part = core.partition(" - ")
    marker_year = re.search(
        r"\b((?:19|20)\d{2})\s+(?=(?:annual|one[ -]?shot|special)\b)",
        series_part,
        re.IGNORECASE,
    )
    if marker_year:
        inferred.setdefault("series_year", marker_year.group(1))
        series_part = series_part[:marker_year.start()] + series_part[marker_year.end():]
    return f"{series_part} - {title_part}" if separator else series_part


def _extract_special_format(core: str, inferred: dict[str, str]) -> str:
    # Format labels describe the series/publication, not arbitrary words in
    # an issue title. Restrict extraction to the series side of a spaced dash.
    series_part, separator, title_part = core.partition(" - ")
    for pattern, label in _SPECIAL_MARKERS:
        # Accept a standalone terminal marker, optionally followed by the
        # issue token or publication year. This avoids stripping "Special"
        # from "Batman - The Special #1" or "Batman Special Edition #1".
        marker = re.search(
            rf"(?<![A-Za-z#])(?:{pattern})(?![A-Za-z])"
            rf"(?=\s*(?:#?-?\d+(?:\.\d+)?(?:-\d+)?[A-Za-z]{{0,3}}|(?:19|20)\d{{2}})?\s*$)",
            series_part,
            re.IGNORECASE,
        )
        if marker:
            inferred.setdefault("format", label)
            series_part = f"{series_part[:marker.start()]} {series_part[marker.end():]}"
            break
    core = f"{series_part} - {title_part}" if separator else series_part
    return re.sub(r"\s+", " ", core).strip()


def _extract_publisher_and_volume(core: str, inferred: dict[str, str]) -> str:
    publisher = re.match(r"^(DC Comics|DC|Marvel)\s+-\s+", core, re.IGNORECASE)
    if publisher and "publisher" not in inferred:
        value = publisher.group(1).casefold()
        inferred["publisher"] = "DC Comics" if value in {"dc", "dc comics"} else "Marvel"
        core = core[publisher.end():]

    # A volume marker belongs to the series identifier, not an issue title
    # after a spaced dash. Do not consume title text such as
    # "Batman - The Long Halloween Vol 1 #1".
    series_part, separator, title_part = core.partition(" - ")
    issue = _find_issue_token(series_part)
    volume_suffix = re.search(
        r"(?<!\w)(?:v|vol\.?|volume)\s*\d+\s*$",
        series_part,
        re.IGNORECASE,
    )
    # A bare number that is itself the value in "Vol 2" is not an issue.
    if issue and volume_suffix and issue[1] >= volume_suffix.start():
        issue = None
    # Volume markers after the issue token are not part of the series
    # identity. ComicTagger derives the series/volume from the prefix before
    # the issue, so apply the same boundary here.
    volume_region = series_part[:issue[1]] if issue else series_part
    volume = re.search(r"(?<!\w)(?:v|vol\.?|volume)\s*(\d+)(?!\w)", volume_region, re.IGNORECASE)
    if volume and "volume" not in inferred:
        inferred["volume"] = volume.group(1)
        series_part = f"{series_part[:volume.start()]} {series_part[volume.end():]}"
    if separator:
        core = f"{series_part} - {title_part}"
    else:
        core = series_part
    return re.sub(r"\s+", " ", core).strip()


def _split_series_and_title(core: str) -> tuple[str, str]:
    if " - " in core:
        series, title = core.split(" - ", 1)
        return _clean_words(series), _clean_words(title)
    return _clean_words(core), ""


def parse_comic_filename(filename: str) -> dict[str, str]:
    """Return conservative ComicInfo field values inferred from a CBZ/CBR filename."""
    stem = _normalize_filename(filename)
    core, delimited_year = _split_release_delimiter(stem)
    if not core:
        return {}

    core, groups = _take_trailing_groups(core)
    inferred: dict[str, str] = {}
    if delimited_year:
        inferred["year"] = delimited_year
    _, release_groups = _extract_groups(groups, inferred)
    core = _extract_inline_count(core, inferred)
    core = _extract_inline_series_year(core, inferred)
    core = _extract_special_format(core, inferred)
    core = _extract_publisher_and_volume(core, inferred)

    # Preserve a year-based volume clue before removing annotations.
    year_groups = list(re.finditer(r"\(((?:19|20)\d{2})(?:-((?:19|20)\d{2})?)?\)", core))
    if year_groups and "series_year" not in inferred:
        inferred["series_year"] = year_groups[-1].group(1)
    core_without_annotations = re.sub(r"\([^)]*\)|\[[^]]*\]", " ", core)
    core_without_annotations = re.sub(r"\s+", " ", core_without_annotations).strip()

    # A special publication may carry its year as a bare terminal token.
    if "year" not in inferred and inferred.get("format") in {"Annual", "One-Shot", "Special"}:
        year = re.search(r"(?:^|[\s._-])((?:19|20)\d{2})$", core_without_annotations)
        if year:
            inferred["year"] = year.group(1)
            core_without_annotations = core_without_annotations[:year.start()].strip()

    series_part, title_part = _split_series_and_title(core_without_annotations)
    issue_source = title_part or series_part
    series_after_issue, issue_number = _extract_issue(
        issue_source, include_first_word=bool(title_part)
    )

    # A title section may itself begin or end with the issue token, for example
    # "Batman - #1 The Long Halloween". Keep all title text around that token.
    if title_part and issue_number:
        found = _find_issue_token(title_part, include_first_word=True)
        if found:
            remaining_title = _clean_words(title_part[:found[1]] + " " + title_part[found[2]:])
            if remaining_title:
                inferred["title"] = remaining_title
    # When a spaced dash separates series, issue number, and title, identify
    # the issue in the series-side prefix before treating the title as metadata.
    elif title_part and not issue_number:
        prefix_series, prefix_issue = _extract_issue(series_part)
        if prefix_issue:
            issue_number = prefix_issue
            series_part = prefix_series
            inferred["title"] = title_part
        else:
            inferred["title"] = title_part
    elif issue_number:
        if title_part and series_after_issue:
            inferred["title"] = series_after_issue
        series_part = series_after_issue if not title_part else series_part

    if issue_number:
        inferred["issue_number"] = issue_number

    # ComicTagger treats the last parenthetical year before the issue as the
    # volume clue. The application exposes it separately as series_year.
    if year_groups and "series_year" not in inferred:
        inferred["series_year"] = year_groups[-1].group(1)

    if "year" not in inferred:
        trailing_year = re.search(r"(?:^|[\s._-])((?:19|20)\d{2})$", core_without_annotations)
        if trailing_year:
            inferred["year"] = trailing_year.group(1)
            if not issue_number:
                series_part = _clean_words(core_without_annotations[:trailing_year.start()])

    series_value = _clean_words(series_part)
    if series_value:
        inferred["series"] = series_value
    if release_groups:
        inferred["scan_information"] = ", ".join(release_groups)
    return inferred


def parse_comic_filename_candidates(filename: str) -> list[dict[str, str]]:
    """Return a short list of plausible filename readings for provider matching."""
    primary = parse_comic_filename(filename)
    if not primary:
        return []

    readings: list[dict[str, str]] = []

    def add(reading: dict[str, str]) -> None:
        if not reading.get("series"):
            return
        key = (
            reading.get("series", "").casefold(),
            reading.get("series_year", ""),
            reading.get("title", "").casefold(),
            reading.get("issue_number", ""),
        )
        if not any((
            item.get("series", "").casefold(),
            item.get("series_year", ""),
            item.get("title", "").casefold(),
            item.get("issue_number", ""),
        ) == key for item in readings):
            readings.append(reading)

    add(dict(primary))

    # A year immediately before the issue can be part of the series name
    # or identify the series volume.
    series = str(primary.get("series") or "").strip()
    year_suffix = re.fullmatch(r"(.+?)\s+((?:19|20)\d{2})", series)
    if primary.get("issue_number") and year_suffix and not primary.get("series_year"):
        alternate = dict(primary)
        alternate["series"] = year_suffix.group(1).strip()
        alternate["series_year"] = year_suffix.group(2)
        add(alternate)

    # A pre-issue dash can separate series and title, or belong to the
    # complete series name. Preserve both readings for ComicVine.
    if primary.get("issue_number") and primary.get("title"):
        stem = _normalize_filename(filename)
        issue_position = stem.rfind(str(primary["issue_number"]))
        dash_position = stem.find(" - ")
        if issue_position >= 0 and 0 <= dash_position < issue_position:
            alternate = dict(primary)
            alternate["series"] = _clean_words(
                f"{primary.get('series', '')} - {primary.get('title', '')}"
            )
            alternate.pop("title", None)
            add(alternate)

    # The immediate parent folder can provide series-year evidence.
    path = PurePosixPath(filename.replace("\\", "/"))
    folder = re.fullmatch(r"(.+?)\s*(?:\(|\[)((?:19|20)\d{2})(?:\)|\])", path.parent.name)
    if folder:
        folder_series = _clean_words(folder.group(1)).casefold()
        for reading in readings:
            if folder_series == str(reading.get("series") or "").casefold() and not reading.get("series_year"):
                reading["series_year"] = folder.group(2)

    return readings
