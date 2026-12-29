"""Persistent application preferences stored in a dedicated SQLite database."""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import closing
from pathlib import Path
from typing import Any

from .application_database import connect_application_database, initialize_application_database
from .storage_paths import StoragePaths
from .app_contract import DEFAULT_ISSUE_PADDING, DEFAULT_RENAME_FORMAT, DEFAULT_VOLUME_PADDING

DEFAULT_SETTINGS: dict[str, Any] = {
    "rename_format": DEFAULT_RENAME_FORMAT,
    "issue_padding": DEFAULT_ISSUE_PADDING,
    "volume_padding": DEFAULT_VOLUME_PADDING,
    "identify_result_layout": "grid",
    "auto_repair": False,
    "comicvine_search_include_title": True,
    "comicvine_match_to_official_series": False,
}


class AppSettingsStore:
    """Thread-safe SQLite store for application preferences."""

    def __init__(self, config_dir: Path | str | None = None):
        self.storage = StoragePaths(config_dir)
        self.storage.ensure_directories()
        self.config_dir = self.storage.root
        self.db_path = self.storage.settings_database
        self._lock = threading.RLock()
        self._initialize()
        # The former JSON file is intentionally neither read nor modified.

    def _connect(self) -> sqlite3.Connection:
        return connect_application_database(database_path=self.db_path)

    def _initialize(self) -> None:
        initialize_application_database(self.config_dir, database_path=self.db_path)
        with self._lock, closing(self._connect()) as connection:
            connection.execute("DELETE FROM app_settings WHERE key=?", ("comicvine_search_include_year",))
            connection.executemany(
                "INSERT OR IGNORE INTO app_settings(key, value_json, is_configured) VALUES(?,?,0)",
                (
                    (key, json.dumps(value, ensure_ascii=False, separators=(",", ":")))
                    for key, value in DEFAULT_SETTINGS.items()
                ),
            )
            connection.commit()

    def read(self) -> tuple[dict[str, Any], bool]:
        try:
            with self._lock, closing(self._connect()) as connection:
                rows = connection.execute(
                    "SELECT key, value_json FROM app_settings"
                ).fetchall()
                configured = connection.execute(
                    "SELECT 1 FROM app_settings WHERE is_configured=1 LIMIT 1"
                ).fetchone() is not None
            settings = {row["key"]: json.loads(row["value_json"]) for row in rows}
        except (sqlite3.Error, json.JSONDecodeError) as exc:
            raise RuntimeError("Unable to read application settings database") from exc
        return {**DEFAULT_SETTINGS, **settings}, configured

    def stored_keys(self) -> set[str]:
        try:
            with self._lock, closing(self._connect()) as connection:
                rows = connection.execute(
                    "SELECT key FROM app_settings WHERE is_configured=1"
                ).fetchall()
        except sqlite3.Error as exc:
            raise RuntimeError("Unable to read application settings database") from exc
        return {row["key"] for row in rows}

    def write(self, settings: dict[str, Any]) -> dict[str, Any]:
        try:
            with self._lock, self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.executemany(
                    """
                    INSERT INTO app_settings(key, value_json, is_configured)
                    VALUES(?,?,1)
                    ON CONFLICT(key) DO UPDATE SET
                        value_json=excluded.value_json,
                        is_configured=1
                    """,
                    (
                        (key, json.dumps(value, ensure_ascii=False, separators=(",", ":")))
                        for key, value in settings.items()
                    ),
                )
                rows = connection.execute(
                    "SELECT key, value_json FROM app_settings"
                ).fetchall()
                connection.commit()
            saved = {row["key"]: json.loads(row["value_json"]) for row in rows}
        except (sqlite3.Error, json.JSONDecodeError) as exc:
            raise RuntimeError("Unable to save application settings database") from exc
        return {**DEFAULT_SETTINGS, **saved}


settings_store = AppSettingsStore()
