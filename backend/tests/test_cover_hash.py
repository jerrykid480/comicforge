from io import BytesIO

from PIL import Image

from archive_manager.services.cover_hash import compute_cover_hashes, compute_cover_hash_variant_details, compute_cover_hash_variants, hamming_distance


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
