from contextlib import closing
import sqlite3
from pathlib import Path

from archive_manager.services.app_settings import AppSettingsStore
from archive_manager.services.cache_store import CacheStore
from archive_manager.services.database import connect_database
from archive_manager.services.discovery_store import DiscoveryStore
from archive_manager.services.job_store import JobStore


def test_shared_connection_applies_only_common_sqlite_options(tmp_path: Path):
    database_path = tmp_path / "shared.sqlite3"

    with closing(connect_database(database_path)) as connection:
        assert connection.row_factory is sqlite3.Row
        assert connection.execute("PRAGMA busy_timeout").fetchone()[0] == 30000
        assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "delete"
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 0
        assert connection.execute("PRAGMA synchronous").fetchone()[0] == 2


def test_shared_connection_accepts_path_objects(tmp_path: Path):
    database_path = tmp_path / "database.sqlite3"

    with closing(connect_database(database_path)) as connection:
        connection.execute("CREATE TABLE sample (value TEXT NOT NULL)")
        connection.execute("INSERT INTO sample(value) VALUES('preserved')")
        assert connection.execute("SELECT value FROM sample").fetchone()["value"] == "preserved"

    assert database_path.is_file()


def test_each_store_retains_its_database_specific_connection_pragmas(tmp_path: Path):
    cache = CacheStore(tmp_path)
    discovery = DiscoveryStore(tmp_path)
    jobs = JobStore(tmp_path)
    AppSettingsStore(tmp_path)

    with closing(cache._connect()) as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        # CacheStore currently requests INCREMENTAL after enabling WAL, which
        # leaves SQLite's effective setting at NONE on a fresh database.
        assert connection.execute("PRAGMA auto_vacuum").fetchone()[0] == 0
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 0

    with closing(discovery._connect()) as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert connection.execute("PRAGMA synchronous").fetchone()[0] == 2

    with closing(jobs._connect()) as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert connection.execute("PRAGMA synchronous").fetchone()[0] == 2

def test_application_database_uses_shared_defaults_and_keeps_wal_owner_specific(tmp_path: Path):
    store = AppSettingsStore(tmp_path)

    with closing(store._connect()) as connection:
        assert connection.row_factory is sqlite3.Row
        assert connection.execute("PRAGMA busy_timeout").fetchone()[0] == 30000
        assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 0
