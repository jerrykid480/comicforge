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
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    folded: list[str] = []
    previous_base_is_latin = False
    for character in decomposed:
        if unicodedata.category(character).startswith("M"):
            # Fold Latin accents, but retain meaningful marks in scripts such as
            # Japanese, Cyrillic, Arabic, and Indic writing systems.
            if not previous_base_is_latin:
                folded.append(character)
            continue
        folded.append(character)
        previous_base_is_latin = "LATIN" in unicodedata.name(character, "")
    text = "".join(folded).replace("&", " and ")
    text = re.sub(r"\s*\((?:19|20)\d{2}\)\s*", " ", text)
    text = re.sub(
        r"\b(?:19|20)\d{2}\b(?=\s+(?:annual|one[ -]?shot|special)\b)",
        " ",
        text,
    )

    trailing_article = re.search(r",\s*the\s*$", text)
    if trailing_article:
        text = f"the {text[:trailing_article.start()]}"

    # Include combining marks with their preceding token. This is required for
    # scripts whose spelling depends on marks, including Japanese kana.
    tokens: list[str] = []
    current: list[str] = []
    for character in text:
        category = unicodedata.category(character)
        if category[0] in {"L", "N"} or (category[0] == "M" and current):
            current.append(character)
        else:
            if current:
                tokens.append(unicodedata.normalize("NFC", "".join(current)))
                current = []
    if current:
        tokens.append(unicodedata.normalize("NFC", "".join(current)))
    return " ".join(tokens)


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
