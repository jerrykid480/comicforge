"""Local cover perceptual hashes inspired by InkTag and ComicTagger QuickTag.

Hashes are evidence for candidate ranking, never an automatic authorization
to modify comic metadata.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from io import BytesIO
from statistics import median
from typing import BinaryIO

from PIL import Image, ImageChops, ImageOps


@dataclass(frozen=True)
class CoverHashes:
    average_hash: int
    difference_hash: int
    perceptual_hash: int


def _bits_to_int(bits: list[bool]) -> int:
    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)
    return value


def _grayscale(image: Image.Image, size: tuple[int, int]) -> list[int]:
    normalized = ImageOps.exif_transpose(image).convert("L").resize(
        size, Image.Resampling.LANCZOS
    )
    return list(normalized.tobytes())


def _average_hash(image: Image.Image) -> int:
    pixels = _grayscale(image, (8, 8))
    threshold = sum(pixels) / len(pixels)
    return _bits_to_int([pixel >= threshold for pixel in pixels])


def _difference_hash(image: Image.Image) -> int:
    pixels = _grayscale(image, (9, 8))
    bits = [
        pixels[row * 9 + column] > pixels[row * 9 + column + 1]
        for row in range(8)
        for column in range(8)
    ]
    return _bits_to_int(bits)


def _dct_low_frequency_hash(image: Image.Image) -> int:
    size = 32
    pixels = _grayscale(image, (size, size))
    coefficients: list[float] = []
    for v in range(8):
        for u in range(8):
            total = 0.0
            for y in range(size):
                cy = math.cos((2 * y + 1) * v * math.pi / (2 * size))
                row_offset = y * size
                for x in range(size):
                    total += pixels[row_offset + x] * math.cos(
                        (2 * x + 1) * u * math.pi / (2 * size)
                    ) * cy
            coefficients.append(total)

    threshold = median(coefficients[1:])
    return _bits_to_int([value >= threshold for value in coefficients])


def compute_cover_hashes(source: Image.Image | bytes | BinaryIO) -> CoverHashes:
    """Compute 64-bit aHash, dHash, and pHash values from a cover image."""
    if isinstance(source, Image.Image):
        image = source.copy()
    elif isinstance(source, bytes):
        image = Image.open(BytesIO(source))
    else:
        image = Image.open(source)

    try:
        image.load()
        if image.width <= 0 or image.height <= 0:
            raise ValueError("Cover image has invalid dimensions")
        return CoverHashes(
            average_hash=_average_hash(image),
            difference_hash=_difference_hash(image),
            perceptual_hash=_dct_low_frequency_hash(image),
        )
    finally:
        image.close()



def compute_cover_hash_variants(source: Image.Image | bytes | BinaryIO) -> list[CoverHashes]:
    """Hash the original cover plus safe border-cropped and spread-cropped variants.

    Comic scans often include black borders or a two-page spread. Comparing these
    normalized views reduces false mismatches without changing the archive.
    """
    if isinstance(source, Image.Image):
        image = source.copy()
    elif isinstance(source, bytes):
        image = Image.open(BytesIO(source))
    else:
        image = Image.open(source)

    variants: list[Image.Image] = []
    try:
        image.load()
        normalized = ImageOps.exif_transpose(image).convert("RGB")
        variants.append(normalized.copy())

        background = Image.new("RGB", normalized.size, "black")
        difference = ImageChops.difference(normalized, background)
        difference = ImageChops.add(difference, difference, 2.0, -100)
        bounds = difference.getbbox()
        if bounds:
            width = bounds[2] - bounds[0]
            height = bounds[3] - bounds[1]
            width_removed = 100 - int(width / normalized.width * 100)
            height_removed = 100 - int(height / normalized.height * 100)
            if width_removed > 4 or height_removed > 4:
                cropped = normalized.crop(bounds)
                if cropped.size != normalized.size:
                    variants.append(cropped)

        if normalized.width > normalized.height:
            # ComicTagger treats a landscape first page as a likely two-page
            # spread and compares the right-hand page independently.
            half = normalized.crop((normalized.width // 2, 0, normalized.width, normalized.height))
            if half.size != normalized.size:
                variants.append(half)

        hashes: list[CoverHashes] = []
        seen: set[tuple[int, int, int]] = set()
        for variant in variants:
            result = compute_cover_hashes(variant)
            key = (result.average_hash, result.difference_hash, result.perceptual_hash)
            if key not in seen:
                seen.add(key)
                hashes.append(result)
        return hashes
    finally:
        image.close()
        for variant in variants:
            variant.close()


def hamming_distance(left: int, right: int) -> int:
    """Return the number of differing bits between two 64-bit hashes."""
    if not (0 <= left < 2**64 and 0 <= right < 2**64):
        raise ValueError("Perceptual hashes must be unsigned 64-bit integers")
    return (left ^ right).bit_count()
