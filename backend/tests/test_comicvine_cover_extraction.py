from pathlib import Path

from archive_manager.api import providers


def test_local_cover_hashes_extracts_only_comicinfo_aware_front_cover(tmp_path, monkeypatch):
    comic = tmp_path / "sample.cbz"
    comic.write_bytes(b"archive")
    extracted = []
    transformed = []

    def extract(stream, name, *, page_index, with_page_index):
        assert stream.readable()
        extracted.append((name, page_index, with_page_index))
        return 4, b"front-cover-preview"

    def hash_variants(preview):
        transformed.append(preview)
        return [("original", "front-hash"), ("contrast_normalized", "normalized-hash")]

    monkeypatch.setattr(providers, "safe_mapped_path", lambda _path: Path(comic))
    monkeypatch.setattr(providers, "extract_cover_image_bytes", extract)
    monkeypatch.setattr(providers, "compute_cover_hash_variant_details", hash_variants)

    result = providers._local_comic_page_hashes(str(comic))

    assert extracted == [("sample.cbz", 0, True)]
    assert transformed == [b"front-cover-preview"]
    assert [(item.page_index, item.transformation, item.hashes) for item in result] == [
        (4, "original", "front-hash"),
        (4, "contrast_normalized", "normalized-hash"),
    ]
