"""Safe, cached, two-pass cover matching for ComicVine issue identification.

OCR is intentionally not part of this module. Cover evidence is visual similarity
only and never replaces issue-number or volume constraints.
"""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from typing import Any, Callable, Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PIL import Image, UnidentifiedImageError

from archive_manager import __version__
from archive_manager.product_identity import PRODUCT_NAME
from archive_manager.services.cover_hash import (
    CoverHashes, compute_contrast_normalized_cover_hashes, compute_cover_hashes, hamming_distance,
)

COVER_MATCH_ALGORITHM_VERSION = "cover-match-v4"
# Keep the raw-image cache namespace stable across hash/matcher algorithm changes.
COVER_IMAGE_CACHE_VERSION = "cover-match-v3"
MAX_PROVIDER_IMAGE_BYTES = 8 * 1024 * 1024
MAX_PROVIDER_IMAGE_PIXELS = 50_000_000
TRUSTED_IMAGE_HOSTS = frozenset({
    "comicvine.gamespot.com",
    "static.comicvine.com",
    "comicvine1.cbsistatic.com",
})


@dataclass(frozen=True)
class LocalCoverVariant:
    """A hash variant tied to its real archive page and preprocessing operation."""

    page_index: int
    transformation: str
    hashes: CoverHashes


@dataclass
class LazyLocalCoverVariants:
    """Original cover hash plus a deferred factory for the expanded variants."""

    original: LocalCoverVariant
    expand: Callable[[], Iterable[LocalCoverVariant]]


def _trusted_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return (
            parsed.scheme == "https"
            and (parsed.hostname or "").casefold() in TRUSTED_IMAGE_HOSTS
            and not parsed.username
            and not parsed.password
            and parsed.port in (None, 443)
        )
    except ValueError:
        return False


class _TrustedRedirectHandler(HTTPRedirectHandler):
    """Reject redirects to hosts outside ComicVine's image allowlist."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _trusted_url(newurl):
            raise HTTPError(newurl, code, "Untrusted ComicVine image redirect", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _decode_and_validate_image(raw: bytes) -> None:
    if not raw or len(raw) > MAX_PROVIDER_IMAGE_BYTES:
        raise ValueError("Provider image is empty or exceeds the 8 MiB limit")
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.width <= 0 or image.height <= 0:
                raise ValueError("Provider image has invalid dimensions")
            if image.width * image.height > MAX_PROVIDER_IMAGE_PIXELS:
                raise ValueError("Provider image exceeds the pixel safety limit")
            image.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Provider response is not a safe, readable image") from exc


def fetch_provider_image(url: str, cache_store) -> bytes:
    """Fetch a validated ComicVine image, reusing the existing bounded SQLite cache."""
    if not _trusted_url(url):
        raise ValueError("Provider image URL is not on the ComicVine allowlist")
    key = hashlib.sha256(f"{COVER_IMAGE_CACHE_VERSION}:{url}".encode("utf-8")).hexdigest()
    cached = cache_store.get_bytes("cover_thumbnail", key)
    if cached is not None:
        try:
            _decode_and_validate_image(cached)
            return cached
        except ValueError:
            # Ignore a stale or malformed entry without clearing unrelated cache records.
            cached = None

    opener = build_opener(_TrustedRedirectHandler())
    request = Request(url, headers={
        "User-Agent": f"{PRODUCT_NAME}/{__version__}",
        "Accept": "image/jpeg,image/png,image/webp,image/*;q=0.8",
    })
    with opener.open(request, timeout=12) as response:
        if not _trusted_url(response.geturl()):
            raise ValueError("Provider redirected to an untrusted image host")
        content_type = (response.headers.get("Content-Type") or "").split(";", 1)[0].strip().casefold()
        if content_type and not content_type.startswith("image/"):
            raise ValueError("Provider response did not have an image content type")
        declared_length = response.headers.get("Content-Length")
        if declared_length and int(declared_length) > MAX_PROVIDER_IMAGE_BYTES:
            raise ValueError("Provider image exceeds the 8 MiB limit")
        raw = response.read(MAX_PROVIDER_IMAGE_BYTES + 1)
    _decode_and_validate_image(raw)
    cache_store.put_bytes("cover_thumbnail", key, raw)
    return raw


def issue_cover_urls(issue: dict[str, Any]) -> list[str]:
    """Return trusted resolution URLs for ComicVine's single primary issue cover."""
    image = issue.get("image")
    if not isinstance(image, dict):
        return []
    result: list[str] = []
    for key in ("original_url", "medium_url", "small_url"):
        value = image.get(key)
        if isinstance(value, str) and _trusted_url(value) and value not in result:
            result.append(value)
    return result


def _distances(local: CoverHashes, remote: CoverHashes) -> tuple[int, int, int]:
    return (
        hamming_distance(local.perceptual_hash, remote.perceptual_hash),
        hamming_distance(local.difference_hash, remote.difference_hash),
        hamming_distance(local.average_hash, remote.average_hash),
    )


def _cached_provider_hashes(
    url: str,
    raw: bytes,
    cache_store,
    *,
    include_normalized: bool = True,
) -> tuple[CoverHashes, CoverHashes | None]:
    """Cache original hashes, computing contrast-normalized hashes only on weak matches."""
    key = hashlib.sha256(
        f"{COVER_MATCH_ALGORITHM_VERSION}:hash:{url}".encode("utf-8")
    ).hexdigest()
    original = None
    normalized = None
    try:
        cached = cache_store.get_json("provider_response", key)
        if isinstance(cached, dict):
            original_values = (
                cached.get("average_hash"),
                cached.get("difference_hash"),
                cached.get("perceptual_hash"),
            )
            normalized_values = (
                cached.get("normalized_average_hash"),
                cached.get("normalized_difference_hash"),
                cached.get("normalized_perceptual_hash"),
            )
            if all(isinstance(value, int) and 0 <= value < 2**64 for value in original_values):
                original = CoverHashes(
                    average_hash=original_values[0],
                    difference_hash=original_values[1],
                    perceptual_hash=original_values[2],
                )
            if all(isinstance(value, int) and 0 <= value < 2**64 for value in normalized_values):
                normalized = CoverHashes(
                    average_hash=normalized_values[0],
                    difference_hash=normalized_values[1],
                    perceptual_hash=normalized_values[2],
                )
            if original is not None and (not include_normalized or normalized is not None):
                return original, normalized
    except (AttributeError, TypeError, ValueError):
        pass

    if original is None:
        original = compute_cover_hashes(raw)
    if include_normalized and normalized is None:
        normalized = compute_contrast_normalized_cover_hashes(raw)
    cache_value = {
        "average_hash": original.average_hash,
        "difference_hash": original.difference_hash,
        "perceptual_hash": original.perceptual_hash,
    }
    if normalized is not None:
        cache_value.update({
            "normalized_average_hash": normalized.average_hash,
            "normalized_difference_hash": normalized.difference_hash,
            "normalized_perceptual_hash": normalized.perceptual_hash,
        })
    cache_store.put_json("provider_response", key, cache_value)
    return original, normalized


def compare_cover_variants(
    local_variants: Iterable[LocalCoverVariant],
    issue: dict[str, Any],
    cache_store,
) -> dict[str, Any]:
    """Compare front-cover variants with ComicVine's primary issue image only."""
    lazy_variants = local_variants if isinstance(local_variants, LazyLocalCoverVariants) else None
    variants = [] if lazy_variants is not None else list(local_variants)
    if lazy_variants is None and not variants:
        return {"status": "unavailable", "reason": "No readable local comic cover was available."}
    urls = issue_cover_urls(issue)
    if not urls:
        return {"status": "unavailable", "reason": "ComicVine did not provide a trusted primary issue cover."}

    canonical = lazy_variants.original if lazy_variants is not None else next(
        (item for item in variants if item.page_index == 0 and item.transformation == "original"),
        variants[0],
    )
    primary_url = None
    primary_raw = None
    failures = 0
    # These URLs are resolution alternatives for the same primary image, not
    # separate covers. Try another resolution only when downloading fails.
    for url in urls:
        try:
            primary_raw = fetch_provider_image(url, cache_store)
            primary_url = url
            break
        except (HTTPError, URLError, OSError, ValueError, TimeoutError, TypeError):
            failures += 1

    if primary_raw is None or primary_url is None:
        return {
            "status": "unavailable",
            "reason": "ComicVine's primary issue cover could not be downloaded or safely decoded.",
            "provider_images_attempted": len(urls),
            "provider_images_failed": failures,
        }

    primary_hash, _ = _cached_provider_hashes(
        primary_url, primary_raw, cache_store, include_normalized=False,
    )
    first_pass = _distances(canonical.hashes, primary_hash)
    strong_primary = (
        first_pass[0] <= 8 and first_pass[1] <= 14 and first_pass[2] <= 16
    )
    if strong_primary:
        return {
            "status": "match",
            "confidence": "strong",
            "reason": "The canonical local front cover strongly matches ComicVine's primary issue image.",
            "perceptual_distance": first_pass[0],
            "difference_distance": first_pass[1],
            "average_distance": first_pass[2],
            "matched_local_page_index": canonical.page_index,
            "matched_image_index": 0,
            "matched_transformation": canonical.transformation,
            "matched_provider_transformation": "original",
            "matching_pass": "primary",
            "confidence_margin": None,
            "local_variants_compared": 1,
            "provider_images_compared": 1,
            "provider_images_failed": failures,
            "algorithm_version": COVER_MATCH_ALGORITHM_VERSION,
        }

    # Only weak primary comparisons need the expensive local transformations.
    # Expand lazily here, after the canonical comparison has had a chance to return.
    if lazy_variants is not None:
        variants = list(lazy_variants.expand())
        if not variants:
            variants = [canonical]

    # A weak primary comparison gets one contrast-normalized pass against the
    # same provider image and the available transformations of the local cover.
    _, normalized_hash = _cached_provider_hashes(
        primary_url, primary_raw, cache_store, include_normalized=True,
    )
    provider_variants = [("original", primary_hash)]
    if normalized_hash is not None:
        provider_variants.append(("contrast_normalized", normalized_hash))

    comparisons: list[tuple[int, int, int, int, int, str, str]] = []
    for local in variants:
        for provider_transformation, comparison_hash in provider_variants:
            distances = _distances(local.hashes, comparison_hash)
            comparisons.append((
                sum(distances), local.page_index, distances[0], distances[1],
                distances[2], local.transformation, provider_transformation,
            ))

    comparisons.sort(key=lambda item: item[0])
    strong_matches = [
        item for item in comparisons
        if item[2] <= 8 and item[3] <= 14 and item[4] <= 16
    ]
    probable_matches = [
        item for item in comparisons
        if item[2] <= 12 and item[3] <= 20
    ]
    if strong_matches:
        qualifying_comparisons = strong_matches
        confidence = "strong"
    elif probable_matches:
        qualifying_comparisons = probable_matches
        confidence = "probable"
    else:
        qualifying_comparisons = comparisons
        confidence = None

    best = qualifying_comparisons[0]
    runner_up = next(
        (item for item in qualifying_comparisons[1:]
         if (item[1], item[5], item[6]) != (best[1], best[5], best[6])),
        None,
    )
    margin = runner_up[0] - best[0] if runner_up else None
    details = {
        "perceptual_distance": best[2],
        "difference_distance": best[3],
        "average_distance": best[4],
        "matched_local_page_index": best[1],
        "matched_image_index": 0,
        "matched_transformation": best[5],
        "matched_provider_transformation": best[6],
        "matching_pass": "expanded",
        "confidence_margin": margin,
        "local_variants_compared": len(variants),
        "provider_images_compared": 1,
        "provider_images_failed": failures,
        "algorithm_version": COVER_MATCH_ALGORITHM_VERSION,
    }

    if confidence == "strong":
        return {"status": "match", "confidence": "strong", "reason": "A transformed view of the local front cover strongly matches ComicVine's primary issue image.", **details}
    if confidence == "probable":
        return {"status": "match", "confidence": "probable", "reason": "A transformed view of the local front cover probably matches ComicVine's primary issue image.", **details}
    if all(item[2] >= 22 and item[3] >= 26 for item in comparisons):
        return {"status": "mismatch", "confidence": "strong_mismatch", "reason": "All comparisons against ComicVine's primary issue cover differ from the local front cover.", **details}
    return {"status": "inconclusive", "confidence": "weak", "reason": "Similarity against ComicVine's primary issue cover is inconclusive.", **details}
