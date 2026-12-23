"""Disk-backed, bounded folder-discovery snapshots."""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

from .storage_paths import StoragePaths

DISCOVERY_TTL_SECONDS = 600
DISCOVERY_MAX_SESSIONS = 4


def _now() -> datetime:
    return datetime.now(timezone.utc)


class DiscoveryStore:
    """Persist paged path snapshots without retaining whole libraries in RAM."""

    def __init__(self, data_dir: Path | str | None = None) -> None:
        storage = StoragePaths(data_dir)
        storage.ensure_directories()
        self.db_path = storage.cache_directory / "discovery.sqlite3"
        self._lock = threading.RLock()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=30000")
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA journal_mode=WAL")
        return connection

    def _initialize(self) -> None:
        with self._lock, self._connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS discovery_sessions (
                    id TEXT PRIMARY KEY, path TEXT NOT NULL, recursive INTEGER NOT NULL,
                    created_at TEXT NOT NULL, accessed_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS discovery_paths (
                    session_id TEXT NOT NULL REFERENCES discovery_sessions(id) ON DELETE CASCADE,
                    path TEXT NOT NULL, sort_key TEXT NOT NULL,
                    PRIMARY KEY(session_id, path)
                );
                CREATE INDEX IF NOT EXISTS idx_discovery_paths_order
                    ON discovery_paths(session_id, sort_key, path);
                CREATE INDEX IF NOT EXISTS idx_discovery_sessions_access
                    ON discovery_sessions(accessed_at);
                CREATE TABLE IF NOT EXISTS browse_sessions (
                    id TEXT PRIMARY KEY, path TEXT NOT NULL,
                    created_at TEXT NOT NULL, accessed_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS browse_entries (
                    session_id TEXT NOT NULL REFERENCES browse_sessions(id) ON DELETE CASCADE,
                    ordinal INTEGER NOT NULL, kind TEXT NOT NULL, sort_key TEXT NOT NULL,
                    name TEXT NOT NULL, entry_json TEXT NOT NULL,
                    PRIMARY KEY(session_id, ordinal)
                );
                CREATE INDEX IF NOT EXISTS idx_browse_entries_order
                    ON browse_entries(session_id, kind, sort_key, name);
                CREATE INDEX IF NOT EXISTS idx_browse_sessions_access
                    ON browse_sessions(accessed_at);
            """)

    def _purge_expired(self, connection: sqlite3.Connection, now: datetime) -> None:
        cutoff = (now - timedelta(seconds=DISCOVERY_TTL_SECONDS)).isoformat()
        connection.execute("DELETE FROM discovery_sessions WHERE accessed_at<=?", (cutoff,))

    def create_snapshot(self, path: str, recursive: bool, candidates: Iterable[str]) -> str:
        now = _now().isoformat()
        session_id = uuid.uuid4().hex
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._purge_expired(connection, _now())
            connection.execute(
                "INSERT INTO discovery_sessions(id,path,recursive,created_at,accessed_at) VALUES(?,?,?,?,?)",
                (session_id, path, int(recursive), now, now),
            )
            connection.executemany(
                "INSERT OR IGNORE INTO discovery_paths(session_id,path,sort_key) VALUES(?,?,?)",
                ((session_id, candidate, candidate.casefold()) for candidate in candidates),
            )
            excess = connection.execute(
                "SELECT id FROM discovery_sessions ORDER BY accessed_at DESC, created_at DESC LIMIT -1 OFFSET ?",
                (DISCOVERY_MAX_SESSIONS,),
            ).fetchall()
            connection.executemany("DELETE FROM discovery_sessions WHERE id=?", ((row["id"],) for row in excess))
            connection.commit()
        return session_id

    def get_page(self, session_id: str, path: str, recursive: bool, offset: int, limit: int) -> tuple[int, list[str]]:
        now = _now()
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._purge_expired(connection, now)
            session = connection.execute(
                "SELECT path,recursive FROM discovery_sessions WHERE id=?", (session_id,)
            ).fetchone()
            if session is None:
                connection.commit()
                raise KeyError(session_id)
            if session["path"] != path or bool(session["recursive"]) != recursive:
                connection.rollback()
                raise ValueError("Discovery session does not match the requested folder.")
            connection.execute("UPDATE discovery_sessions SET accessed_at=? WHERE id=?", (now.isoformat(), session_id))
            total = connection.execute(
                "SELECT COUNT(*) FROM discovery_paths WHERE session_id=?", (session_id,)
            ).fetchone()[0]
            rows = connection.execute(
                "SELECT path FROM discovery_paths WHERE session_id=? ORDER BY sort_key,path LIMIT ? OFFSET ?",
                (session_id, limit, offset),
            ).fetchall()
            connection.commit()
        return total, [row["path"] for row in rows]


    def create_browse_snapshot(self, path: str, entries: Iterable[dict]) -> str:
        """Persist one directory listing for stable, bounded picker pagination."""
        now = _now().isoformat()
        session_id = uuid.uuid4().hex
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._purge_browse_expired(connection, _now())
            connection.execute(
                "INSERT INTO browse_sessions(id,path,created_at,accessed_at) VALUES(?,?,?,?)",
                (session_id, path, now, now),
            )
            connection.executemany(
                """INSERT INTO browse_entries(session_id,ordinal,kind,sort_key,name,entry_json)
                   VALUES(?,?,?,?,?,?)""",
                (
                    (session_id, index, entry["kind"], entry["name"].casefold(),
                     entry["name"], json.dumps(entry, separators=(",", ":")))
                    for index, entry in enumerate(entries)
                ),
            )
            excess = connection.execute(
                "SELECT id FROM browse_sessions ORDER BY accessed_at DESC,created_at DESC LIMIT -1 OFFSET ?",
                (DISCOVERY_MAX_SESSIONS,),
            ).fetchall()
            connection.executemany("DELETE FROM browse_sessions WHERE id=?", ((row["id"],) for row in excess))
            connection.commit()
        return session_id

    def _purge_browse_expired(self, connection: sqlite3.Connection, now: datetime) -> None:
        cutoff = (now - timedelta(seconds=DISCOVERY_TTL_SECONDS)).isoformat()
        connection.execute("DELETE FROM browse_sessions WHERE accessed_at<=?", (cutoff,))

    def get_browse_page(self, session_id: str, path: str, offset: int, limit: int) -> tuple[int, list[dict]]:
        now = _now()
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._purge_browse_expired(connection, now)
            session = connection.execute(
                "SELECT path FROM browse_sessions WHERE id=?", (session_id,)
            ).fetchone()
            if session is None:
                connection.commit()
                raise KeyError(session_id)
            if session["path"] != path:
                connection.rollback()
                raise ValueError("Browse session does not match the requested folder.")
            connection.execute("UPDATE browse_sessions SET accessed_at=? WHERE id=?", (now.isoformat(), session_id))
            total = connection.execute(
                "SELECT COUNT(*) FROM browse_entries WHERE session_id=?", (session_id,)
            ).fetchone()[0]
            rows = connection.execute(
                """SELECT entry_json FROM browse_entries WHERE session_id=?
                   ORDER BY CASE kind WHEN 'directory' THEN 0 ELSE 1 END, sort_key, name
                   LIMIT ? OFFSET ?""",
                (session_id, limit, offset),
            ).fetchall()
            connection.commit()
        return total, [json.loads(row["entry_json"]) for row in rows]
