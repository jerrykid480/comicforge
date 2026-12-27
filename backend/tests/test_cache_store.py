from datetime import timedelta
from pathlib import Path
import sqlite3

from archive_manager.services import cache_store as cache_store_module
from archive_manager.services.cache_store import CacheStore, DEFAULT_TTLS_DAYS, _utc_now
from archive_manager.services.app_settings import AppSettingsStore
from archive_manager.services import storage_paths
from archive_manager.services.identification_history import find_series, record_confirmation


def test_json_cache_round_trip_and_complete_record_protection(tmp_path: Path):
    cache = CacheStore(tmp_path)
    cache.put_json("series_metadata", "cv:123", {"name": "Batman"}, complete=True)
    cache.put_json("series_metadata", "cv:123", {"name": "partial"}, complete=False)
    assert cache.get_json("series_metadata", "cv:123") == {"name": "Batman"}


def test_bytes_cache_round_trip(tmp_path: Path):
    cache = CacheStore(tmp_path)
    cache.put_bytes("cover_thumbnail", "comic-a", b"jpeg-data")
    assert cache.get_bytes("cover_thumbnail", "comic-a") == b"jpeg-data"


def test_expired_entries_are_removed(tmp_path: Path):
    cache = CacheStore(tmp_path)
    cache.put_json("series_search", "batman", [{"id": 1}], ttl_days=1)
    with cache._connect() as con:
        con.execute("UPDATE cache_entries SET expires_at=?",
                    ((_utc_now() - timedelta(seconds=1)).isoformat(),))
    assert cache.get_json("series_search", "batman") is None
    assert cache.stats()["total_entries"] == 0


def test_cleanup_evicts_least_recently_used_to_respect_size_cap(tmp_path: Path):
    cache = CacheStore(tmp_path, max_bytes=12)
    cache.put_bytes("cover_thumbnail", "old", b"12345678")
    cache.put_bytes("cover_thumbnail", "new", b"abcdefgh")
    stats = cache.stats()
    assert stats["total_bytes"] <= 12
    assert cache.get_bytes("cover_thumbnail", "new") == b"abcdefgh"


def test_clear_category_and_clear_all_only_touch_cache(tmp_path: Path):
    cache = CacheStore(tmp_path)
    cache.put_json("series_search", "x", {"x": 1})
    cache.put_json("issue_metadata", "y", {"y": 2})
    assert cache.clear("series_search") == 1
    assert cache.get_json("issue_metadata", "y") == {"y": 2}
    assert cache.clear() == 1
    assert cache.stats()["total_entries"] == 0


def test_category_retention_defaults_are_explicit():
    assert DEFAULT_TTLS_DAYS == {
        "series_search": 7, "series_metadata": 365, "issue_metadata": 365,
        "provider_response": 30, "cover_thumbnail": 30, "cover_lightbox": 30,
    }


def test_stats_report_sqlite_disk_usage_separately_from_payload_bytes(tmp_path: Path):
    cache = CacheStore(tmp_path)
    payload = b"cached-image-payload"
    cache.put_bytes("cover_thumbnail", "comic-a", payload)

    stats = cache.stats()

    assert stats["total_bytes"] == len(payload)
    assert stats["database_bytes"] >= cache.db_path.stat().st_size
    assert stats["database_bytes"] > stats["total_bytes"]


def test_provider_cache_database_contains_only_cache_owned_tables(tmp_path: Path):
    cache = CacheStore(tmp_path)

    with sqlite3.connect(cache.db_path) as connection:
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

    assert tables == {"cache_meta", "cache_entries"}


def test_existing_cache_database_enables_incremental_vacuum_without_losing_entries(tmp_path: Path):
    paths = storage_paths.StoragePaths(tmp_path)
    paths.ensure_directories()
    database_path = paths.cache_database

    with sqlite3.connect(database_path) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("""
            CREATE TABLE cache_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)
        """)
        connection.execute("""
            CREATE TABLE cache_entries (
                category TEXT NOT NULL, cache_key TEXT NOT NULL, payload BLOB NOT NULL,
                payload_type TEXT NOT NULL, complete INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL, expires_at TEXT NOT NULL, accessed_at TEXT NOT NULL,
                PRIMARY KEY (category, cache_key)
            )
        """)
        connection.execute(
            "INSERT INTO cache_meta(key,value) VALUES('schema_version',?)",
            (str(cache_store_module.CACHE_SCHEMA_VERSION),),
        )
        connection.execute("""
            INSERT INTO cache_entries
            (category,cache_key,payload,payload_type,complete,created_at,expires_at,accessed_at)
            VALUES ('cover_thumbnail','existing',?,'bytes',1,'2026-01-01','2999-01-01','2026-01-01')
        """, (b"preserve-this-cache-entry",))

    cache = CacheStore(tmp_path)

    with cache._connect() as connection:
        assert connection.execute("PRAGMA auto_vacuum").fetchone()[0] == 2
    assert cache.get_bytes("cover_thumbnail", "existing") == b"preserve-this-cache-entry"


def test_cache_schema_reset_does_not_touch_application_owned_history(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(storage_paths, "default_data_root", lambda: tmp_path)
    AppSettingsStore(tmp_path)
    cache = CacheStore(tmp_path)
    cache.put_json("series_search", "temporary", {"result": "cached"})
    record_confirmation(volume_id=9001, series_name="Persistent Series")

    monkeypatch.setattr(
        cache_store_module, "CACHE_SCHEMA_VERSION",
        cache_store_module.CACHE_SCHEMA_VERSION + 1,
    )
    reset_cache = CacheStore(tmp_path)

    assert reset_cache.get_json("series_search", "temporary") is None
    assert [row["volume_id"] for row in find_series("Persistent Series")] == [9001]
    with sqlite3.connect(reset_cache.db_path) as connection:
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert tables == {"cache_meta", "cache_entries"}
