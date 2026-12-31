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


def _resize_then_grayscale(image: Image.Image, size: tuple[int, int]) -> list[int]:
    normalized = ImageOps.exif_transpose(image).resize(size, Image.Resampling.LANCZOS).convert("L")
    return list(normalized.tobytes())


def _average_hash(image: Image.Image) -> int:
    pixels = _resize_then_grayscale(image, (8, 8))
    threshold = sum(pixels) / len(pixels)
    return _bits_to_int([pixel > threshold for pixel in pixels])


def _difference_hash(image: Image.Image) -> int:
    pixels = _resize_then_grayscale(image, (9, 8))
    bits = [
        pixels[row * 9 + column] < pixels[row * 9 + column + 1]
        for row in range(8)
        for column in range(8)
    ]
    return _bits_to_int(bits)


# The DCT input is always 32 by 32 and only its first eight frequencies
# are needed. Precompute the cosine basis once, preserving the original
# multiplication and accumulation order so the resulting hash bits are exact.
_DCT_SIZE = 32
_DCT_COSINE_X = tuple(
    tuple(math.cos((2 * x + 1) * u * math.pi / (2 * _DCT_SIZE)) for x in range(_DCT_SIZE))
    for u in range(8)
)
_DCT_COSINE_Y = tuple(
    tuple(math.cos((2 * y + 1) * v * math.pi / (2 * _DCT_SIZE)) for y in range(_DCT_SIZE))
    for v in range(8)
)


def _dct_low_frequency_hash(image: Image.Image) -> int:
    pixels = _grayscale(image, (_DCT_SIZE, _DCT_SIZE))
    coefficients: list[float] = []
    for v in range(8):
        cosine_y = _DCT_COSINE_Y[v]
        for u in range(8):
            cosine_x = _DCT_COSINE_X[u]
            total = 0.0
            for y in range(_DCT_SIZE):
                cy = cosine_y[y]
                row_offset = y * _DCT_SIZE
                for x in range(_DCT_SIZE):
                    total += pixels[row_offset + x] * cosine_x[x] * cy
            coefficients.append(total)

    threshold = median(coefficients)
    return _bits_to_int([value > threshold for value in coefficients])


def compute_cover_hashes(source: Image.Image | bytes | BinaryIO) -> CoverHashes:
    """Compute ComicTagger-compatible 64-bit aHash, dHash, and pHash values."""
    if isinstance(source, Image.Image):
        image = source.copy()
    elif isinstance(source, bytes):
        image = Image.open(BytesIO(source))
    else:
        image = Image.open(source)

    base: Image.Image | None = None
    try:
        image.load()
        if image.width <= 0 or image.height <= 0 or image.width * image.height > 50_000_000:
            raise ValueError("Cover image dimensions exceed the hashing safety limit")
        normalized = ImageOps.exif_transpose(image)
        if normalized.mode in ("RGBA", "LA") or "transparency" in normalized.info:
            rgba = normalized.convert("RGBA")
            background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            background.alpha_composite(rgba)
            base = background.convert("RGB")
            rgba.close()
            background.close()
        else:
            base = normalized.convert("RGB")
        if normalized is not image:
            normalized.close()
        return CoverHashes(
            average_hash=_average_hash(base),
            difference_hash=_difference_hash(base),
            perceptual_hash=_dct_low_frequency_hash(base),
        )
    finally:
        image.close()
        if base is not None:
            base.close()



def compute_contrast_normalized_cover_hashes(source: Image.Image | bytes | BinaryIO) -> CoverHashes:
    """Compute hashes after stretching grayscale contrast to the available range."""
    if isinstance(source, Image.Image):
        image = source.copy()
    elif isinstance(source, bytes):
        image = Image.open(BytesIO(source))
    else:
        image = Image.open(source)

    base: Image.Image | None = None
    grayscale: Image.Image | None = None
    try:
        image.load()
        if image.width <= 0 or image.height <= 0 or image.width * image.height > 50_000_000:
            raise ValueError("Cover image dimensions exceed the hashing safety limit")
        normalized = ImageOps.exif_transpose(image)
        if normalized.mode in ("RGBA", "LA") or "transparency" in normalized.info:
            rgba = normalized.convert("RGBA")
            background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            background.alpha_composite(rgba)
            base = background.convert("RGB")
            rgba.close()
            background.close()
        else:
            base = normalized.convert("RGB")
        if normalized is not image:
            normalized.close()
        grayscale = ImageOps.autocontrast(base.convert("L"), cutoff=1)
        return compute_cover_hashes(grayscale)
    finally:
        image.close()
        if base is not None:
            base.close()
        if grayscale is not None:
            grayscale.close()


def compute_cover_hash_variant_details(
    source: Image.Image | bytes | BinaryIO,
    *,
    include_original: bool = True,
) -> list[tuple[str, CoverHashes]]:
    """Hash cover views one at a time, without retaining transformed images."""
    if isinstance(source, Image.Image):
        image = source.copy()
    elif isinstance(source, bytes):
        image = Image.open(BytesIO(source))
    else:
        image = Image.open(source)

    base: Image.Image | None = None
    try:
        image.load()
        if image.width <= 0 or image.height <= 0 or image.width * image.height > 50_000_000:
            raise ValueError("Cover image dimensions exceed the hashing safety limit")
        normalized = ImageOps.exif_transpose(image)
        if normalized.mode in ("RGBA", "LA") or "transparency" in normalized.info:
            rgba = normalized.convert("RGBA")
            background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            background.alpha_composite(rgba)
            base = background.convert("RGB")
            rgba.close()
            background.close()
        else:
            base = normalized.convert("RGB")
        if normalized is not image:
            normalized.close()

        results: list[tuple[str, CoverHashes]] = []
        seen: set[tuple[str, int, int, int]] = set()

        def append_hash(label: str, variant: Image.Image) -> None:
            try:
                result = compute_cover_hashes(variant)
                key = (label, result.average_hash, result.difference_hash, result.perceptual_hash)
                if key not in seen:
                    seen.add(key)
                    results.append((label, result))
            finally:
                if variant is not base:
                    variant.close()

        if include_original:
            append_hash("original", base)

        background = Image.new("RGB", base.size, "black")
        try:
            difference = ImageChops.difference(base, background)
            try:
                difference = ImageChops.add(difference, difference, 2.0, -100)
                bounds = difference.getbbox()
            finally:
                difference.close()
        finally:
            background.close()
        if bounds:
            width = bounds[2] - bounds[0]
            height = bounds[3] - bounds[1]
            width_removed = 100 - int(width / base.width * 100)
            height_removed = 100 - int(height / base.height * 100)
            if width_removed > 4 or height_removed > 4:
                cropped = base.crop(bounds)
                if cropped.size != base.size:
                    append_hash("black_border_crop", cropped)
                else:
                    cropped.close()

        if base.width > base.height:
            append_hash("right_spread_crop", base.crop((base.width // 2, 0, base.width, base.height)))

        append_hash("contrast_normalized", ImageOps.autocontrast(base.convert("L"), cutoff=1))
        return results
    finally:
        image.close()
        if base is not None:
            base.close()


def compute_cover_hash_variants(source: Image.Image | bytes | BinaryIO) -> list[CoverHashes]:
    """Compatibility wrapper returning hashes without transformation labels."""
    return [hashes for _, hashes in compute_cover_hash_variant_details(source)]


def hamming_distance(left: int, right: int) -> int:
    """Return the number of differing bits between two 64-bit hashes."""
    if not (0 <= left < 2**64 and 0 <= right < 2**64):
        raise ValueError("Perceptual hashes must be unsigned 64-bit integers")
    return (left ^ right).bit_count()
