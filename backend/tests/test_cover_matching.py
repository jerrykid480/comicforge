from io import BytesIO

from PIL import Image

from comicsmith.services import cover_matching
from comicsmith.services.cover_hash import compute_cover_hashes
from comicsmith.services.cover_matching import LocalCoverVariant, compare_cover_variants, issue_cover_urls


def _image_bytes(color: str) -> bytes:
    image = Image.new("RGB", (80, 120))
    pixels = image.load()
    invert = color == "red"
    for y in range(120):
        for x in range(80):
            value = (x * 3 + y * 2) % 256
            if invert:
                value = 255 - value
            pixels[x, y] = (value, value, value)
    output = BytesIO()
    image.save(output, format="PNG")
    image.close()
    return output.getvalue()


class DummyCache:
    def get_bytes(self, *_args):
        return None

    def put_bytes(self, *_args, **_kwargs):
        return None


def test_issue_cover_urls_rejects_untrusted_hosts_and_duplicates():
    issue = {
        "image": {"original_url": "https://comicvine.gamespot.com/a.png"},
        "associated_images": [
            {"original_url": "https://comicvine.gamespot.com/a.png"},
            {"original_url": "https://example.com/evil.png"},
            {"original_url": "http://static.comicvine.com/insecure.png"},
            {"original_url": "https://static.comicvine.com/b.png"},
        ],
    }

    assert issue_cover_urls(issue) == [
        "https://comicvine.gamespot.com/a.png",
        "https://static.comicvine.com/b.png",
    ]


def test_cover_match_uses_primary_first_and_reports_original_archive_page(monkeypatch):
    raw = _image_bytes("blue")
    local = LocalCoverVariant(
        page_index=4,
        transformation="original",
        hashes=compute_cover_hashes(raw),
    )
    issue = {"image": {"original_url": "https://comicvine.gamespot.com/cover.png"}}
    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda *_args: raw)

    result = compare_cover_variants([local], issue, DummyCache())

    assert result["status"] == "match"
    assert result["confidence"] == "strong"
    assert result["matching_pass"] == "primary"
    assert result["matched_local_page_index"] == 4
    assert result["matched_transformation"] == "original"


def test_weak_primary_expands_to_alternate_images_and_all_local_variants(monkeypatch):
    primary = _image_bytes("red")
    alternate = _image_bytes("blue")
    local = LocalCoverVariant(
        page_index=6,
        transformation="black_border_crop",
        hashes=compute_cover_hashes(alternate),
    )
    issue = {
        "image": {"original_url": "https://comicvine.gamespot.com/primary.png"},
        "associated_images": [{"original_url": "https://static.comicvine.com/alternate.png"}],
    }
    monkeypatch.setattr(
        cover_matching,
        "fetch_provider_image",
        lambda url, _cache: primary if url.endswith("primary.png") else alternate,
    )

    result = compare_cover_variants([local], issue, DummyCache())

    assert result["status"] == "match"
    assert result["matching_pass"] == "expanded"
    assert result["matched_image_index"] == 1
    assert result["matched_local_page_index"] == 6
    assert result["matched_transformation"] == "black_border_crop"
