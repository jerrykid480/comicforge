"""Persistent ComicVine series identity stored alongside the expiring API cache.

Only series-level identity is retained. Individual issue IDs already live in each
comic's ComicInfo.xml and are intentionally not duplicated here.
"""
from __future__ import annotations

import os
import re
import sqlite3
import threading
from pathlib import Path
from typing import Any

_LOCK = threading.RLock()


def _database_path():
    configured = os.environ.get("COMICSMITH_CONFIG_DIR")
    if configured is None:
        default_root = Path("/config")
        configured = default_root if default_root.exists() and os.access(default_root, os.W_OK) else Path.home() / ".local/share/comicsmith"
    return Path(configured) / "cache" / "comicsmith_cache.sqlite3"


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(_database_path(), timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout=30000")
    connection.execute("""
        CREATE TABLE IF NOT EXISTS comicvine_series (
            volume_id INTEGER PRIMARY KEY,
            series_name TEXT NOT NULL,
            publisher TEXT,
            series_start_year TEXT,
            confirmed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_cv_series_name ON comicvine_series(series_name COLLATE NOCASE)"
    )
    return connection


def _id(value: Any) -> int | None:
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return number if 0 < number <= 2_147_483_647 else None


def normalize_series(value: Any) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(value or "").casefold()).split())


def record_confirmation(
    *, volume_id: Any, series_name: Any, publisher: Any = None,
    series_start_year: Any = None,
) -> bool:
    """Record a confirmed ComicVine volume identity without duplicating issue IDs."""
    volume = _id(volume_id)
    series = str(series_name or "").strip()
    if not volume or not series:
        return False
    with _LOCK, _connect() as connection:
        connection.execute("""
            INSERT INTO comicvine_series(volume_id,series_name,publisher,series_start_year)
            VALUES(?,?,?,?)
            ON CONFLICT(volume_id) DO UPDATE SET
                series_name=excluded.series_name,
                publisher=COALESCE(excluded.publisher,comicvine_series.publisher),
                series_start_year=COALESCE(excluded.series_start_year,comicvine_series.series_start_year),
                confirmed_at=CURRENT_TIMESTAMP
        """, (volume, series, str(publisher).strip() if publisher else None,
              str(series_start_year).strip() if series_start_year else None))
    return True


def find_series(series_name: str, publisher: str | None = None) -> list[dict[str, Any]]:
    """Return persistent volume associations matching the supplied series and publisher."""
    if not normalize_series(series_name):
        return []
    with _LOCK, _connect() as connection:
        rows = connection.execute("""
            SELECT volume_id,series_name,publisher,series_start_year,confirmed_at
            FROM comicvine_series
            WHERE lower(series_name)=lower(?)
               OR lower(replace(series_name, ':', ''))=lower(replace(?, ':', ''))
            ORDER BY confirmed_at DESC
        """, (series_name.strip(), series_name.strip())).fetchall()
    results = [dict(row) for row in rows]
    if publisher:
        wanted = normalize_series(publisher)
        results = [row for row in results if not row["publisher"] or normalize_series(row["publisher"]) == wanted]
    return results


def update_series_start_year(volume_id: Any, series_start_year: Any) -> None:
    """Enrich a confirmed volume association with ComicVine's canonical start year."""
    volume = _id(volume_id)
    year = str(series_start_year or "").strip()
    if not volume or not re.fullmatch(r"(?:19|20)\d{2}", year):
        return
    with _LOCK, _connect() as connection:
        connection.execute(
            "UPDATE comicvine_series SET series_start_year=? WHERE volume_id=?",
            (year, volume),
        )
