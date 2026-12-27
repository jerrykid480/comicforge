"""Persistent ComicVine series identity stored in the application database.

Only series-level identity is retained. Individual issue IDs already live in each
comic's ComicInfo.xml and are intentionally not duplicated here.
"""
from __future__ import annotations

import re
import sqlite3
import threading
from pathlib import Path

from .application_database import connect_application_database
from .storage_paths import StoragePaths
from .text_matching import match_key
from typing import Any

_LOCK = threading.RLock()
SERIES_HISTORY_TTL_DAYS = 365


def _database_path() -> Path:
    return StoragePaths().settings_database


def _connect() -> sqlite3.Connection:
    """Open the initialized application database without schema changes."""
    return connect_application_database()


def _id(value: Any) -> int | None:
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return number if 0 < number <= 2_147_483_647 else None


def normalize_series(value: Any) -> str:
    """Normalize series names without applying franchise-specific aliases."""
    return match_key(str(value or ""))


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
                confirmed_at=CURRENT_TIMESTAMP,
                last_used_at=CURRENT_TIMESTAMP
        """, (
            volume, series, str(publisher).strip() if publisher else None,
            str(series_start_year).strip() if series_start_year else None,
        ))
    return True


def find_series(series_name: str, publisher: str | None = None) -> list[dict[str, Any]]:
    """Return matching series associations that have been used within the last year."""
    if not normalize_series(series_name):
        return []
    with _LOCK, _connect() as connection:
        connection.execute(
            "DELETE FROM comicvine_series WHERE last_used_at <= datetime('now', ?)",
            (f"-{SERIES_HISTORY_TTL_DAYS} days",),
        )
        rows = connection.execute("""
            SELECT volume_id,series_name,publisher,series_start_year,confirmed_at,last_used_at
            FROM comicvine_series
            WHERE last_used_at > datetime('now', ?)
            ORDER BY last_used_at DESC
        """, (f"-{SERIES_HISTORY_TTL_DAYS} days",)).fetchall()
    wanted_series = normalize_series(series_name)
    results = [dict(row) for row in rows if normalize_series(row["series_name"]) == wanted_series]
    if publisher:
        wanted = normalize_series(publisher)
        results = [row for row in results if not row["publisher"] or normalize_series(row["publisher"]) == wanted]
    return results


def mark_series_used(volume_id: Any) -> None:
    """Refresh inactivity time only after ComicVine successfully verifies the volume."""
    volume = _id(volume_id)
    if not volume:
        return
    with _LOCK, _connect() as connection:
        connection.execute(
            "UPDATE comicvine_series SET last_used_at=CURRENT_TIMESTAMP WHERE volume_id=?",
            (volume,),
        )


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
