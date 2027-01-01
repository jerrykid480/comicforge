"""Shared Unicode-aware text matching and issue-number normalization."""
from __future__ import annotations

import re
import unicodedata
from decimal import Decimal
from fractions import Fraction
from typing import Any

_VULGAR_FRACTIONS = "¼½¾⅐⅑⅒⅓⅔⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞"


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

    tokens: list[str] = []
    # Include combining marks with their preceding token. This is required for
    # scripts whose spelling depends on marks, including Japanese kana.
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


def _fraction_as_decimal(value: str) -> str | None:
    """Convert a fraction to a decimal only when its expansion is finite."""
    vulgar = next((character for character in value if character in _VULGAR_FRACTIONS), None)
    if vulgar:
        fraction = Fraction(str(unicodedata.numeric(vulgar)))
        whole_text = value[:value.index(vulgar)].strip()
        whole = int(whole_text) if whole_text else 0
        suffix = value[value.index(vulgar) + 1:]
    else:
        match = re.fullmatch(r"(?:(\d+)\s+)?(\d+)[/⁄](\d+)([a-z]{0,3})", value)
        if not match:
            return None
        whole_text, numerator_text, denominator_text, suffix = match.groups()
        whole = int(whole_text) if whole_text else 0
        denominator = int(denominator_text)
        if denominator == 0:
            return None
        fraction = Fraction(int(numerator_text), denominator)

    result = Fraction(whole, 1) + fraction
    denominator = result.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    if denominator != 1:
        return None

    scale = max(twos, fives)
    scaled = result.numerator * (2 ** (scale - twos)) * (5 ** (scale - fives))
    digits = str(scaled).zfill(scale + 1)
    rendered = digits if scale == 0 else f"{digits[:-scale]}.{digits[-scale:]}"
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return (rendered or "0") + suffix


def normalize_issue_number(value: Any) -> str:
    """Canonicalize numeric issue values, including decimal and fraction forms.

    Equivalent values such as 1.50, 1.5, 1/2, and ½ receive the same key.
    Nonnumeric labels and unsupported recurring fractions remain unchanged.
    """
    raw = str(value if value is not None else "").strip().casefold()
    if not raw:
        return ""

    sign = ""
    unsigned = raw
    if unsigned.startswith("-"):
        sign, unsigned = "-", unsigned[1:]

    fraction_value = _fraction_as_decimal(unsigned)
    if fraction_value is not None:
        return sign + fraction_value

    # Keep existing negative integer/label handling exactly as it was.
    if sign and "." not in unsigned:
        return raw

    match = re.fullmatch(r"(-?)0*(\d+)(?:\.(\d+))?([a-z]{0,3})", raw)
    if not match:
        return raw
    sign, whole, fractional, suffix = match.groups()
    number = Decimal(whole + ("." + fractional if fractional is not None else ""))
    normalized = format(number, "f")
    if "." in normalized:
        normalized = normalized.rstrip("0").rstrip(".")
    return sign + (normalized or "0") + suffix
