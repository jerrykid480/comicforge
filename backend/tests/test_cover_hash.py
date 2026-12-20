from io import BytesIO

from PIL import Image

from comicsmith.services.cover_hash import compute_cover_hashes, hamming_distance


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
