"""Safe, cached, two-pass cover matching for ComicVine issue identification.

OCR is intentionally not part of this module. Cover evidence is visual similarity
only and never replaces issue-number or volume constraints.
"""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from typing import Any, Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PIL import Image, UnidentifiedImageError

from archive_manager import __version__
from archive_manager.product_identity import PRODUCT_NAME
from archive_manager.services.cover_hash import (
    CoverHashes, compute_contrast_normalized_cover_hashes, compute_cover_hashes, hamming_distance,
)

COVER_MATCH_ALGORITHM_VERSION = "cover-match-v3"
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
    key = hashlib.sha256(f"{COVER_MATCH_ALGORITHM_VERSION}:{url}".encode("utf-8")).hexdigest()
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
    """Return unique, trusted primary and associated ComicVine image URLs."""
    urls: list[str] = []
    image = issue.get("image")
    if isinstance(image, dict):
        for key in ("original_url", "medium_url", "small_url"):
            value = image.get(key)
            if isinstance(value, str):
                urls.append(value)
    associated = issue.get("associated_images")
    if isinstance(associated, list):
        for item in associated:
            if isinstance(item, dict) and isinstance(item.get("original_url"), str):
                urls.append(item["original_url"])
    result: list[str] = []
    for url in urls:
        if _trusted_url(url) and url not in result:
            result.append(url)
    return result[:12]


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
    """Run a primary-cover first pass, expanding only when evidence is weak."""
    variants = list(local_variants)
    if not variants:
        return {"status": "unavailable", "reason": "No readable local comic pages were available."}
    urls = issue_cover_urls(issue)
    if not urls:
        return {"status": "unavailable", "reason": "ComicVine did not provide trusted issue cover images."}

    canonical = next(
        (item for item in variants if item.page_index == 0 and item.transformation == "original"),
        variants[0],
    )
    downloaded: list[tuple[int, str, CoverHashes, CoverHashes]] = []
    failures = 0
    primary_url = urls[0]
    primary_raw = None
    primary_hash = None
    try:
        primary_raw = fetch_provider_image(primary_url, cache_store)
        primary_hash, _ = _cached_provider_hashes(
            primary_url, primary_raw, cache_store, include_normalized=False,
        )
    except (HTTPError, URLError, OSError, ValueError, TimeoutError, TypeError):
        failures += 1

    first_pass = _distances(canonical.hashes, primary_hash) if primary_hash is not None else None
    strong_primary = bool(
        first_pass is not None
        and first_pass[0] <= 8
        and first_pass[1] <= 14
        and first_pass[2] <= 16
    )
    if strong_primary:
        return {
            "status": "match",
            "confidence": "strong",
            "reason": "The canonical local cover strongly matches ComicVine's primary issue image.",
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

    # Only a weak or unavailable primary image triggers normalized hashes and alternate downloads.
    if primary_hash is not None and primary_raw is not None:
        _, primary_normalized_hash = _cached_provider_hashes(
            primary_url, primary_raw, cache_store, include_normalized=True,
        )
        if primary_normalized_hash is not None:
            downloaded.append((0, primary_url, primary_hash, primary_normalized_hash))

    for image_index, url in enumerate(urls[1:], start=1):
        try:
            raw = fetch_provider_image(url, cache_store)
            original_hash, normalized_hash = _cached_provider_hashes(
                url, raw, cache_store, include_normalized=True,
            )
            if normalized_hash is not None:
                downloaded.append((image_index, url, original_hash, normalized_hash))
        except (HTTPError, URLError, OSError, ValueError, TimeoutError, TypeError):
            failures += 1

    if not downloaded:
        return {
            "status": "unavailable",
            "reason": "ComicVine cover images could not be downloaded or safely decoded.",
            "provider_images_attempted": len(urls),
            "provider_images_failed": failures,
        }

    comparisons: list[tuple[int, int, int, int, int, int, str, str]] = []
    for image_index, url, remote_hash, normalized_remote_hash in downloaded:
        for local in variants:
            for provider_transformation, comparison_hash in (
                ("original", remote_hash),
                ("contrast_normalized", normalized_remote_hash),
            ):
                distances = _distances(local.hashes, comparison_hash)
                comparisons.append((
                    sum(distances), image_index, local.page_index,
                    distances[0], distances[1], distances[2],
                    local.transformation, provider_transformation,
                ))

    comparisons.sort(key=lambda item: item[0])
    strong_matches = [
        item for item in comparisons
        if item[3] <= 8 and item[4] <= 14 and item[5] <= 16
    ]
    probable_matches = [
        item for item in comparisons
        if item[3] <= 12 and item[4] <= 20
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

    # A low aggregate distance is useful for ranking, but it must not hide a
    # different comparison that satisfies the individual match thresholds.
    best = qualifying_comparisons[0]
    runner_up = next(
        (item for item in qualifying_comparisons[1:]
         if (item[1], item[2], item[6], item[7]) != (best[1], best[2], best[6], best[7])),
        None,
    )
    margin = runner_up[0] - best[0] if runner_up else None
    details = {
        "perceptual_distance": best[3],
        "difference_distance": best[4],
        "average_distance": best[5],
        "matched_local_page_index": best[2],
        "matched_image_index": best[1],
        "matched_transformation": best[6],
        "matched_provider_transformation": best[7],
        "matching_pass": "expanded",
        "confidence_margin": margin,
        "local_variants_compared": len(variants),
        "provider_images_compared": len(downloaded),
        "provider_images_failed": failures,
        "algorithm_version": COVER_MATCH_ALGORITHM_VERSION,
    }

    if confidence == "strong":
        return {"status": "match", "confidence": "strong", "reason": "A local cover variant strongly matches a ComicVine issue image.", **details}
    if confidence == "probable":
        return {"status": "match", "confidence": "probable", "reason": "A local page or cover variant matches a ComicVine issue image.", **details}
    if failures == 0 and all(item[3] >= 22 and item[4] >= 26 for item in comparisons):
        return {"status": "mismatch", "confidence": "strong_mismatch", "reason": "All available ComicVine issue images differ from the local comic pages.", **details}
    return {"status": "inconclusive", "confidence": "weak", "reason": "Cover similarity is inconclusive across the available ComicVine images.", **details}
