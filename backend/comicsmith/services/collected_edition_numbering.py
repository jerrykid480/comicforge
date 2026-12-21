"""Numbering semantics for collected comic editions.

ComicInfo Number is preserved verbatim. An explicit range such as 2-7 is
interpreted as the original issues collected, not the collection's own issue
or volume number. Provider numbering is kept in separate fields by callers.
"""
from __future__ import annotations

from dataclasses import dataclass
import re


_RANGE_RE = re.compile(
    r"^\\s*(?P<start>\\d+(?:\\.\\d+)?)\\s*[-–]\\s*"
    r"(?P<end>\\d+(?:\\.\\d+)?)\\s*$"
)


@dataclass(frozen=True, slots=True)
class IssueRange:
    """An inclusive range of original issues contained in a collection."""

    start: str
    end: str
    raw: str


def parse_collected_issue_range(value: object) -> IssueRange | None:
    """Parse an explicit numeric range; ordinary issue numbers return None.

    The original string is retained exactly in raw. This deliberately
    does not infer a range from a provider's volume or publication number.
    """
    if value is None:
        return None
    raw = str(value)
    match = _RANGE_RE.fullmatch(raw)
    if not match:
        return None

    start = match.group("start")
    end = match.group("end")
    from decimal import Decimal, InvalidOperation

    try:
        if Decimal(start) > Decimal(end):
            return None
    except InvalidOperation:
        return None
    return IssueRange(start=start, end=end, raw=raw)
