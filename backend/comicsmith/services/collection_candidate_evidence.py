"""Evidence comparison for collected-edition provider candidates.

Contained original issue ranges and the provider's own publication numbering
are independent dimensions. This module deliberately never compares one to
the other.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

import re

from comicsmith.services.collected_edition_numbering import IssueRange, parse_collected_issue_range


_COLLECTION_RANGE_RE = re.compile(
    r"\b(?:collects?|collecting|contains?|includes?|reprints?)\b"
    r"[^.!?]{0,160}?#?\s*(\d+(?:\.\d+)?)\s*(?:-|to|through)\s*#?\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)


def extract_contained_issue_range(text: str | None) -> IssueRange | None:
    """Extract an original-issue range only when ComicVine describes contents."""
    if not text:
        return None
    match = _COLLECTION_RANGE_RE.search(text)
    if not match:
        return None
    return parse_collected_issue_range(f"{match.group(1)}-{match.group(2)}")

_COLLECTION_COUNT_RE = re.compile(
    r"\b(?:collects?|collecting|contains?|includes?|reprints?)\b"
    r"[^.!?]{0,100}?\b(\d+)\s+issues?\b",
    re.IGNORECASE,
)


def extract_collection_issue_count(text: str | None) -> int | None:
    """Extract an issue count only from explicit collection-content language."""
    if not text:
        return None
    match = _COLLECTION_COUNT_RE.search(text)
    if not match:
        return None
    count = int(match.group(1))
    return count if 1 <= count <= 500 else None


def _expected_issue_count(issue_range: IssueRange) -> int | None:
    try:
        start = Decimal(issue_range.start)
        end = Decimal(issue_range.end)
        if start != start.to_integral_value() or end != end.to_integral_value():
            return None
        count = int(end - start) + 1
        return count if 1 <= count <= 500 else None
    except (InvalidOperation, ValueError):
        return None


@dataclass(frozen=True, slots=True)
class CollectionCandidate:
    """Normalized provider data for one collected-edition candidate."""

    provider_issue_number: str | None = None
    provider_volume_number: str | None = None
    contained_issue_range: IssueRange | None = None
    contained_issue_count: int | None = None


@dataclass(frozen=True, slots=True)
class CollectionMatchEvidence:
    """One explainable comparison contributing to candidate ranking."""

    code: str
    status: str
    score: int
    observed: str | None
    candidate: str | None
    explanation: str


@dataclass(frozen=True, slots=True)
class CollectionMatchResult:
    """Evidence and aggregate score for one collected-edition candidate."""

    score: int
    evidence: tuple[CollectionMatchEvidence, ...]


def _same_number(left: str, right: str) -> bool | None:
    try:
        return Decimal(left.strip()) == Decimal(right.strip())
    except (InvalidOperation, AttributeError):
        return None


def _range_contains(outer: IssueRange, inner: IssueRange) -> bool | None:
    try:
        return (
            Decimal(outer.start) <= Decimal(inner.start)
            and Decimal(outer.end) >= Decimal(inner.end)
        )
    except InvalidOperation:
        return None


def compare_collection_candidate(
    *,
    collected_issue_range: IssueRange,
    candidate: CollectionCandidate,
    publication_number_hint: str | None = None,
    volume_number_hint: str | None = None,
) -> CollectionMatchResult:
    """Compare collection contents and publication numbering independently.

    The ComicInfo Number range is compared only with explicit provider
    contained-issue coverage. Provider issue/volume numbers are compared only
    with separate publication/volume hints, never with the range endpoints.
    """
    evidence: list[CollectionMatchEvidence] = []

    provider_range = candidate.contained_issue_range
    if provider_range is None:
        evidence.append(CollectionMatchEvidence(
            code="contained_issue_range",
            status="unknown",
            score=0,
            observed=collected_issue_range.raw,
            candidate=None,
            explanation="The provider did not supply the original issues contained in this edition.",
        ))
    elif (
        _same_number(provider_range.start, collected_issue_range.start) is True
        and _same_number(provider_range.end, collected_issue_range.end) is True
    ):
        evidence.append(CollectionMatchEvidence(
            code="contained_issue_range",
            status="exact",
            score=50,
            observed=collected_issue_range.raw,
            candidate=provider_range.raw,
            explanation="The provider's collected-issue range exactly matches the ComicInfo range.",
        ))
    else:
        contains = _range_contains(provider_range, collected_issue_range)
        if contains:
            evidence.append(CollectionMatchEvidence(
                code="contained_issue_range",
                status="contained",
                score=25,
                observed=collected_issue_range.raw,
                candidate=provider_range.raw,
                explanation="The provider's coverage contains the ComicInfo range, but is broader.",
            ))
        else:
            evidence.append(CollectionMatchEvidence(
                code="contained_issue_range",
                status="conflict",
                score=-30,
                observed=collected_issue_range.raw,
                candidate=provider_range.raw,
                explanation="The provider's reported contents do not cover the ComicInfo range.",
            ))

    # When the provider gives no explicit range, an explicitly stated number
    # of collected issues can still corroborate an integer ComicInfo range.
    if provider_range is None:
        expected_count = _expected_issue_count(collected_issue_range)
        provider_count = candidate.contained_issue_count
        if expected_count is not None and provider_count is not None:
            same_count = expected_count == provider_count
            evidence.append(CollectionMatchEvidence(
                code="contained_issue_count",
                status="match" if same_count else "conflict",
                score=15 if same_count else -10,
                observed=str(expected_count),
                candidate=str(provider_count),
                explanation=(
                    "The provider's stated collected-issue count matches the ComicInfo range length."
                    if same_count else
                    "The provider's stated collected-issue count differs from the ComicInfo range length."
                ),
            ))
        elif expected_count is not None:
            evidence.append(CollectionMatchEvidence(
                code="contained_issue_count",
                status="unknown",
                score=0,
                observed=str(expected_count),
                candidate=None,
                explanation="The provider did not state how many original issues are collected.",
            ))

    if publication_number_hint is not None:
        if candidate.provider_issue_number is None:
            evidence.append(CollectionMatchEvidence(
                code="publication_number",
                status="unknown",
                score=0,
                observed=publication_number_hint,
                candidate=None,
                explanation="No provider publication issue number is available to compare.",
            ))
        else:
            same = _same_number(publication_number_hint, candidate.provider_issue_number)
            score = 15 if same else (-10 if same is False else 0)
            evidence.append(CollectionMatchEvidence(
                code="publication_number",
                status="match" if same else ("conflict" if same is False else "unknown"),
                score=score,
                observed=publication_number_hint,
                candidate=candidate.provider_issue_number,
                explanation=(
                    "The provider publication number matches the separate publication-number hint."
                    if same else
                    "The provider publication number differs from the separate publication-number hint."
                    if same is False else
                    "The publication numbers could not be compared."
                ),
            ))

    if volume_number_hint is not None:
        if candidate.provider_volume_number is None:
            evidence.append(CollectionMatchEvidence(
                code="volume_number",
                status="unknown",
                score=0,
                observed=volume_number_hint,
                candidate=None,
                explanation="No provider volume number is available to compare.",
            ))
        else:
            same = _same_number(volume_number_hint, candidate.provider_volume_number)
            score = 15 if same else (-10 if same is False else 0)
            evidence.append(CollectionMatchEvidence(
                code="volume_number",
                status="match" if same else ("conflict" if same is False else "unknown"),
                score=score,
                observed=volume_number_hint,
                candidate=candidate.provider_volume_number,
                explanation=(
                    "The provider volume number matches the separate volume-number hint."
                    if same else
                    "The provider volume number differs from the separate volume-number hint."
                    if same is False else
                    "The volume numbers could not be compared."
                ),
            ))

    return CollectionMatchResult(
        score=sum(item.score for item in evidence),
        evidence=tuple(evidence),
    )
