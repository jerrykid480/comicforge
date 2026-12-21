"""Read provider identifiers from existing ComicInfo Notes without rewriting them."""
from __future__ import annotations

import re

# Supports ComicTagger/Mylar CVDB and Issue ID stamps, Comicbox URNs,
# and explicit ComicVine issue URLs. Only issue identifiers are returned.
_PATTERNS = (
    re.compile(r"\[\s*CVDB\s*[-:#]?\s*(\d+)\s*\]", re.I),
    re.compile(r"\[\s*comicvine\s*:\s*(?:issue\s*id\s*)?(\d+)\s*\]", re.I),
    re.compile(r"using\s+info\s+from\s+comic\s*vine[^\[]*\[\s*issue\s+id\s+(\d+)\s*\]", re.I),
    re.compile(r"urn:comicvine:issue:(\d+)\b", re.I),
    re.compile(r"comicvine\.gamespot\.com/api/issue/4000-(\d+)", re.I),
    re.compile(r"comicvine\.gamespot\.com/[^\s\]]*/issue-?(\d+)", re.I),
)


def extract_comicvine_issue_ids(notes: str | None) -> tuple[int, ...]:
    """Return unique ComicVine issue IDs in source order.

    Human prose and unrelated provider IDs are ignored. Values are bounded
    to positive 32-bit integers to avoid malformed or hostile input.
    """
    if not notes:
        return ()
    matches: list[tuple[int, int]] = []
    for pattern in _PATTERNS:
        for match in pattern.finditer(notes):
            value = int(match.group(1))
            if 0 < value <= 2_147_483_647:
                matches.append((match.start(1), value))
    found: list[int] = []
    for _, value in sorted(matches):
        if value not in found:
            found.append(value)
    return tuple(found)
