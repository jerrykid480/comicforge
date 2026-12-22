from types import SimpleNamespace

import pytest

from archive_manager.services.archive_safety import (
    ArchiveLimits,
    UnsafeArchiveError,
    validate_archive_entries,
    validate_member_name,
)


@pytest.mark.parametrize(
    "name",
    ["../escape.jpg", "pages/../../escape.jpg", "/absolute.jpg", r"C:\\escape.jpg", r"..\\escape.jpg", "bad\x00name.jpg"],
)
def test_rejects_unsafe_member_names(name: str) -> None:
    with pytest.raises(UnsafeArchiveError):
        validate_member_name(name)


def test_accepts_normal_nested_member_name() -> None:
    validate_member_name("pages/001.jpg")


def test_rejects_entry_count_limit() -> None:
    entries = [SimpleNamespace(filename=f"{i}.jpg", file_size=1, compress_size=1) for i in range(3)]
    with pytest.raises(UnsafeArchiveError, match="too many entries"):
        validate_archive_entries(entries, limits=ArchiveLimits(max_entries=2))


def test_rejects_total_uncompressed_size_limit() -> None:
    entries = [SimpleNamespace(filename="a.jpg", file_size=8, compress_size=8)]
    with pytest.raises(UnsafeArchiveError, match="total uncompressed"):
        validate_archive_entries(entries, limits=ArchiveLimits(max_total_uncompressed_bytes=7))


def test_rejects_suspicious_compression_ratio() -> None:
    entry = SimpleNamespace(filename="bomb.bin", file_size=10_000, compress_size=1)
    with pytest.raises(UnsafeArchiveError, match="compression ratio"):
        validate_archive_entries([entry])


def test_rejects_symlink_entry() -> None:
    entry = SimpleNamespace(filename="link", file_size=0, compress_size=0, external_attr=(0o120777 << 16))
    with pytest.raises(UnsafeArchiveError, match="symbolic link"):
        validate_archive_entries([entry])
