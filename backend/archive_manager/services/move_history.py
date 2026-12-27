"""Persistent destination history for comics moved by ComicInfo series.

Remembered destinations are application-owned data, separate from disposable
provider cache entries and their expiration/eviction lifecycle.
"""
from __future__ import annotations

import re
import sqlite3
import threading
from pathlib import Path
from typing import Iterable

from .application_database import connect_application_database
from .storage_paths import StoragePaths

_LOCK = threading.RLock()


def _database_path() -> Path:
    return StoragePaths().settings_database


def _connect() -> sqlite3.Connection:
    """Open the initialized application database without schema changes."""
    return connect_application_database()


def normalize_move_series(value: object) -> str:
    """Conservative identity normalization, preserving punctuation and words."""
    return re.sub(r"\s+", " ", str(value or "").strip()).casefold()


def get_move_destinations(series_names: Iterable[str]) -> dict[str, dict[str, str]]:
    """Load all remembered destinations for a selection with one SQLite query."""
    keys = sorted({normalize_move_series(value) for value in series_names} - {""})
    if not keys:
        return {}
    placeholders = ",".join("?" for _ in keys)
    with _LOCK, _connect() as connection:
        rows = connection.execute(
            "SELECT normalized_series, series_name, destination "
            f"FROM series_move_destinations WHERE normalized_series IN ({placeholders})",
            keys,
        ).fetchall()
    return {row["normalized_series"]: {
        "series_name": row["series_name"],
        "destination": row["destination"],
    } for row in rows}


def get_move_destination(series_name: str) -> dict[str, str] | None:
    key = normalize_move_series(series_name)
    return get_move_destinations([series_name]).get(key)


def record_move_destinations(entries: Iterable[tuple[str, str]]) -> list[str]:
    """Remember a series only when this successful operation gives it one destination.

    If comics with the same series identity were moved to different destinations
    in one operation, retain the previous mapping rather than choosing arbitrarily.
    """
    grouped: dict[str, tuple[str, set[str]]] = {}
    for series_name, destination in entries:
        key = normalize_move_series(series_name)
        exact = str(series_name or "").strip()
        target = str(destination or "").strip()
        if not key or not exact or not target:
            continue
        if key not in grouped:
            grouped[key] = (exact, set())
        grouped[key][1].add(target)

    updated: list[str] = []
    with _LOCK, _connect() as connection:
        for key, (series_name, destinations) in grouped.items():
            if len(destinations) != 1:
                continue
            destination = next(iter(destinations))
            connection.execute("""
                INSERT INTO series_move_destinations(normalized_series, series_name, destination)
                VALUES(?,?,?)
                ON CONFLICT(normalized_series) DO UPDATE SET
                    series_name=excluded.series_name,
                    destination=excluded.destination,
                    updated_at=CURRENT_TIMESTAMP
            """, (key, series_name, destination))
            updated.append(key)
    return updated
