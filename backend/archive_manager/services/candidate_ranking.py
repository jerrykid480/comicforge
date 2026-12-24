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
    value = re.sub(r"\s*\((?:19|20)\d{2}\)\s*", " ", value)
    value = re.sub(r"\b(?:19|20)\d{2}\b(?=\s+(?:annual|one[ -]?shot|special)\b)", " ", value)
    tokens = re.findall(r"[a-z0-9]+", value)
    # Ignore a leading article when matching series titles.
    if tokens and tokens[0] == "the":
        tokens = tokens[1:]
    return " ".join(tokens)


def composite_series_title_match(
    series: str | None,
    title: str | None,
    publication_format: str | None,
    series_year: str | int | None,
    candidate_title: str | None,
    candidate_start_year: str | int | None = None,
    writer: str | None = None,
) -> bool:
    """Match a ComicVine volume against the combined ComicInfo identity fields.

    A candidate may contain descriptive words distributed across ComicInfo
    Series, Title, Format, and the separately tracked series start year.
    This is deliberately conservative: the candidate must begin with the
    complete normalized Series value, and every remaining candidate token
    must be explained by the other metadata fields.
    """
    base = normalize_title(series)
    candidate = normalize_title(candidate_title)
    if not base or not candidate:
        return False
    # Parenthetical volume years and harmless leading-article differences
    # normalize away without changing the user's preferred Series value.
    if base == candidate:
        return True
    base_tokens = base.split()
    candidate_tokens = candidate.split()
    if len(candidate_tokens) <= len(base_tokens):
        return False
    if candidate_tokens[:len(base_tokens)] != base_tokens:
        return False

    suffix = candidate_tokens[len(base_tokens):]
    # ComicVine volume names often insert grammatical connectors between the
    # base series and a creator/edition descriptor (for example, "by" in
    # "Daredevil by Chip Zdarsky Omnibus"). These words are structural, not
    # identity evidence, so require the meaningful suffix tokens to be
    # explained by the ComicInfo fields while allowing a small connector set.
    connector_tokens = {"a", "an", "and", "by", "of", "the"}
    meaningful_suffix = [token for token in suffix if token not in connector_tokens]
    if not meaningful_suffix:
        return False
    raw_title = str(title or "").strip()
    support = set(normalize_title(raw_title).split())
    # A creator-led volume explicitly uses "by [creator]". Treat the
    # following contiguous name as Writer evidence, rather than allowing
    # writer tokens to explain arbitrary words elsewhere in the volume name.
    writer_tokens = normalize_title(writer).split()
    creator_suffix_tokens: list[str] = []
    if "by" in suffix and writer_tokens:
        by_index = suffix.index("by")
        after_by = suffix[by_index + 1:]
        if after_by[:len(writer_tokens)] == writer_tokens:
            creator_suffix_tokens = writer_tokens
    support.update(creator_suffix_tokens)

    # Recognized collected-edition labels may follow a verified creator name
    # without requiring ComicInfo Format to be populated. They are not
    # sufficient on their own to turn a plain series into a composite match.
    edition_descriptor_tokens = {
        "omnibus", "compendium", "deluxe", "absolute", "edition",
        "hardcover", "paperback", "trade", "collection",
    }
    if creator_suffix_tokens:
        creator_end = suffix.index("by") + 1 + len(creator_suffix_tokens)
        trailing_tokens = suffix[creator_end:]
        support.update(
            token for token in trailing_tokens
            if token in edition_descriptor_tokens
        )
    # normalize_title intentionally ignores a leading article when comparing
    # standalone titles. In a composite volume name, that same article may
    # occur after the base series (for example, "BRZRKR: The Bleeding Tide").
    # Preserve it as supported suffix evidence when it begins the ComicInfo
    # Title field, rather than rejecting an otherwise exact composite match.
    if re.match(r"^the\b", raw_title, flags=re.IGNORECASE):
        support.add("the")
    normalized_format = normalize_title(publication_format)
    format_tokens = normalized_format.split() if normalized_format else []
    support.update(format_tokens)
    year = str(series_year).strip() if series_year is not None else ""
    if year.isdigit():
        support.add(year)
    if not set(meaningful_suffix).issubset(support):
        return False
    if format_tokens and not set(format_tokens).issubset(suffix):
        return False
    if year and year not in suffix:
        provider_year = str(candidate_start_year or "").strip()
        title_years = set(re.findall(r"\b(?:19|20)\d{2}\b", str(candidate_title or "")))
        if year not in title_years and provider_year != year:
            return False
    return True


_PUBLISHER_ALIASES = {
    "dc": "dc", "dc comics": "dc", "dc entertainment": "dc",
    "marvel": "marvel", "marvel comics": "marvel", "marvel entertainment": "marvel",
    "image": "image", "image comics": "image",
    "dark horse": "dark horse", "dark horse comics": "dark horse",
    "idw": "idw", "idw publishing": "idw",
    "valiant": "valiant", "valiant comics": "valiant", "valiant entertainment": "valiant",
}


# A small baseline preference for established publishers. This is used only
# when neither ComicInfo metadata nor confirmed series history identifies a
# publisher, and is deliberately weaker than title/year/issue evidence.
_PUBLISHER_PRIORITY = {
    "dc": 12,
    "marvel": 12,
    "image": 10,
    "idw": 8,
    "dark horse": 8,
    "valiant": 6,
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
    publication_format: str | None = None,
    title: str | None = None,
    writer: str | None = None,
) -> list[RankedVolume]:
    """Rank results using independent evidence; scores are not probabilities."""
    ranked: list[RankedVolume] = []
    wanted_title = normalize_title(series)
    wanted_titles = [wanted_title] if wanted_title else []
    normalized_format = normalize_title(publication_format)
    if wanted_title and normalized_format:
        wanted_titles.append(normalize_title(f"{series} {publication_format}"))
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
        best_name = max(names, key=lambda name: max((SequenceMatcher(None, wanted, normalize_title(name)).ratio() for wanted in wanted_titles), default=0), default="")
        ratio = max((SequenceMatcher(None, wanted, normalize_title(best_name)).ratio() for wanted in wanted_titles), default=0)
        composite_match = composite_series_title_match(
            series, title, publication_format, year, best_name, volume.get("start_year"), writer,
        )
        if wanted_title:
            best_tokens = normalize_title(best_name).split()
            wanted_tokens = wanted_title.split()
            is_unexplained_extension = (
                len(best_tokens) > len(wanted_tokens)
                and best_tokens[:len(wanted_tokens)] == wanted_tokens
                and not composite_match
            )
            # A longer ComicVine series name that starts with the supplied
            # Series is not a safe match unless Title, Format, or series-year
            # metadata explains its additional words. Do not let publisher or
            # publication-year points rescue an unsupported Annual/Special/etc.
            if is_unexplained_extension:
                points = -35
                status = "conflict"
            else:
                points = 50 if ratio == 1 else 45 if composite_match else 35 if ratio >= 0.88 else 18 if ratio >= 0.72 else -15
                status = "composite" if composite_match and normalize_title(best_name) != wanted_title else "exact" if ratio == 1 else "close" if ratio >= 0.88 else "partial" if ratio >= 0.72 else "conflict"
            score += points
            evidence.append(CandidateEvidence("series_title", status, points, series, best_name,
                "Series title/alias similarity supports this candidate." if points > 0 else "Series title differs substantially."))
        if normalized_format:
            format_match = any(re.search(rf"\b{re.escape(normalized_format)}\b", normalize_title(name)) for name in names)
            format_points = 8 if format_match else 0
            score += format_points
            evidence.append(CandidateEvidence("publication_format", "match" if format_match else "unknown", format_points,
                publication_format, best_name if format_match else None,
                "Candidate title explicitly includes the filename publication format." if format_match else
                "Candidate title does not explicitly identify this publication format."))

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
                    "Publisher matches the preference learned from confirmed application series history."
                    if match and from_history else
                    "Publisher differs from the preference learned from confirmed application series history; alternate publishers remain eligible."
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
        else:
            actual = normalize_publisher(str(provider_name or ""))
            points = _PUBLISHER_PRIORITY.get(actual, 0)
            score += points
            evidence.append(CandidateEvidence(
                "publisher_priority",
                "preferred" if points else "neutral",
                points,
                None,
                str(provider_name) if provider_name else None,
                "Established-publisher preference applies because no publisher was supplied or learned."
                if points else
                "No established-publisher preference applies; this publisher remains fully eligible.",
            ))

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
        if not normalized_format:
            evidence.append(CandidateEvidence("publication_format", "match" if fmt else "unknown",
                0, None, fmt, explanation))
        ranked.append(RankedVolume(volume=volume, score=score, evidence=tuple(evidence)))

    return sorted(ranked, key=lambda item: (item.score, int(item.volume.get("id") or 0)), reverse=True)
