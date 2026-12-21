"""Conservative parser for common comic archive filenames.

The parser only emits fields supported by recognizable filename conventions.
It never guesses publisher, credits, characters, or other catalog metadata.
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
    "digital": "Digital",
    "tpb": "Trade Paperback",
    "trade paperback": "Trade Paperback",
    "hc": "Hard Cover",
    "hardcover": "Hard Cover",
    "hard cover": "Hard Cover",
    "graphic novel": "Graphic Novel",
    "annual": "Annual",
    "one-shot": "One-Shot",
    "one shot": "One-Shot",
    "special": "Special",
    "oneshot": "One-Shot",
    "manga": "Manga",
    "ogn": "Graphic Novel",
    "gn": "Graphic Novel",
    "os": "One-Shot",
}
_RELEASE_MARKERS = {"c2c", "c2c scan", "complete"}
# ComicTagger's IssueString supports negative, decimal, prefixed, suffixed,
# and compound issue-number forms.
_ISSUE_TOKEN = r"(?:[A-Za-z]{1,2})?-?\d+(?:\.\d+)?(?:-\d+)?[A-Za-z]{0,3}"
_ISSUE_AT_END_RE = re.compile(rf"(?:^|[\s._-])#?({_ISSUE_TOKEN})$", re.IGNORECASE)
_BARE_YEAR_RE = re.compile(r"^(?:19|20)\d{2}$")


def _clean_words(value: str) -> str:
    value = value.replace("_", " ")
    value = re.sub(r"(?<=[A-Za-z])\.(?=[A-Za-z])", " ", value)
    return re.sub(r"\s+", " ", value).strip(" ._- ")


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


def _extract_issue(value: str) -> tuple[str, str | None]:
    explicit = re.search(rf"#\s*({_ISSUE_TOKEN})(?=$|[\s._-])", value, re.IGNORECASE)
    if explicit:
        prefix = (value[:explicit.start()] + " " + value[explicit.end():]).strip()
        return _clean_words(prefix), explicit.group(1)

    trailing = _ISSUE_AT_END_RE.search(value)
    if trailing:
        issue_number = trailing.group(1)
        # An unmarked four-digit year is not a reliable issue-number clue.
        if _BARE_YEAR_RE.fullmatch(issue_number):
            return _clean_words(value), None
        return _clean_words(value[:trailing.start()]), issue_number
    return _clean_words(value), None


def parse_comic_filename(filename: str) -> dict[str, str]:
    """Return conservative ComicInfo field values inferred from a CBZ/CBR filename."""
    name = PurePosixPath(filename.replace("\\", "/")).name
    stem = unquote(_EXTENSION_RE.sub("", name)).replace("+", " ").strip()
    # ComicTagger handles archives whose URL-encoded parentheses were
    # partially decoded into _28 and _29 placeholders.
    if stem.count("_28") > 1 and stem.count("_29") > 1:
        stem = stem.replace("_28", "(").replace("_29", ")")
    # ComicTagger recognizes --YYYY-- as an alternate publication-year
    # notation before treating other double-dash text as release remainder.
    delimited_year = re.search(r"--((?:19|20)\d{2})--", stem)
    if delimited_year:
        delimited_publication_year = delimited_year.group(1)
    else:
        delimited_publication_year = None
    # Double-dash and double-underscore are established release-name
    # delimiters. Text after the first delimiter is normally release
    # remainder, except for the explicit year notation handled above.
    stem = re.split(r"(?:--|__)", stem, maxsplit=1)[0].rstrip(" ._-")
    if not stem:
        return {}

    core, groups = _take_trailing_groups(stem)
    inferred: dict[str, str] = {}
    if delimited_publication_year:
        inferred["year"] = delimited_publication_year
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
        publisher_group = {"dc": "DC Comics", "dc comics": "DC Comics", "marvel": "Marvel"}.get(group.casefold())
        if publisher_group and "publisher" not in inferred:
            inferred["publisher"] = publisher_group
            continue
        count_match = _COUNT_RE.fullmatch(group)
        if count_match and "count" not in inferred:
            inferred["count"] = count_match.group(1)
            continue
        volume_match = _VOLUME_RE.fullmatch(group)
        if volume_match and "volume" not in inferred:
            inferred["volume"] = volume_match.group(1)
            continue
        normalized = re.sub(r"\s+", " ", group.casefold()).strip()
        combined_digital = re.fullmatch(r"digital\s*[-:]\s*(.+)", group, re.IGNORECASE)
        if combined_digital:
            inferred["format"] = "Digital"
            format_seen = True
            release_groups.append(combined_digital.group(1).strip())
            continue
        if normalized in _FORMATS:
            inferred["format"] = _FORMATS[normalized]
            format_seen = True
            continue
        if normalized in _RELEASE_MARKERS or format_seen or release_groups:
            release_groups.append(group)

    # ComicTagger accepts an inline "of N" issue-count suffix as well
    # as the parenthesized form handled by trailing-group parsing.
    inline_count = re.search(r"(?:^|\\s)of\\s+(\\d+)\\s*$", core, re.IGNORECASE)
    if inline_count and "count" not in inferred:
        inferred["count"] = inline_count.group(1)
        core = core[:inline_count.start()].rstrip()

    # Recognize special issue labels embedded in common filename stems.
    # These labels describe the publication, not part of the series title.
    for marker, label in ((r"one[ -]?shot", "One-Shot"), (r"annual", "Annual"), (r"special", "Special"), (r"ogn", "Graphic Novel"), (r"gn", "Graphic Novel"), (r"os", "One-Shot")):
        marker_match = re.search(rf"(?<![A-Za-z]){marker}(?![A-Za-z])", core, re.IGNORECASE)
        if marker_match:
            inferred.setdefault("format", label)
            core = (core[:marker_match.start()] + " " + core[marker_match.end():]).strip()

    # A bare terminal year after a special-issue marker is publication year,
    # not an issue number (for example, "Batman Annual 2024").
    if "year" not in inferred:
        terminal_year = re.search(r"(?:^|[\s._-])((?:19|20)\d{2})$", core)
        if terminal_year and inferred.get("format") in {"Annual", "One-Shot", "Special"}:
            inferred["year"] = terminal_year.group(1)
            core = core[:terminal_year.start()].strip()

    # Recognize publisher prefixes only when separated from the series by a
    # clear delimiter, avoiding false positives inside series names.
    publisher_prefix = re.match(r"^(DC Comics|DC|Marvel)\s+-\s+", core, re.IGNORECASE)
    if publisher_prefix and "publisher" not in inferred:
        publisher_name = publisher_prefix.group(1).casefold()
        inferred["publisher"] = "DC Comics" if publisher_name in {"dc", "dc comics"} else "Marvel"
        core = core[publisher_prefix.end():]

    # Also recognize explicit volume tokens outside parentheses, such as v1.
    volume_match = re.search(r"(?<!\w)(?:v|vol\.?|volume)\s*(\d+)(?!\w)", core, re.IGNORECASE)
    if volume_match and "volume" not in inferred:
        inferred["volume"] = volume_match.group(1)
        core = (core[:volume_match.start()] + " " + core[volume_match.end():]).strip()

    # A year embedded beside the series title is a series-run clue when a
    # separate trailing year group already supplied the issue publication year.
    # Example: "Nightwing (2024) #145 (2027)".
    embedded_years = list(re.finditer(r"\(((?:19|20)\d{2})(?:-((?:19|20)\d{2})?)?\)", core))
    if embedded_years and "series_year" not in inferred:
        inferred["series_year"] = embedded_years[-1].group(1)

    # Parenthesized series years and other annotations are not issue metadata.
    core = re.sub(r"\([^)]*\)|\[[^]]*\]", " ", core)
    core = re.sub(r"\s+", " ", core).strip()

    # A spaced dash is the clearest common delimiter between series and issue title.
    series_part = core
    issue_part = ""
    if " - " in core:
        series_part, issue_part = core.split(" - ", 1)
        issue_part = _clean_words(issue_part)
    else:
        series_part = core

    # ComicTagger-style filenames often put the issue number before the title,
    # for example "Batman 001 - The Long Halloween". Check that prefix before
    # treating it as a series name. The number is unambiguous because it is
    # separated from the title by the spaced-dash delimiter.
    issue_source = issue_part or series_part
    remaining, issue_number = _extract_issue(issue_source)
    if issue_part and not issue_number:
        prefix_series, prefix_issue_number = _extract_issue(series_part)
        if prefix_issue_number:
            issue_number = prefix_issue_number
            remaining = issue_part
            series_part = prefix_series

    if issue_number:
        inferred["issue_number"] = issue_number
        if issue_part:
            if remaining:
                inferred["title"] = remaining
            series_value = _clean_words(series_part)
        else:
            series_value = remaining
    else:
        series_value = _clean_words(series_part)
        if issue_part:
            inferred["title"] = issue_part

    # A year at the end of the ungrouped core is accepted only when clearly
    # parenthesized or separated as a terminal four-digit year.
    if "year" not in inferred:
        year_match = re.search(r"(?:^|[\s._-])((?:19|20)\d{2})$", core)
        if year_match:
            inferred["year"] = year_match.group(1)
            if not issue_number:
                series_value = _clean_words(core[:year_match.start()])

    if series_value:
        inferred["series"] = series_value
    if release_groups:
        inferred["scan_information"] = ", ".join(release_groups)

    return inferred
