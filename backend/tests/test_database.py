import sqlite3
from pathlib import Path

from archive_manager.services.database import connect_database


def test_shared_connection_applies_only_common_sqlite_options(tmp_path: Path):
    database_path = tmp_path / "shared.sqlite3"

    connection = connect_database(database_path)
    try:
        assert connection.row_factory is sqlite3.Row
        assert connection.execute("PRAGMA busy_timeout").fetchone()[0] == 30000
        assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "delete"
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 0
        assert connection.execute("PRAGMA synchronous").fetchone()[0] == 2
    finally:
        connection.close()


def test_shared_connection_accepts_path_objects_and_creates_database(tmp_path: Path):
    database_path = tmp_path / "nested" / "database.sqlite3"

    connection = connect_database(database_path)
    try:
        connection.execute("CREATE TABLE sample (value TEXT NOT NULL)")
        connection.execute("INSERT INTO sample(value) VALUES('preserved')")
        assert connection.execute("SELECT value FROM sample").fetchone()["value"] == "preserved"
    finally:
        connection.close()

    assert database_path.is_file()
