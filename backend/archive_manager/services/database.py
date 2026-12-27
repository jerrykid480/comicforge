"""Shared low-level SQLite connection defaults for backend stores.

Database owners remain responsible for their paths, schema initialization,
database-specific PRAGMAs, locks, and transaction boundaries.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path


def connect_database(database_path: Path | str) -> sqlite3.Connection:
    """Open a SQLite connection with the defaults shared by backend stores."""
    connection = sqlite3.connect(database_path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout=30000")
    return connection
