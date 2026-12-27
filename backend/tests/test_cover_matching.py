from io import BytesIO

from PIL import Image

from archive_manager.services import cover_matching
from archive_manager.services.cover_hash import compute_cover_hashes
from archive_manager.services.cover_matching import LocalCoverVariant, compare_cover_variants, issue_cover_urls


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

    def get_json(self, *_args):
        return None

    def put_json(self, *_args, **_kwargs):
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



def test_provider_hashes_are_reused_from_the_existing_cache(monkeypatch):
    raw = _image_bytes("blue")
    local = LocalCoverVariant(
        page_index=0,
        transformation="original",
        hashes=compute_cover_hashes(raw),
    )
    issue = {"image": {"original_url": "https://comicvine.gamespot.com/cached.png"}}
    calls = []
    cached = {}

    class HashCache(DummyCache):
        def get_json(self, category, key):
            assert category == "provider_response"
            return cached.get(key)

        def put_json(self, category, key, value):
            cached[key] = value

    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda *_args: raw)
    original = cover_matching.compute_cover_hashes

    def count_hash(data):
        calls.append(data)
        return original(data)

    monkeypatch.setattr(cover_matching, "compute_cover_hashes", count_hash)
    cache = HashCache()

    first = compare_cover_variants([local], issue, cache)
    second = compare_cover_variants([local], issue, cache)

    assert first["status"] == second["status"] == "match"
    assert len(calls) == 1
    assert len(cached) == 1



def test_cover_comparison_keeps_original_thresholds_for_genuinely_different_cover(monkeypatch):
    local_raw = _image_bytes("blue")
    remote_raw = _image_bytes("red")
    local = LocalCoverVariant(
        page_index=0, transformation="original", hashes=compute_cover_hashes(local_raw),
    )
    issue = {"image": {"original_url": "https://comicvine.gamespot.com/different.png"}}
    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda *_args: remote_raw)

    result = compare_cover_variants([local], issue, DummyCache())

    assert result["status"] in {"mismatch", "inconclusive"}
    assert result["status"] != "match"



def test_contrast_normalized_provider_image_can_resolve_weak_original_match(monkeypatch):
    from types import SimpleNamespace

    local = LocalCoverVariant(
        page_index=0,
        transformation="original",
        hashes=SimpleNamespace(perceptual_hash=0, difference_hash=0, average_hash=0),
    )
    issue = {
        "image": {"original_url": "https://comicvine.gamespot.com/primary.png"},
        "associated_images": [
            {"original_url": "https://static.comicvine.com/washed.png"},
        ],
    }
    monkeypatch.setattr(
        cover_matching, "fetch_provider_image",
        lambda url, _cache: b"washed" if url.endswith("washed.png") else b"unrelated",
    )
    monkeypatch.setattr(
        cover_matching, "compute_cover_hashes",
        lambda _data: SimpleNamespace(perceptual_hash=30, difference_hash=30, average_hash=30),
    )
    monkeypatch.setattr(
        cover_matching, "compute_contrast_normalized_cover_hashes",
        lambda data: SimpleNamespace(
            perceptual_hash=1 if data == b"washed" else 30,
            difference_hash=1 if data == b"washed" else 30,
            average_hash=1 if data == b"washed" else 30,
        ),
    )
    monkeypatch.setattr(cover_matching, "hamming_distance", lambda left, right: abs(left - right))

    result = compare_cover_variants([local], issue, DummyCache())

    assert result["status"] == "match"
    assert result["matched_image_index"] == 1
    assert result["matched_provider_transformation"] == "contrast_normalized"


def test_expanded_pass_selects_a_strong_match_hidden_by_a_lower_hash_sum(monkeypatch):
    from types import SimpleNamespace

    local = LocalCoverVariant(
        page_index=0,
        transformation="original",
        hashes=SimpleNamespace(perceptual_hash=0, difference_hash=0, average_hash=0),
    )
    hashes = {
        "primary": SimpleNamespace(perceptual_hash=13, difference_hash=1, average_hash=1),
        "alternate": SimpleNamespace(perceptual_hash=8, difference_hash=14, average_hash=16),
    }
    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda url, _cache: url.encode())
    monkeypatch.setattr(
        cover_matching,
        "_cached_provider_hashes",
        lambda url, *_args, **_kwargs: (
            hashes["alternate" if "alternate" in url else "primary"],
            hashes["alternate" if "alternate" in url else "primary"],
        ),
    )
    monkeypatch.setattr(cover_matching, "hamming_distance", lambda left, right: abs(left - right))
    issue = {
        "image": {"original_url": "https://comicvine.gamespot.com/primary.png"},
        "associated_images": [{"original_url": "https://static.comicvine.com/alternate.png"}],
    }

    result = compare_cover_variants([local], issue, DummyCache())

    assert result["status"] == "match"
    assert result["confidence"] == "strong"
    assert result["matched_image_index"] == 1
    assert (
        result["perceptual_distance"],
        result["difference_distance"],
        result["average_distance"],
    ) == (8, 14, 16)


def test_expanded_pass_selects_a_probable_match_hidden_by_a_lower_hash_sum(monkeypatch):
    from types import SimpleNamespace

    local = LocalCoverVariant(
        page_index=0,
        transformation="original",
        hashes=SimpleNamespace(perceptual_hash=0, difference_hash=0, average_hash=0),
    )
    hashes = {
        "primary": SimpleNamespace(perceptual_hash=13, difference_hash=1, average_hash=1),
        "alternate": SimpleNamespace(perceptual_hash=12, difference_hash=20, average_hash=63),
    }
    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda url, _cache: url.encode())
    monkeypatch.setattr(
        cover_matching,
        "_cached_provider_hashes",
        lambda url, *_args, **_kwargs: (
            hashes["alternate" if "alternate" in url else "primary"],
            hashes["alternate" if "alternate" in url else "primary"],
        ),
    )
    monkeypatch.setattr(cover_matching, "hamming_distance", lambda left, right: abs(left - right))
    issue = {
        "image": {"original_url": "https://comicvine.gamespot.com/primary.png"},
        "associated_images": [{"original_url": "https://static.comicvine.com/alternate.png"}],
    }

    result = compare_cover_variants([local], issue, DummyCache())

    assert result["status"] == "match"
    assert result["confidence"] == "probable"
    assert result["matched_image_index"] == 1
    assert (
        result["perceptual_distance"],
        result["difference_distance"],
        result["average_distance"],
    ) == (12, 20, 63)


def test_expanded_pass_retains_strong_mismatch_when_no_comparison_qualifies(monkeypatch):
    from types import SimpleNamespace

    local = LocalCoverVariant(
        page_index=0,
        transformation="original",
        hashes=SimpleNamespace(perceptual_hash=0, difference_hash=0, average_hash=0),
    )
    remote = SimpleNamespace(perceptual_hash=22, difference_hash=26, average_hash=40)
    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda *_args: b"remote")
    monkeypatch.setattr(
        cover_matching, "_cached_provider_hashes",
        lambda *_args, **_kwargs: (remote, remote),
    )
    monkeypatch.setattr(cover_matching, "hamming_distance", lambda left, right: abs(left - right))
    issue = {"image": {"original_url": "https://comicvine.gamespot.com/different.png"}}

    result = compare_cover_variants([local], issue, DummyCache())

    assert result["status"] == "mismatch"
    assert result["confidence"] == "strong_mismatch"


def test_expanded_pass_retains_inconclusive_when_no_comparison_qualifies(monkeypatch):
    from types import SimpleNamespace

    local = LocalCoverVariant(
        page_index=0,
        transformation="original",
        hashes=SimpleNamespace(perceptual_hash=0, difference_hash=0, average_hash=0),
    )
    remote = SimpleNamespace(perceptual_hash=15, difference_hash=15, average_hash=1)
    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda *_args: b"remote")
    monkeypatch.setattr(
        cover_matching, "_cached_provider_hashes",
        lambda *_args, **_kwargs: (remote, remote),
    )
    monkeypatch.setattr(cover_matching, "hamming_distance", lambda left, right: abs(left - right))
    issue = {"image": {"original_url": "https://comicvine.gamespot.com/uncertain.png"}}

    result = compare_cover_variants([local], issue, DummyCache())

    assert result["status"] == "inconclusive"
    assert result["confidence"] == "weak"


def test_expanded_pass_prefers_strong_match_over_lower_sum_probable_match(monkeypatch):
    from types import SimpleNamespace

    local = LocalCoverVariant(
        page_index=0,
        transformation="original",
        hashes=SimpleNamespace(perceptual_hash=0, difference_hash=0, average_hash=0),
    )
    hashes = {
        "primary": SimpleNamespace(perceptual_hash=12, difference_hash=20, average_hash=1),
        "alternate": SimpleNamespace(perceptual_hash=8, difference_hash=14, average_hash=16),
    }
    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda url, _cache: url.encode())
    monkeypatch.setattr(
        cover_matching,
        "_cached_provider_hashes",
        lambda url, *_args, **_kwargs: (
            hashes["alternate" if "alternate" in url else "primary"],
            hashes["alternate" if "alternate" in url else "primary"],
        ),
    )
    monkeypatch.setattr(cover_matching, "hamming_distance", lambda left, right: abs(left - right))
    issue = {
        "image": {"original_url": "https://comicvine.gamespot.com/primary.png"},
        "associated_images": [{"original_url": "https://static.comicvine.com/alternate.png"}],
    }

    result = compare_cover_variants([local], issue, DummyCache())

    assert result["status"] == "match"
    assert result["confidence"] == "strong"
    assert result["matched_image_index"] == 1
