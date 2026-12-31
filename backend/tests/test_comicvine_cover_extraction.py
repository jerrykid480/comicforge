from pathlib import Path

from archive_manager.services import identification_engine as providers
from archive_manager.services.cache_store import CacheStore
from archive_manager.services.cover_hash import CoverHashes


def test_local_cover_hashes_extracts_only_comicinfo_aware_front_cover(tmp_path, monkeypatch):
    comic = tmp_path / "sample.cbz"
    comic.write_bytes(b"archive")
    extracted = []
    transformed = []

    def extract(stream, name, *, page_index, with_page_index):
        assert stream.readable()
        extracted.append((name, page_index, with_page_index))
        return 4, b"front-cover-preview"

    monkeypatch.setattr(providers, "safe_mapped_path", lambda _path: Path(comic))
    monkeypatch.setattr(providers, "cache_store", CacheStore(tmp_path / "config"))
    monkeypatch.setattr(providers, "extract_cover_image_bytes", extract)
    monkeypatch.setattr(
        providers, "compute_cover_hashes",
        lambda preview: CoverHashes(1, 2, 3),
    )

    def hash_variants(preview, *, include_original=True):
        transformed.append((preview, include_original))
        return [("contrast_normalized", CoverHashes(4, 5, 6))]

    monkeypatch.setattr(providers, "compute_cover_hash_variant_details", hash_variants)

    result = providers._local_comic_page_hashes(str(comic))

    assert isinstance(result, providers.LazyLocalCoverVariants)
    assert extracted == [("sample.cbz", 0, True)]
    assert transformed == []
    expanded = result.expand()
    assert transformed == [(b"front-cover-preview", False)]
    assert [(item.page_index, item.transformation, item.hashes) for item in expanded] == [
        (4, "original", CoverHashes(1, 2, 3)),
        (4, "contrast_normalized", CoverHashes(4, 5, 6)),
    ]


def test_local_cover_fingerprint_cache_reuses_hashes_for_unchanged_archive(tmp_path, monkeypatch):
    comic = tmp_path / "sample.cbz"
    comic.write_bytes(b"archive")
    cache = CacheStore(tmp_path / "config")
    extracted = []

    monkeypatch.setattr(providers, "safe_mapped_path", lambda _path: comic)
    monkeypatch.setattr(providers, "cache_store", cache)

    def extract(stream, name, *, page_index, with_page_index):
        extracted.append(page_index)
        return 0, b"front-cover"

    monkeypatch.setattr(providers, "extract_cover_image_bytes", extract)
    monkeypatch.setattr(
        providers, "compute_cover_hashes",
        lambda _preview: CoverHashes(average_hash=11, difference_hash=22, perceptual_hash=33),
    )
    monkeypatch.setattr(
        providers, "compute_cover_hash_variant_details",
        lambda _preview, *, include_original=True: [],
    )

    first = providers._local_comic_page_hashes(str(comic))
    second = providers._local_comic_page_hashes(str(comic))

    assert extracted == [0]
    assert isinstance(first, providers.LazyLocalCoverVariants)
    assert isinstance(second, providers.LazyLocalCoverVariants)
    assert second.original.hashes.average_hash == 11
    assert cache.stats()["categories"]["local_cover_fingerprint"]["entries"] == 1
    assert cache.stats()["categories"]["local_cover_fingerprint"]["entries"] == 1


def test_local_cover_fingerprint_cache_invalidates_when_archive_changes(tmp_path, monkeypatch):
    comic = tmp_path / "sample.cbz"
    comic.write_bytes(b"archive")
    cache = CacheStore(tmp_path / "config")
    extracted = []

    monkeypatch.setattr(providers, "safe_mapped_path", lambda _path: comic)
    monkeypatch.setattr(providers, "cache_store", cache)
    monkeypatch.setattr(
        providers,
        "extract_cover_image_bytes",
        lambda stream, name, *, page_index, with_page_index: (
            extracted.append(page_index) or (0, b"front-cover")
        ),
    )
    monkeypatch.setattr(
        providers, "compute_cover_hashes",
        lambda _preview: CoverHashes(average_hash=1, difference_hash=2, perceptual_hash=3),
    )

    providers._local_comic_page_hashes(str(comic))
    comic.write_bytes(b"archive contents changed")
    providers._local_comic_page_hashes(str(comic))

    assert extracted == [0, 0]
    assert cache.stats()["categories"]["local_cover_fingerprint"]["entries"] == 2


def test_local_cover_fingerprint_is_not_cached_if_archive_changes_during_hashing(tmp_path, monkeypatch):
    comic = tmp_path / "sample.cbz"
    comic.write_bytes(b"archive")
    cache = CacheStore(tmp_path / "config")

    monkeypatch.setattr(providers, "safe_mapped_path", lambda _path: comic)
    monkeypatch.setattr(providers, "cache_store", cache)
    monkeypatch.setattr(
        providers,
        "extract_cover_image_bytes",
        lambda stream, name, *, page_index, with_page_index: (0, b"front-cover"),
    )

    def hash_original(_preview):
        comic.write_bytes(b"changed while hashing")
        return CoverHashes(average_hash=1, difference_hash=2, perceptual_hash=3)

    monkeypatch.setattr(providers, "compute_cover_hashes", hash_original)

    result = providers._local_comic_page_hashes(str(comic))

    assert isinstance(result, providers.LazyLocalCoverVariants)
    assert cache.stats()["categories"]["local_cover_fingerprint"]["entries"] == 0



def test_local_cover_cache_uses_shared_file_fingerprint(tmp_path, monkeypatch):
    comic = tmp_path / "sample.cbz"
    comic.write_bytes(b"archive")
    cache = CacheStore(tmp_path / "config")
    fingerprints = []

    monkeypatch.setattr(providers, "safe_mapped_path", lambda _path: comic)
    monkeypatch.setattr(providers, "cache_store", cache)
    monkeypatch.setattr(
        providers,
        "file_fingerprint",
        lambda path: fingerprints.append(path) or "shared-v2-fingerprint",
    )
    monkeypatch.setattr(
        providers,
        "extract_cover_image_bytes",
        lambda stream, name, *, page_index, with_page_index: (0, b"front-cover"),
    )
    monkeypatch.setattr(
        providers, "compute_cover_hashes",
        lambda preview: CoverHashes(11, 22, 33),
    )

    result = providers._local_comic_page_hashes(str(comic))

    assert result.original.hashes == CoverHashes(11, 22, 33)
    assert fingerprints == [comic, comic]
