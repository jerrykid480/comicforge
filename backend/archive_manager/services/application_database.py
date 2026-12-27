"""Schema ownership and connection setup for durable application data.

Application preferences, ComicVine series history, and remembered Move
locations share the application database. Disposable provider cache data lives
in a separate SQLite file and is initialized by CacheStore.
"""
from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from .database import connect_database
from .storage_paths import StoragePaths


def connect_application_database(
    config_dir: Path | str | None = None,
    *,
    database_path: Path | str | None = None,
) -> sqlite3.Connection:
    """Open the application database without running schema DDL."""
    path = Path(database_path) if database_path is not None else StoragePaths(config_dir).settings_database
    return connect_database(path)


def initialize_application_database(
    config_dir: Path | str | None = None,
    *,
    database_path: Path | str | None = None,
) -> None:
    """Create all application-owned tables and indexes on startup."""
    storage = StoragePaths(config_dir)
    if database_path is None:
        storage.ensure_directories()
        path = storage.settings_database
    else:
        path = Path(database_path)
        path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect_application_database(database_path=path)) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value_json TEXT NOT NULL,
                is_configured INTEGER NOT NULL DEFAULT 0
                    CHECK (is_configured IN (0, 1))
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS comicvine_series (
                volume_id INTEGER PRIMARY KEY,
                series_name TEXT NOT NULL,
                publisher TEXT,
                series_start_year TEXT,
                confirmed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                last_used_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_cv_series_name "
            "ON comicvine_series(series_name COLLATE NOCASE)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_cv_series_last_used "
            "ON comicvine_series(last_used_at)"
        )
        connection.execute("""
            CREATE TABLE IF NOT EXISTS series_move_destinations (
                normalized_series TEXT PRIMARY KEY,
                series_name TEXT NOT NULL,
                destination TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS comicvine_request_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                credential_hash TEXT NOT NULL,
                resource TEXT NOT NULL,
                requested_at REAL NOT NULL
            )
        """)
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_cv_request_history_window "
            "ON comicvine_request_history(credential_hash, resource, requested_at)"
        )
        connection.commit()
