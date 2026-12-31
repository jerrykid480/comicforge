from io import BytesIO
import math
from statistics import median

from PIL import Image, ImageOps

from archive_manager.services.cover_hash import (
    compute_contrast_normalized_cover_hashes, compute_cover_hashes,
    compute_cover_hash_variant_details, compute_cover_hash_variants, hamming_distance,
)


def make_image(color: tuple[int, int, int]) -> bytes:
    image = Image.new("RGB", (64, 96), color)
    stream = BytesIO()
    image.save(stream, format="PNG")
    image.close()
    return stream.getvalue()


def test_identical_cover_hashes_are_identical() -> None:
    image = make_image((120, 40, 200))
    assert compute_cover_hashes(image) == compute_cover_hashes(image)


def test_hashes_are_64_bit_values() -> None:
    hashes = compute_cover_hashes(make_image((20, 80, 140)))
    assert all(0 <= value < 2**64 for value in (
        hashes.average_hash, hashes.difference_hash, hashes.perceptual_hash
    ))


def test_hamming_distance() -> None:
    assert hamming_distance(0b1010, 0b1001) == 2



def test_cover_hash_variants_include_right_half_of_double_page_spread() -> None:
    image = Image.new("RGB", (160, 100), "white")
    image.paste(Image.new("RGB", (80, 100), "black"), (80, 0))
    output = BytesIO()
    image.save(output, format="PNG")
    image.close()

    variants = compute_cover_hash_variants(output.getvalue())

    assert len(variants) >= 2


def test_cover_hash_variants_crop_excessive_black_borders() -> None:
    image = Image.new("RGB", (120, 160), "black")
    image.paste(Image.new("RGB", (80, 120), "white"), (20, 20))
    output = BytesIO()
    image.save(output, format="PNG")
    image.close()

    variants = compute_cover_hash_variants(output.getvalue())

    assert len(variants) >= 2



def test_hashes_match_comictagger_imagehasher_bit_layout() -> None:
    image = Image.new("RGB", (64, 96))
    pixels = image.load()
    for y in range(96):
        for x in range(64):
            pixels[x, y] = (x * 3 % 256, y * 2 % 256, (x + y) * 2 % 256)
    stream = BytesIO()
    image.save(stream, format="PNG")
    image.close()

    hashes = compute_cover_hashes(stream.getvalue())

    assert hashes.average_hash == 0x000001071F7FFFFF
    assert hashes.difference_hash == 0xFFFFFFFFFFFEFCF3
    assert hashes.perceptual_hash == 0x88234B376B53AD5A



def test_cover_hash_variant_details_can_skip_already_computed_original() -> None:
    image = Image.new("RGB", (160, 100), "white")
    image.paste(Image.new("RGB", (80, 100), "black"), (80, 0))
    stream = BytesIO()
    image.save(stream, format="PNG")
    image.close()

    variants = compute_cover_hash_variant_details(stream.getvalue(), include_original=False)

    assert variants
    assert all(label != "original" for label, _ in variants)
    assert any(label == "right_spread_crop" for label, _ in variants)


def test_cover_hash_variants_include_contrast_normalized_representation() -> None:
    image = Image.new("RGB", (64, 96), "white")
    pixels = image.load()
    for y in range(96):
        for x in range(64):
            value = 45 + ((x * 3 + y * 2) % 110)
            pixels[x, y] = (value, value, value)
    stream = BytesIO()
    image.save(stream, format="PNG")
    image.close()

    variants = compute_cover_hash_variant_details(stream.getvalue())

    assert any(label == "contrast_normalized" for label, _ in variants)



def test_contrast_normalized_hashes_remain_similar_after_brightness_washout() -> None:
    image = Image.new("RGB", (80, 120), "white")
    pixels = image.load()
    for y in range(120):
        for x in range(80):
            if (x // 8 + y // 10) % 2:
                pixels[x, y] = (20 + (x * 2) % 100, 25 + (y * 2) % 110, 30 + ((x + y) % 120))
            else:
                pixels[x, y] = (130 + (x % 100), 125 + (y % 110), 120 + ((x + y) % 110))
    washed = Image.blend(image, Image.new("RGB", image.size, (248, 246, 255)), 0.65)
    local_output = BytesIO()
    remote_output = BytesIO()
    image.save(local_output, format="PNG")
    washed.save(remote_output, format="JPEG", quality=55)
    image.close()
    washed.close()

    local_hashes = compute_contrast_normalized_cover_hashes(local_output.getvalue())
    remote_hashes = compute_contrast_normalized_cover_hashes(remote_output.getvalue())

    assert hamming_distance(local_hashes.perceptual_hash, remote_hashes.perceptual_hash) <= 8
    assert hamming_distance(local_hashes.difference_hash, remote_hashes.difference_hash) <= 14
    assert hamming_distance(local_hashes.average_hash, remote_hashes.average_hash) <= 16



def _legacy_perceptual_hash(image: Image.Image) -> int:
    """Reference implementation retaining the pre-optimization cosine calls."""
    size = 32
    pixels = list(
        ImageOps.exif_transpose(image)
        .convert("L")
        .resize((size, size), Image.Resampling.LANCZOS)
        .tobytes()
    )
    coefficients = []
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
    threshold = median(coefficients)
    value = 0
    for coefficient in coefficients:
        value = (value << 1) | int(coefficient > threshold)
    return value


def test_precomputed_dct_basis_preserves_legacy_hash_bits() -> None:
    for pattern in range(5):
        image = Image.new("RGB", (47 + pattern * 6, 73 + pattern * 4))
        pixels = image.load()
        for y in range(image.height):
            for x in range(image.width):
                if pattern == 0:
                    value = (x * 7 + y * 11) % 256
                    pixel = (value, value, value)
                elif pattern == 1:
                    pixel = (
                        (x * 3 + y * 5) % 256,
                        (x * 13 + y * 2) % 256,
                        (x * 7 + y * 17) % 256,
                    )
                elif pattern == 2:
                    value = 240 if (x // 5 + y // 7) % 2 else 12
                    pixel = (value, value, value)
                elif pattern == 3:
                    pixel = (x * 19 % 256, y * 23 % 256, (x * 5 + y * 9) % 256)
                else:
                    value = 128 + ((x * x + y * 3 + x * y) % 120)
                    pixel = (value, 255 - value, (value * 3) % 256)
                pixels[x, y] = pixel

        try:
            assert compute_cover_hashes(image).perceptual_hash == _legacy_perceptual_hash(image)
        finally:
            image.close()
