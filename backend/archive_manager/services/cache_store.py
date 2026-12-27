"""SQLite-backed metadata and thumbnail cache with bounded retention."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .database import connect_database
from .storage_paths import StoragePaths

CACHE_SCHEMA_VERSION = 1
DEFAULT_TTLS_DAYS = {
    "series_search": 7,
    "series_metadata": 365,
    "issue_metadata": 365,
    "provider_response": 30,
    "cover_thumbnail": 30,
    "cover_lightbox": 30,
}
MAX_CACHE_BYTES = 1024 * 1024 * 1024


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CacheStore:
    """Thread-safe cache store. Each operation owns its SQLite connection."""

    def __init__(self, config_dir: Path | str | None = None, max_bytes: int = MAX_CACHE_BYTES):
        self.storage = StoragePaths(config_dir)
        self.storage.ensure_directories()
        self.cache_dir = self.storage.cache_directory
        self.db_path = self.storage.cache_database
        self.max_bytes = max_bytes
        self._lock = threading.RLock()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        con = connect_database(self.db_path)
        con.execute("PRAGMA journal_mode=WAL")
        return con

    def _initialize(self) -> None:
        # Auto-vacuum must be configured before WAL on a new database. For an
        # existing database, SQLite applies the header change only after
        # VACUUM, which rebuilds the disposable cache while preserving rows.
        with self._lock, connect_database(self.db_path) as con:
            current_auto_vacuum = con.execute("PRAGMA auto_vacuum").fetchone()[0]
            if current_auto_vacuum != 2:
                con.execute("PRAGMA auto_vacuum=INCREMENTAL")
                if con.execute("PRAGMA auto_vacuum").fetchone()[0] != 2:
                    con.execute("VACUUM")
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("CREATE TABLE IF NOT EXISTS cache_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            row = con.execute("SELECT value FROM cache_meta WHERE key='schema_version'").fetchone()
            if row and int(row["value"]) != CACHE_SCHEMA_VERSION:
                con.execute("DROP TABLE IF EXISTS cache_entries")
                con.execute("DELETE FROM cache_meta WHERE key='schema_version'")
            con.execute("""
                CREATE TABLE IF NOT EXISTS cache_entries (
                    category TEXT NOT NULL, cache_key TEXT NOT NULL, payload BLOB NOT NULL,
                    payload_type TEXT NOT NULL, complete INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL, expires_at TEXT NOT NULL, accessed_at TEXT NOT NULL,
                    PRIMARY KEY (category, cache_key)
                )
            """)
            con.execute("CREATE INDEX IF NOT EXISTS idx_cache_expiry ON cache_entries(expires_at)")
            con.execute("CREATE INDEX IF NOT EXISTS idx_cache_lru ON cache_entries(accessed_at)")
            con.execute("INSERT OR REPLACE INTO cache_meta(key,value) VALUES('schema_version',?)",
                        (str(CACHE_SCHEMA_VERSION),))
            con.execute("INSERT OR IGNORE INTO cache_meta(key,value) VALUES('last_cleanup_at',?)",
                        (_utc_now().isoformat(),))

    def _validate_category(self, category: str, ttl_days: int | None = None) -> int:
        if category not in DEFAULT_TTLS_DAYS:
            raise ValueError("Unknown cache category")
        ttl = DEFAULT_TTLS_DAYS[category] if ttl_days is None else ttl_days
        if ttl < 1 or ttl > 3650:
            raise ValueError("Cache retention must be between 1 and 3650 days")
        return ttl

    def _put(self, category: str, key: str, payload: bytes, payload_type: str,
             ttl_days: int | None, complete: bool) -> None:
        ttl = self._validate_category(category, ttl_days)
        now = _utc_now()
        with self._lock, self._connect() as con:
            if not complete:
                old = con.execute(
                    "SELECT complete FROM cache_entries WHERE category=? AND cache_key=?", (category, key)
                ).fetchone()
                if old and old["complete"]:
                    return
            con.execute("""
                INSERT INTO cache_entries
                (category,cache_key,payload,payload_type,complete,created_at,expires_at,accessed_at)
                VALUES (?,?,?,?,?,?,?,?)
                ON CONFLICT(category,cache_key) DO UPDATE SET
                payload=excluded.payload,payload_type=excluded.payload_type,complete=excluded.complete,
                created_at=excluded.created_at,expires_at=excluded.expires_at,accessed_at=excluded.accessed_at
            """, (category, key, payload, payload_type, int(complete), now.isoformat(),
                  (now + timedelta(days=ttl)).isoformat(), now.isoformat()))
        self.cleanup()

    def put_json(self, category: str, key: str, value: Any, *,
                 ttl_days: int | None = None, complete: bool = True) -> None:
        raw = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._put(category, key, raw, "json", ttl_days, complete)

    def get_json(self, category: str, key: str) -> Any | None:
        raw = self._get(category, key, "json")
        return json.loads(raw.decode("utf-8")) if raw is not None else None

    def put_bytes(self, category: str, key: str, value: bytes, *,
                  ttl_days: int | None = None, complete: bool = True) -> None:
        self._put(category, key, value, "bytes", ttl_days, complete)

    def get_bytes(self, category: str, key: str) -> bytes | None:
        return self._get(category, key, "bytes")

    def _get(self, category: str, key: str, payload_type: str) -> bytes | None:
        self._validate_category(category)
        now = _utc_now().isoformat()
        with self._lock, self._connect() as con:
            row = con.execute("""
                SELECT payload FROM cache_entries
                WHERE category=? AND cache_key=? AND payload_type=? AND expires_at>?
            """, (category, key, payload_type, now)).fetchone()
            if row is None:
                con.execute("DELETE FROM cache_entries WHERE category=? AND cache_key=? AND expires_at<=?",
                            (category, key, now))
                return None
            con.execute("UPDATE cache_entries SET accessed_at=? WHERE category=? AND cache_key=?",
                        (now, category, key))
            return bytes(row["payload"])

    def cleanup(self) -> dict[str, int]:
        now = _utc_now().isoformat()
        with self._lock, self._connect() as con:
            expired = con.execute("DELETE FROM cache_entries WHERE expires_at<=?", (now,)).rowcount
            total = con.execute("SELECT COALESCE(SUM(length(payload)),0) FROM cache_entries").fetchone()[0]
            evicted = 0
            if total > self.max_bytes:
                rows = con.execute(
                    "SELECT category,cache_key,length(payload) AS size FROM cache_entries ORDER BY accessed_at"
                ).fetchall()
                for row in rows:
                    if total <= self.max_bytes:
                        break
                    con.execute("DELETE FROM cache_entries WHERE category=? AND cache_key=?",
                                (row["category"], row["cache_key"]))
                    total -= row["size"]
                    evicted += 1
            con.execute("INSERT OR REPLACE INTO cache_meta(key,value) VALUES('last_cleanup_at',?)",
                        (_utc_now().isoformat(),))
            con.commit()
            if expired or evicted:
                con.execute("PRAGMA incremental_vacuum(200)")
                con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return {"expired_removed": expired, "size_evicted": evicted}

    def _database_disk_bytes(self) -> int:
        """Return the on-disk size of SQLite and its active sidecar files."""
        paths = (self.db_path, Path(f"{self.db_path}-wal"), Path(f"{self.db_path}-shm"))
        total = 0
        for path in paths:
            try:
                total += path.stat().st_size
            except FileNotFoundError:
                continue
        return total

    def stats(self) -> dict[str, Any]:
        self.cleanup()
        with self._lock, self._connect() as con:
            rows = con.execute("""
                SELECT category,COUNT(*) AS entries,COALESCE(SUM(length(payload)),0) AS bytes,
                       MIN(expires_at) AS next_expiry
                FROM cache_entries GROUP BY category
            """).fetchall()
            categories = {
                name: {"entries": 0, "bytes": 0, "retention_days": ttl}
                for name, ttl in DEFAULT_TTLS_DAYS.items()
            }
            for row in rows:
                categories[row["category"]].update({
                    "entries": row["entries"], "bytes": row["bytes"], "next_expiry": row["next_expiry"]
                })
            last_cleanup = con.execute("SELECT value FROM cache_meta WHERE key='last_cleanup_at'").fetchone()
            return {
                "database": str(self.db_path),
                "last_cleanup_at": last_cleanup["value"] if last_cleanup else None,
                "total_entries": sum(item["entries"] for item in categories.values()),
                "total_bytes": sum(item["bytes"] for item in categories.values()),
                "database_bytes": self._database_disk_bytes(),
                "max_bytes": self.max_bytes,
                "categories": categories,
            }

    def clear(self, category: str | None = None) -> int:
        with self._lock, self._connect() as con:
            if category is None:
                count = con.execute("SELECT COUNT(*) FROM cache_entries").fetchone()[0]
                con.execute("DELETE FROM cache_entries")
            else:
                self._validate_category(category)
                count = con.execute("DELETE FROM cache_entries WHERE category=?", (category,)).rowcount
            if count:
                con.commit()
                con.execute("PRAGMA incremental_vacuum(200)")
                con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            return count
