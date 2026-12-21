"""Persistent, non-expiring ComicVine series and issue associations.

This database is deliberately separate from the evictable API response cache.
"""
from __future__ import annotations

import os
import re
import sqlite3
import threading
from pathlib import Path
from typing import Any

_LOCK = threading.RLock()


def _database_path() -> Path:
    configured = os.environ.get("COMICSMITH_CONFIG_DIR")
    if configured:
        root = Path(configured)
    else:
        default = Path("/config")
        root = default if default.exists() and os.access(default, os.W_OK) else Path.home() / ".local/share/comicsmith"
    directory = root / "data"
    directory.mkdir(parents=True, exist_ok=True)
    return directory / "identification_history.sqlite3"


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
    connection.execute("""
        CREATE TABLE IF NOT EXISTS comicvine_issues (
            issue_id INTEGER PRIMARY KEY,
            volume_id INTEGER NOT NULL,
            issue_number TEXT,
            issue_year TEXT,
            file_path TEXT,
            confirmed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(volume_id) REFERENCES comicvine_series(volume_id)
        )
    """)
    connection.execute("CREATE INDEX IF NOT EXISTS idx_cv_series_name ON comicvine_series(series_name COLLATE NOCASE)")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_cv_issue_volume ON comicvine_issues(volume_id, issue_number)")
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
    *, volume_id: Any, issue_id: Any, series_name: Any, publisher: Any = None,
    series_start_year: Any = None, issue_number: Any = None, issue_year: Any = None,
    file_path: str | None = None,
) -> bool:
    """Record identifiers only when both IDs and a usable series name are present."""
    volume = _id(volume_id)
    issue = _id(issue_id)
    series = str(series_name or "").strip()
    if not volume or not issue or not series:
        return False
    with _LOCK, _connect() as connection:
        connection.execute("""
            INSERT INTO comicvine_series(volume_id,series_name,publisher,series_start_year)
            VALUES(?,?,?,?)
            ON CONFLICT(volume_id) DO UPDATE SET
                series_name=excluded.series_name,
                publisher=COALESCE(excluded.publisher,comicvine_series.publisher),
                series_start_year=COALESCE(excluded.series_start_year,comicvine_series.series_start_year)
        """, (volume, series, str(publisher).strip() if publisher else None,
              str(series_start_year).strip() if series_start_year else None))
        connection.execute("""
            INSERT INTO comicvine_issues(issue_id,volume_id,issue_number,issue_year,file_path)
            VALUES(?,?,?,?,?)
            ON CONFLICT(issue_id) DO UPDATE SET
                volume_id=excluded.volume_id,
                issue_number=COALESCE(excluded.issue_number,comicvine_issues.issue_number),
                issue_year=COALESCE(excluded.issue_year,comicvine_issues.issue_year),
                file_path=COALESCE(excluded.file_path,comicvine_issues.file_path)
        """, (issue, volume, str(issue_number).strip() if issue_number else None,
              str(issue_year).strip() if issue_year else None, file_path))
    return True


def find_series(series_name: str, publisher: str | None = None) -> list[dict[str, Any]]:
    """Return persistent volume associations matching normalized series and publisher."""
    normalized = normalize_series(series_name)
    if not normalized:
        return []
    with _LOCK, _connect() as connection:
        rows = connection.execute("""
            SELECT s.volume_id,s.series_name,s.publisher,s.series_start_year,
                   COUNT(i.issue_id) AS confirmed_issue_count,
                   MAX(i.confirmed_at) AS last_confirmed_at
            FROM comicvine_series s
            LEFT JOIN comicvine_issues i ON i.volume_id=s.volume_id
            WHERE lower(s.series_name)=lower(?)
               OR lower(replace(s.series_name, ':', ''))=lower(replace(?, ':', ''))
            GROUP BY s.volume_id
            ORDER BY confirmed_issue_count DESC, s.confirmed_at DESC
        """, (series_name.strip(), series_name.strip())).fetchall()
    results = [dict(row) for row in rows]
    if publisher:
        wanted = normalize_series(publisher)
        results = [row for row in results if not row["publisher"] or normalize_series(row["publisher"]) == wanted]
    return results


def get_issue(issue_id: Any) -> dict[str, Any] | None:
    identifier = _id(issue_id)
    if not identifier:
        return None
    with _LOCK, _connect() as connection:
        row = connection.execute("""
            SELECT i.*,s.series_name,s.publisher,s.series_start_year
            FROM comicvine_issues i JOIN comicvine_series s USING(volume_id)
            WHERE i.issue_id=?
        """, (identifier,)).fetchone()
    return dict(row) if row else None


def update_series_start_year(volume_id: Any, series_start_year: Any) -> None:
    """Enrich a confirmed volume association with ComicVine's canonical start year."""
    volume = _id(volume_id)
    year = str(series_start_year or "").strip()
    if not volume or not re.fullmatch(r"(?:19|20)\\d{2}", year):
        return
    with _LOCK, _connect() as connection:
        connection.execute(
            "UPDATE comicvine_series SET series_start_year=? WHERE volume_id=?",
            (year, volume),
        )
