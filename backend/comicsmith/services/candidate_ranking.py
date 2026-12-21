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
    return " ".join(re.findall(r"[a-z0-9]+", value))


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
) -> list[RankedVolume]:
    """Rank results using independent evidence; scores are not probabilities."""
    ranked: list[RankedVolume] = []
    wanted_title = normalize_title(series)
    wanted_publisher = normalize_title(publisher)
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
        normalized_best = normalize_title(best_name)
        ratio = SequenceMatcher(None, wanted_title, normalized_best).ratio() if wanted_title else 0
        # Multi-word searches such as "Batman Daylight" must still retain
        # the parent "Batman" volume as a lower-ranked candidate, while an
        # exact collected-edition title receives the strongest title score.
        wanted_tokens = set(wanted_title.split())
        candidate_tokens = set(normalized_best.split())
        token_overlap = bool(wanted_tokens and candidate_tokens) and (
            wanted_tokens.issubset(candidate_tokens) or candidate_tokens.issubset(wanted_tokens)
        )
        if wanted_title:
            points = 50 if ratio == 1 else 35 if ratio >= 0.88 else 18 if ratio >= 0.72 else 8 if token_overlap else -15
            status = "exact" if ratio == 1 else "close" if ratio >= 0.88 else "partial" if ratio >= 0.72 or token_overlap else "conflict"
            score += points
            evidence.append(CandidateEvidence("series_title", status, points, series, best_name,
                "Series title/alias similarity supports this candidate." if points > 0 else "Series title differs substantially."))

        provider = volume.get("publisher")
        provider_name = provider.get("name") if isinstance(provider, dict) else provider
        if wanted_publisher:
            actual = normalize_title(str(provider_name or ""))
            if actual:
                match = actual == wanted_publisher
                points = 20 if match else -12
                score += points
                evidence.append(CandidateEvidence("publisher", "match" if match else "conflict", points,
                    publisher, str(provider_name), "Publisher matches." if match else "Publisher differs."))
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
            points = 100 if same else 0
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
