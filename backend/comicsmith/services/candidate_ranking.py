"""Explainable ranking of ComicVine volume candidates."""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any


def normalize_title(value: str | None) -> str:
    if not value:
        return ""
    value = value.casefold().replace("&", " and ")
    value = re.sub(r"\b(tmnt)\b", "teenage mutant ninja turtles", value)
    tokens = re.findall(r"[a-z0-9]+", value)
    # Ignore a leading article when matching series titles.
    if tokens and tokens[0] == "the":
        tokens = tokens[1:]
    return " ".join(tokens)


_PUBLISHER_ALIASES = {
    "dc": "dc", "dc comics": "dc", "dc entertainment": "dc",
    "marvel": "marvel", "marvel comics": "marvel", "marvel entertainment": "marvel",
    "image": "image", "image comics": "image",
    "dark horse": "dark horse", "dark horse comics": "dark horse",
    "idw": "idw", "idw publishing": "idw",
    "valiant": "valiant", "valiant comics": "valiant", "valiant entertainment": "valiant",
}


def normalize_publisher(value: str | None) -> str:
    """Normalize common publisher naming variants without conflating imprints."""
    normalized = normalize_title(value)
    if not normalized:
        return ""
    tokens = normalized.split()
    while tokens and tokens[-1] in {
        "inc", "incorporated", "llc", "ltd", "limited", "company", "co",
    }:
        tokens.pop()
    normalized = " ".join(tokens)
    return _PUBLISHER_ALIASES.get(normalized, normalized)


def infer_confirmed_publisher(history_rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Infer a publisher only when all known confirmed rows agree.

    Conflicting publisher history is treated as ambiguous. This is a ranking
    preference only, never a filter that removes alternate-publisher results.
    """
    known = [
        row for row in history_rows
        if isinstance(row, dict) and str(row.get("publisher") or "").strip()
    ]
    by_normalized: dict[str, list[dict[str, Any]]] = {}
    for row in known:
        normalized = normalize_publisher(str(row["publisher"]))
        if normalized:
            by_normalized.setdefault(normalized, []).append(row)
    if len(by_normalized) != 1:
        return None
    rows = next(iter(by_normalized.values()))
    return {
        "publisher": str(rows[0]["publisher"]).strip(),
        "confirmed_volume_count": len(rows),
        "volume_ids": [row.get("volume_id") for row in rows if row.get("volume_id") is not None],
    }


@dataclass(frozen=True, slots=True)
class CandidateEvidence:
    code: str
    status: str
    score: int
    observed: str | None
    candidate: str | None
    explanation: str


@dataclass(frozen=True, slots=True)
class RankedVolume:
    volume: dict[str, Any]
    score: int
    evidence: tuple[CandidateEvidence, ...]


def infer_publication_format(volume: dict[str, Any]) -> tuple[str | None, str]:
    """Infer format only from explicit descriptive text, never from issue number."""
    text = " ".join(str(volume.get(key) or "") for key in ("name", "deck", "description", "aliases")).casefold()
    rules = (
        ("omnibus", r"\bomnibus\b"),
        ("compendium", r"\bcompendium\b"),
        ("trade paperback", r"\b(?:tpb|trade paperback)\b"),
        ("hardcover", r"\b(?:hardcover|hard cover|\bhc\b)"),
        ("deluxe edition", r"\bdeluxe edition\b"),
        ("absolute edition", r"\babsolute edition\b"),
        ("complete collection", r"\bcomplete collection\b"),
        ("graphic novel", r"\bgraphic novel\b"),
        ("manga omnibus", r"\bmanga omnibus\b"),
    )
    for label, pattern in rules:
        if re.search(pattern, text):
            return label, "Format inferred from explicit ComicVine title/description text."
    return None, "ComicVine did not expose a reliable format signal for this record."


def rank_volume_candidates(
    candidates: list[dict[str, Any]],
    *,
    series: str | None = None,
    publisher: str | None = None,
    year: str | int | None = None,
    previous_volume_id: int | None = None,
    publisher_source: str = "provided",
) -> list[RankedVolume]:
    """Rank results using independent evidence; scores are not probabilities."""
    ranked: list[RankedVolume] = []
    wanted_title = normalize_title(series)
    wanted_publisher = normalize_publisher(publisher)
    wanted_year = str(year).strip() if year is not None else None

    for volume in candidates:
        evidence: list[CandidateEvidence] = []
        score = 0
        names = [str(volume.get("name") or "")]
        aliases = volume.get("aliases")
        if isinstance(aliases, str):
            names.extend(line.strip() for line in aliases.splitlines() if line.strip())
        elif isinstance(aliases, list):
            names.extend(str(item) for item in aliases if item)
        best_name = max(names, key=lambda name: SequenceMatcher(None, wanted_title, normalize_title(name)).ratio(), default="")
        ratio = SequenceMatcher(None, wanted_title, normalize_title(best_name)).ratio() if wanted_title else 0
        if wanted_title:
            points = 50 if ratio == 1 else 35 if ratio >= 0.88 else 18 if ratio >= 0.72 else -15
            status = "exact" if ratio == 1 else "close" if ratio >= 0.88 else "partial" if ratio >= 0.72 else "conflict"
            score += points
            evidence.append(CandidateEvidence("series_title", status, points, series, best_name,
                "Series title/alias similarity supports this candidate." if points > 0 else "Series title differs substantially."))

        provider = volume.get("publisher")
        provider_name = provider.get("name") if isinstance(provider, dict) else provider
        if wanted_publisher:
            actual = normalize_publisher(str(provider_name or ""))
            if actual:
                match = actual == wanted_publisher
                from_history = publisher_source == "confirmed_history"
                points = (24 if match else -8) if from_history else (40 if match else -25)
                status = "match" if match else "different" if from_history else "conflict"
                explanation = (
                    "Publisher matches the preference learned from confirmed ComicSmith series history."
                    if match and from_history else
                    "Publisher differs from the preference learned from confirmed ComicSmith series history; alternate publishers remain eligible."
                    if from_history else
                    "Publisher matches the comic's supplied publisher metadata."
                    if match else
                    "Publisher conflicts with the comic's supplied publisher metadata."
                )
                score += points
                evidence.append(CandidateEvidence("publisher", status, points,
                    publisher, str(provider_name), explanation))
            else:
                evidence.append(CandidateEvidence("publisher", "unknown", 0, publisher, None,
                    "No publisher value was supplied by the provider."))

        start_year = str(volume.get("start_year") or "").strip()
        if wanted_year:
            if start_year and start_year == wanted_year:
                score += 20
                evidence.append(CandidateEvidence("start_year", "match", 20, wanted_year, start_year, "Series start year matches."))
            elif start_year and wanted_year.isdigit() and start_year.isdigit() and abs(int(start_year)-int(wanted_year)) == 1:
                score += 8
                evidence.append(CandidateEvidence("start_year", "near", 8, wanted_year, start_year, "Series start year is one year away."))
            elif start_year:
                score -= 8
                evidence.append(CandidateEvidence("start_year", "conflict", -8, wanted_year, start_year, "Series start year differs."))
            else:
                evidence.append(CandidateEvidence("start_year", "unknown", 0, wanted_year, None, "No series start year was supplied."))

        if previous_volume_id is not None:
            same = volume.get("id") == previous_volume_id
            # History is a tie-breaker, never stronger than current metadata evidence.
            points = 10 if same else 0
            score += points
            evidence.append(CandidateEvidence("previous_volume_id", "match" if same else "not_match", points,
                str(previous_volume_id), str(volume.get("id")) if volume.get("id") is not None else None,
                "Previously saved ComicVine volume ID matches." if same else
                "This is not the previously saved volume ID; the saved ID remains a separate verification signal."))

        fmt, explanation = infer_publication_format(volume)
        evidence.append(CandidateEvidence("publication_format", "match" if fmt else "unknown",
            0, None, fmt, explanation))
        ranked.append(RankedVolume(volume=volume, score=score, evidence=tuple(evidence)))

    return sorted(ranked, key=lambda item: (item.score, int(item.volume.get("id") or 0)), reverse=True)
