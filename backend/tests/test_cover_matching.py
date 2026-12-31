from io import BytesIO
from types import SimpleNamespace

from PIL import Image

from archive_manager.services import cover_matching
from archive_manager.services.cover_hash import compute_cover_hashes
from archive_manager.services.cover_matching import LazyLocalCoverVariants, LocalCoverVariant, compare_cover_variants, issue_cover_urls


def _image_bytes(invert: bool = False) -> bytes:
    image = Image.new("RGB", (80, 120))
    pixels = image.load()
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


def test_issue_cover_urls_excludes_associated_gallery_images():
    issue = {
        "image": {
            "original_url": "https://comicvine.gamespot.com/a.png",
            "medium_url": "https://comicvine.gamespot.com/a-medium.png",
            "small_url": "https://comicvine.gamespot.com/a-small.png",
        },
        "associated_images": [
            {"original_url": "https://static.comicvine.com/variant.png"},
        ],
    }
    assert issue_cover_urls(issue) == [
        "https://comicvine.gamespot.com/a.png",
        "https://comicvine.gamespot.com/a-medium.png",
        "https://comicvine.gamespot.com/a-small.png",
    ]


def test_issue_cover_urls_rejects_untrusted_hosts_and_duplicates():
    issue = {
        "image": {
            "original_url": "https://comicvine.gamespot.com/a.png",
            "medium_url": "https://comicvine.gamespot.com/a.png",
            "small_url": "http://static.comicvine.com/insecure.png",
        },
        "associated_images": [
            {"original_url": "https://example.com/evil.png"},
            {"original_url": "https://static.comicvine.com/gallery.png"},
        ],
    }
    assert issue_cover_urls(issue) == ["https://comicvine.gamespot.com/a.png"]


def test_cover_match_uses_primary_first_and_reports_front_cover(monkeypatch):
    raw = _image_bytes()
    local = LocalCoverVariant(page_index=0, transformation="original", hashes=compute_cover_hashes(raw))
    issue = {"image": {"original_url": "https://comicvine.gamespot.com/cover.png"}}
    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda *_args: raw)

    result = compare_cover_variants([local], issue, DummyCache())

    assert result["status"] == "match"
    assert result["confidence"] == "strong"
    assert result["matching_pass"] == "primary"
    assert result["matched_local_page_index"] == 0
    assert result["provider_images_compared"] == 1


def test_weak_primary_compares_local_front_cover_transformations_without_gallery_fetch(monkeypatch):
    raw = _image_bytes()
    local_hash = compute_cover_hashes(raw)
    local = [
        LocalCoverVariant(page_index=0, transformation="original", hashes=SimpleNamespace(
            perceptual_hash=30, difference_hash=30, average_hash=30)),
        LocalCoverVariant(page_index=0, transformation="black_border_crop", hashes=local_hash),
    ]
    issue = {
        "image": {
            "original_url": "https://comicvine.gamespot.com/primary.png",
            "medium_url": "https://comicvine.gamespot.com/medium.png",
        },
        "associated_images": [{"original_url": "https://static.comicvine.com/variant.png"}],
    }
    fetched = []
    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda url, _cache: fetched.append(url) or raw)

    result = compare_cover_variants(local, issue, DummyCache())

    assert result["status"] == "match"
    assert result["matched_transformation"] == "black_border_crop"
    assert result["matched_image_index"] == 0
    assert fetched == ["https://comicvine.gamespot.com/primary.png"]


def test_strong_primary_match_does_not_expand_local_variants(monkeypatch):
    raw = _image_bytes()
    original = LocalCoverVariant(page_index=0, transformation="original", hashes=compute_cover_hashes(raw))
    expanded = []

    def expand():
        expanded.append(True)
        raise AssertionError("expanded variants should not be generated for a strong primary match")

    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda *_args: raw)
    result = compare_cover_variants(
        LazyLocalCoverVariants(original=original, expand=expand),
        {"image": {"original_url": "https://comicvine.gamespot.com/cover.png"}},
        DummyCache(),
    )

    assert result["status"] == "match"
    assert result["matching_pass"] == "primary"
    assert expanded == []


def test_weak_primary_match_expands_local_variants_and_keeps_full_comparison(monkeypatch):
    original = LocalCoverVariant(
        page_index=0,
        transformation="original",
        hashes=SimpleNamespace(perceptual_hash=2**64 - 1, difference_hash=2**64 - 1, average_hash=2**64 - 1),
    )
    transformed = LocalCoverVariant(
        page_index=0,
        transformation="black_border_crop",
        hashes=SimpleNamespace(perceptual_hash=0, difference_hash=0, average_hash=0),
    )
    expanded = []

    def expand():
        expanded.append(True)
        return [original, transformed]

    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda *_args: b"remote")
    monkeypatch.setattr(
        cover_matching, "_cached_provider_hashes",
        lambda *_args, include_normalized=True, **_kwargs: (
            SimpleNamespace(perceptual_hash=0, difference_hash=0, average_hash=0),
            SimpleNamespace(perceptual_hash=0, difference_hash=0, average_hash=0) if include_normalized else None,
        ),
    )

    result = compare_cover_variants(
        LazyLocalCoverVariants(original=original, expand=expand),
        {"image": {"original_url": "https://comicvine.gamespot.com/cover.png"}},
        DummyCache(),
    )

    assert result["status"] == "match"
    assert result["matching_pass"] == "expanded"
    assert result["matched_transformation"] == "black_border_crop"
    assert result["local_variants_compared"] == 2
    assert expanded == [True]


def test_provider_resolution_is_only_a_download_failover(monkeypatch):
    raw = _image_bytes()
    local = LocalCoverVariant(page_index=0, transformation="original", hashes=compute_cover_hashes(raw))
    issue = {"image": {
        "original_url": "https://comicvine.gamespot.com/original.png",
        "medium_url": "https://comicvine.gamespot.com/medium.png",
    }}
    fetched = []

    def fetch(url, _cache):
        fetched.append(url)
        if url.endswith("original.png"):
            raise OSError("primary resolution unavailable")
        return raw

    monkeypatch.setattr(cover_matching, "fetch_provider_image", fetch)
    result = compare_cover_variants([local], issue, DummyCache())

    assert result["status"] == "match"
    assert fetched == [
        "https://comicvine.gamespot.com/original.png",
        "https://comicvine.gamespot.com/medium.png",
    ]


def test_provider_hashes_are_reused_from_the_existing_cache(monkeypatch):
    raw = _image_bytes()
    local = LocalCoverVariant(page_index=0, transformation="original", hashes=compute_cover_hashes(raw))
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


def test_cover_comparison_keeps_original_thresholds_for_different_cover(monkeypatch):
    local_raw = _image_bytes()
    remote_raw = _image_bytes(invert=True)
    local = LocalCoverVariant(page_index=0, transformation="original", hashes=compute_cover_hashes(local_raw))
    issue = {"image": {"original_url": "https://comicvine.gamespot.com/different.png"}}
    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda *_args: remote_raw)

    result = compare_cover_variants([local], issue, DummyCache())

    assert result["status"] in {"mismatch", "inconclusive"}
    assert result["status"] != "match"


def test_contrast_normalized_primary_image_can_resolve_weak_original_match(monkeypatch):
    local = LocalCoverVariant(
        page_index=0,
        transformation="original",
        hashes=SimpleNamespace(perceptual_hash=0, difference_hash=0, average_hash=0),
    )
    issue = {"image": {"original_url": "https://comicvine.gamespot.com/primary.png"}}
    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda *_args: b"primary")
    monkeypatch.setattr(
        cover_matching, "_cached_provider_hashes",
        lambda *_args, include_normalized=True, **_kwargs: (
            SimpleNamespace(perceptual_hash=30, difference_hash=30, average_hash=30),
            SimpleNamespace(perceptual_hash=1, difference_hash=1, average_hash=1) if include_normalized else None,
        ),
    )
    monkeypatch.setattr(cover_matching, "hamming_distance", lambda left, right: abs(left - right))

    result = compare_cover_variants([local], issue, DummyCache())

    assert result["status"] == "match"
    assert result["confidence"] == "strong"
    assert result["matched_provider_transformation"] == "contrast_normalized"


def test_expanded_pass_keeps_strong_mismatch_thresholds(monkeypatch):
    remote = SimpleNamespace(perceptual_hash=22, difference_hash=26, average_hash=40)
    local = LocalCoverVariant(
        page_index=0, transformation="original",
        hashes=SimpleNamespace(perceptual_hash=0, difference_hash=0, average_hash=0),
    )
    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda *_args: b"remote")
    monkeypatch.setattr(
        cover_matching, "_cached_provider_hashes",
        lambda *_args, include_normalized=True, **_kwargs: (remote, remote if include_normalized else None),
    )
    monkeypatch.setattr(cover_matching, "hamming_distance", lambda left, right: abs(left - right))

    result = compare_cover_variants([local], {"image": {"original_url": "https://comicvine.gamespot.com/cover.png"}}, DummyCache())

    assert result["status"] == "mismatch"
    assert result["confidence"] == "strong_mismatch"


def test_expanded_pass_keeps_inconclusive_when_no_threshold_qualifies(monkeypatch):
    remote = SimpleNamespace(perceptual_hash=15, difference_hash=15, average_hash=1)
    local = LocalCoverVariant(
        page_index=0, transformation="original",
        hashes=SimpleNamespace(perceptual_hash=0, difference_hash=0, average_hash=0),
    )
    monkeypatch.setattr(cover_matching, "fetch_provider_image", lambda *_args: b"remote")
    monkeypatch.setattr(
        cover_matching, "_cached_provider_hashes",
        lambda *_args, include_normalized=True, **_kwargs: (remote, remote if include_normalized else None),
    )
    monkeypatch.setattr(cover_matching, "hamming_distance", lambda left, right: abs(left - right))

    result = compare_cover_variants([local], {"image": {"original_url": "https://comicvine.gamespot.com/cover.png"}}, DummyCache())

    assert result["status"] == "inconclusive"
    assert result["confidence"] == "weak"
