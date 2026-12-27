"""Shared Unicode-aware text matching and issue-number normalization."""
from __future__ import annotations

import re
import unicodedata
from typing import Any


def match_key(value: Any) -> str:
    """Return a normalized search key without discarding meaningful title words.

    A trailing article written as ", The" is moved to the front, so
    "Batman, The" matches "The Batman". Leading articles remain significant:
    "The Batman" does not match "Batman".
    """
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(character for character in text if not unicodedata.combining(character))
    text = text.replace("&", " and ")
    text = re.sub(r"\s*\((?:19|20)\d{2}\)\s*", " ", text)
    text = re.sub(
        r"\b(?:19|20)\d{2}\b(?=\s+(?:annual|one[ -]?shot|special)\b)",
        " ",
        text,
    )

    trailing_article = re.search(r",\s*the\s*$", text)
    if trailing_article:
        text = f"the {text[:trailing_article.start()]}"

    # Unicode-aware word tokens retain letters and digits from non-Latin scripts.
    return " ".join(re.findall(r"[^\W_]+", text, flags=re.UNICODE))


def normalize_issue_number(value: Any) -> str:
    """Normalize zero-padded numeric issue values while retaining decimals/suffixes."""
    raw = str(value if value is not None else "").strip().casefold()
    match = re.fullmatch(r"0*(\d+)(?:\.(\d+))?([a-z]{0,3})", raw)
    if not match:
        return raw
    whole, fraction, suffix = match.groups()
    normalized = str(int(whole))
    if fraction is not None:
        normalized += "." + fraction
    return normalized + suffix
