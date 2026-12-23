"""Durable SQLite storage for background jobs and their item history."""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from .storage_paths import StoragePaths

JOB_SCHEMA_VERSION = 1

# Keep recent finished runs for review without allowing history to grow forever.
JOB_RETENTION_DAYS = 90
MAX_FINISHED_JOBS = 100
MAX_EVENTS_PER_JOB = 2000


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobStore:
    """Persistent job database, isolated from the disposable metadata cache."""

    def __init__(self, data_dir: Path | str | None = None):
        self.storage = StoragePaths(data_dir)
        self.storage.ensure_directories()
        self.db_path = self.storage.jobs_database
        self._lock = threading.RLock()
        self._migrate()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=30000")
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=FULL")
        return connection

    def _migrate(self) -> None:
        migrations = [
            """
            CREATE TABLE jobs (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL CHECK(status IN
                    ('queued','running','completed','completed_with_errors','failed','cancel_requested','cancelled')),
                source TEXT NOT NULL CHECK(source IN ('selected_files','folder')),
                options_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                started_at TEXT,
                finished_at TEXT,
                total_items INTEGER NOT NULL DEFAULT 0 CHECK(total_items >= 0),
                completed_items INTEGER NOT NULL DEFAULT 0 CHECK(completed_items >= 0),
                failed_items INTEGER NOT NULL DEFAULT 0 CHECK(failed_items >= 0),
                error TEXT
            )
            """,
            """
            CREATE TABLE job_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
                position INTEGER NOT NULL,
                path TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN
                    ('pending','running','saved','unchanged','unmatched','failed','skipped')),
                snapshot_json TEXT NOT NULL DEFAULT '{}',
                result_json TEXT,
                file_fingerprint TEXT,
                error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                started_at TEXT,
                finished_at TEXT,
                UNIQUE(job_id, path),
                UNIQUE(job_id, position)
            )
            """,
            """
            CREATE TABLE job_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX idx_jobs_status_created ON jobs(status, created_at)",
            "CREATE INDEX idx_job_items_job_status ON job_items(job_id, status, position)",
            "CREATE INDEX idx_job_events_job_id ON job_events(job_id, id)",
        ]
        with self._lock, self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )
            """)
            current = connection.execute(
                "SELECT COALESCE(MAX(version), 0) AS version FROM schema_migrations"
            ).fetchone()["version"]
            if current > JOB_SCHEMA_VERSION:
                raise RuntimeError(
                    f"Job database schema {current} is newer than supported schema {JOB_SCHEMA_VERSION}"
                )
            if current < 1:
                connection.execute("BEGIN IMMEDIATE")
                try:
                    for statement in migrations:
                        connection.execute(statement)
                    connection.execute(
                        "INSERT INTO schema_migrations(version, applied_at) VALUES(?, ?)",
                        (1, _now()),
                    )
                    connection.commit()
                except Exception:
                    connection.rollback()
                    raise

    def create_job(
        self,
        items: Iterable[Mapping[str, Any]],
        *,
        source: str = "selected_files",
        options: Mapping[str, Any] | None = None,
    ) -> str:
        if source not in {"selected_files", "folder"}:
            raise ValueError("Unsupported job source")
        normalized = []
        seen_paths = set()
        for item in items:
            path = str(item.get("path", "")).strip()
            if not path:
                raise ValueError("Every job item must have a path")
            if path in seen_paths:
                raise ValueError(f"Duplicate job item path: {path}")
            seen_paths.add(path)
            snapshot = item.get("snapshot", {})
            if not isinstance(snapshot, Mapping):
                raise ValueError("Job item snapshot must be an object")
            normalized.append((path, json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"))))

        job_id = str(uuid.uuid4())
        now = _now()
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute(
                    """INSERT INTO jobs(id,status,source,options_json,created_at,updated_at,total_items)
                       VALUES(?,?,?,?,?,?,?)""",
                    (job_id, "queued", source,
                     json.dumps(options or {}, ensure_ascii=False, separators=(",", ":")),
                     now, now, len(normalized)),
                )
                connection.executemany(
                    """INSERT INTO job_items(job_id,position,path,snapshot_json,created_at,updated_at)
                       VALUES(?,?,?,?,?,?)""",
                    [(job_id, index, path, snapshot, now, now)
                     for index, (path, snapshot) in enumerate(normalized)],
                )
                connection.execute(
                    "INSERT INTO job_events(job_id,event_type,payload_json,created_at) VALUES(?,?,?,?)",
                    (job_id, "job_queued",
                     json.dumps({"total_items": len(normalized)}, separators=(",", ":")), now),
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return job_id

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["options"] = json.loads(result.pop("options_json"))
        return result

    def list_items(self, job_id: str) -> list[dict[str, Any]]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM job_items WHERE job_id=? ORDER BY position", (job_id,)
            ).fetchall()
        items = []
        for row in rows:
            item = dict(row)
            item["snapshot"] = json.loads(item.pop("snapshot_json"))
            item["result"] = json.loads(item.pop("result_json")) if item["result_json"] else None
            item.pop("result_json")
            items.append(item)
        return items

    def list_events(self, job_id: str, *, after_id: int = 0) -> list[dict[str, Any]]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM job_events WHERE job_id=? AND id>? ORDER BY id",
                (job_id, after_id),
            ).fetchall()
        events = []
        for row in rows:
            event = dict(row)
            event["payload"] = json.loads(event.pop("payload_json"))
            events.append(event)
        return events

    def cleanup(self, *, now: datetime | None = None) -> dict[str, int]:
        """Prune old job history and cap event logs without touching active jobs.

        Finished job records, items, and events are deleted together through
        ON DELETE CASCADE. The newest MAX_FINISHED_JOBS terminal jobs are kept,
        subject to the age limit. Active and queued jobs are never candidates.
        """
        current_time = now or datetime.now(timezone.utc)
        cutoff = (current_time - timedelta(days=JOB_RETENTION_DAYS)).isoformat()
        terminal = ("completed", "completed_with_errors", "failed", "cancelled")
        placeholders = ",".join("?" for _ in terminal)
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            before_jobs = connection.total_changes
            connection.execute(
                f"""DELETE FROM jobs
                    WHERE status IN ({placeholders})
                      AND finished_at IS NOT NULL
                      AND finished_at < ?""",
                (*terminal, cutoff),
            )
            age_deleted = connection.total_changes - before_jobs
            connection.execute(
                f"""DELETE FROM jobs
                    WHERE status IN ({placeholders})
                      AND id NOT IN (
                          SELECT id FROM jobs
                          WHERE status IN ({placeholders})
                          ORDER BY COALESCE(finished_at, updated_at) DESC, id DESC
                          LIMIT ?
                      )""",
                (*terminal, *terminal, MAX_FINISHED_JOBS),
            )
            cap_deleted = connection.total_changes - before_jobs - age_deleted
            before_events = connection.total_changes
            connection.execute(
                """DELETE FROM job_events
                   WHERE id NOT IN (
                       SELECT id FROM job_events AS recent
                       WHERE recent.job_id = job_events.job_id
                       ORDER BY recent.id DESC
                       LIMIT ?
                   )""",
                (MAX_EVENTS_PER_JOB,),
            )
            events_deleted = connection.total_changes - before_events
            connection.commit()
            deleted_jobs = age_deleted + cap_deleted
            if deleted_jobs or events_deleted:
                connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                connection.execute("VACUUM")
        return {
            "deleted_jobs": deleted_jobs,
            "deleted_events": events_deleted,
        }

    def schema_version(self) -> int:
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT MAX(version) AS version FROM schema_migrations").fetchone()
        return int(row["version"] or 0)
