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
JOB_RETENTION_DAYS = 30
MAX_FINISHED_JOBS = 1
MAX_EVENTS_PER_JOB = 2000
MAX_EVENTS_PER_RESPONSE = 200


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobStore:
    """Persistent job database, isolated from the disposable metadata cache."""

    @staticmethod
    def _append_event(connection: sqlite3.Connection, job_id: str, event_type: str,
                      payload: Mapping[str, Any], created_at: str) -> int:
        cursor = connection.execute(
            "INSERT INTO job_events(job_id,event_type,payload_json,created_at) VALUES(?,?,?,?)",
            (job_id, event_type, json.dumps(payload, ensure_ascii=False, separators=(",", ":")), created_at),
        )
        event_count = connection.execute(
            "SELECT COUNT(*) AS count FROM job_events WHERE job_id=?", (job_id,)
        ).fetchone()["count"]
        if event_count > MAX_EVENTS_PER_JOB:
            connection.execute(
                """DELETE FROM job_events WHERE job_id=? AND id NOT IN (
                       SELECT id FROM job_events WHERE job_id=? ORDER BY id DESC LIMIT ?
                   )""",
                (job_id, job_id, MAX_EVENTS_PER_JOB),
            )
        return int(cursor.lastrowid)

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
            normalized.append((path, json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")), item.get("file_fingerprint")))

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
                    """INSERT INTO job_items(
                           job_id,position,path,snapshot_json,file_fingerprint,created_at,updated_at
                       ) VALUES(?,?,?,?,?,?,?)""",
                    [(job_id, index, path, snapshot, fingerprint, now, now)
                     for index, (path, snapshot, fingerprint) in enumerate(normalized)],
                )
                self._append_event(connection, job_id, "job_queued",
                                   {"total_items": len(normalized)}, now)
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return job_id

    def recover_interrupted_jobs(self) -> int:
        """Mark in-flight items for review instead of blindly replaying writes."""
        now = _now()
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute(
                "SELECT id, job_id FROM job_items WHERE status='running'"
            ).fetchall()
            for item in rows:
                connection.execute(
                    """UPDATE job_items SET status='failed', error=?, updated_at=?,
                       finished_at=? WHERE id=?""",
                    ("Processing was interrupted by an application shutdown. Review before retrying.",
                     now, now, item["id"]),
                )
                self._append_event(connection, item["job_id"], "item_interrupted",
                                   {"item_id": item["id"], "recovery_required": True}, now)
            connection.execute(
                """UPDATE jobs SET status='queued', updated_at=?,
                   completed_items=(
                       SELECT COUNT(*) FROM job_items
                       WHERE job_items.job_id=jobs.id
                         AND job_items.status IN ('saved','unchanged','unmatched','skipped')
                   ),
                   failed_items=(
                       SELECT COUNT(*) FROM job_items
                       WHERE job_items.job_id=jobs.id AND job_items.status='failed'
                   ),
                   error='Recovered after application restart; interrupted item(s) require review.'
                   WHERE status='running'""",
                (now,),
            )
            connection.commit()
        return len(rows)

    def claim_next_job(self) -> str | None:
        now = _now()
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT id FROM jobs WHERE status='queued' ORDER BY created_at, id LIMIT 1"
            ).fetchone()
            if row is None:
                connection.commit()
                return None
            job_id = row["id"]
            connection.execute(
                """UPDATE jobs SET status='running', started_at=COALESCE(started_at, ?),
                   updated_at=?, error=NULL WHERE id=? AND status='queued'""",
                (now, now, job_id),
            )
            self._append_event(connection, job_id, "job_started", {}, now)
            connection.commit()
        return job_id

    def claim_next_item(self, job_id: str) -> dict[str, Any] | None:
        now = _now()
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """SELECT id, path, snapshot_json, file_fingerprint FROM job_items
                   WHERE job_id=? AND status='pending' ORDER BY position LIMIT 1""",
                (job_id,),
            ).fetchone()
            if row is None:
                connection.commit()
                return None
            connection.execute(
                "UPDATE job_items SET status='running', started_at=?, updated_at=?, error=NULL WHERE id=?",
                (now, now, row["id"]),
            )
            self._append_event(connection, job_id, "item_started",
                               {"item_id": row["id"], "path": row["path"]}, now)
            connection.commit()
        return {"id": row["id"], "job_id": job_id, "path": row["path"],
                "snapshot": json.loads(row["snapshot_json"]),
                "file_fingerprint": row["file_fingerprint"]}

    def complete_item(
        self, item_id: int, *, status: str, result: Mapping[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        if status not in {"saved", "unchanged", "unmatched", "failed", "skipped"}:
            raise ValueError("Unsupported completed item status")
        now = _now()
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT job_id FROM job_items WHERE id=? AND status='running'", (item_id,)
            ).fetchone()
            if row is None:
                raise ValueError("Job item is not currently running")
            connection.execute(
                """UPDATE job_items SET status=?, result_json=?, error=?,
                   updated_at=?, finished_at=? WHERE id=?""",
                (status, json.dumps(result, ensure_ascii=False) if result is not None else None,
                 error, now, now, item_id),
            )
            connection.execute(
                """UPDATE jobs SET completed_items=(
                       SELECT COUNT(*) FROM job_items WHERE job_id=?
                       AND status IN ('saved','unchanged','unmatched','skipped')
                   ), failed_items=(
                       SELECT COUNT(*) FROM job_items WHERE job_id=? AND status='failed'
                   ), updated_at=? WHERE id=?""",
                (row["job_id"], row["job_id"], now, row["job_id"]),
            )
            self._append_event(connection, row["job_id"], "item_completed",
                               {"item_id": item_id, "status": status, "error": error}, now)
            connection.commit()

    def finish_job(self, job_id: str) -> str:
        now = _now()
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            counts = connection.execute(
                """SELECT
                    SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) AS pending,
                    SUM(CASE WHEN status='running' THEN 1 ELSE 0 END) AS running,
                    SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) AS failed
                   FROM job_items WHERE job_id=?""",
                (job_id,),
            ).fetchone()
            if counts["pending"] or counts["running"]:
                connection.commit()
                return "running"
            status = "completed_with_errors" if counts["failed"] else "completed"
            connection.execute(
                "UPDATE jobs SET status=?, updated_at=?, finished_at=? WHERE id=?",
                (status, now, now, job_id),
            )
            self._append_event(connection, job_id, "job_completed", {"status": status}, now)
            connection.commit()
        return status

    def retry_failed_item(
        self, job_id: str, item_id: int, *,
        snapshot: Mapping[str, Any], file_fingerprint: str,
    ) -> None:
        """Explicitly requeue one failed item using freshly inspected file state."""
        now = _now()
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            job = connection.execute(
                "SELECT status FROM jobs WHERE id=?", (job_id,)
            ).fetchone()
            if job is None:
                raise ValueError("Background job was not found")
            if job["status"] not in {"completed", "completed_with_errors", "failed"}:
                raise ValueError("Only a finished job can have a failed item retried")
            item = connection.execute(
                "SELECT status FROM job_items WHERE id=? AND job_id=?",
                (item_id, job_id),
            ).fetchone()
            if item is None:
                raise ValueError("Job item was not found")
            if item["status"] != "failed":
                raise ValueError("Only failed items can be retried")
            connection.execute(
                """UPDATE job_items SET status='pending', snapshot_json=?,
                   file_fingerprint=?, result_json=NULL, error=NULL,
                   started_at=NULL, finished_at=NULL, updated_at=? WHERE id=?""",
                (json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")),
                 file_fingerprint, now, item_id),
            )
            connection.execute(
                """UPDATE jobs SET status='queued', finished_at=NULL, error=NULL,
                   completed_items=(SELECT COUNT(*) FROM job_items WHERE job_id=?
                     AND status IN ('saved','unchanged','unmatched','skipped')),
                   failed_items=(SELECT COUNT(*) FROM job_items WHERE job_id=?
                     AND status='failed'), updated_at=? WHERE id=?""",
                (job_id, job_id, now, job_id),
            )
            self._append_event(connection, job_id, "item_retry_queued",
                               {"item_id": item_id, "refreshed_baseline": True}, now)
            connection.commit()

    def list_jobs(self, *, limit: int = 50) -> list[dict[str, Any]]:
        """Return recent durable jobs for reconnecting clients."""
        bounded_limit = max(1, min(int(limit), 100))
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """SELECT jobs.*,
                          (SELECT COUNT(*) FROM job_items WHERE job_id=jobs.id AND status='saved') AS saved_items,
                          (SELECT COUNT(*) FROM job_items WHERE job_id=jobs.id AND status='unchanged') AS unchanged_items,
                          (SELECT COUNT(*) FROM job_items WHERE job_id=jobs.id AND status='unmatched') AS unmatched_items,
                          (SELECT COUNT(*) FROM job_items WHERE job_id=jobs.id AND status='failed') AS failed_item_count,
                          (SELECT COUNT(*) FROM job_items WHERE job_id=jobs.id AND status='skipped') AS skipped_items,
                          (SELECT COUNT(*) FROM job_items WHERE job_id=jobs.id AND status='pending') AS pending_items,
                          (SELECT COUNT(*) FROM job_items WHERE job_id=jobs.id AND status='running') AS running_items
                   FROM jobs
                   WHERE status IN ('queued','running','cancel_requested')
                      OR jobs.id IN (
                          SELECT id FROM jobs
                          WHERE status IN ('completed','completed_with_errors','failed','cancelled')
                          ORDER BY COALESCE(finished_at, updated_at) DESC, id DESC
                          LIMIT ?
                      )
                   ORDER BY created_at DESC, id DESC LIMIT ?""",
                (MAX_FINISHED_JOBS, bounded_limit),
            ).fetchall()
        jobs = []
        for row in rows:
            job = dict(row)
            job["options"] = json.loads(job.pop("options_json"))
            jobs.append(job)
        return jobs

    @staticmethod
    def _decode_job(row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        result = dict(row)
        result["options"] = json.loads(result.pop("options_json"))
        return result

    @staticmethod
    def _decode_items(rows: Iterable[sqlite3.Row]) -> list[dict[str, Any]]:
        items = []
        for row in rows:
            item = dict(row)
            item["snapshot"] = json.loads(item.pop("snapshot_json"))
            raw_result = item.pop("result_json")
            item["result"] = json.loads(raw_result) if raw_result else None
            items.append(item)
        return items

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        return self._decode_job(row)

    def get_latest_finished_job_snapshot(self) -> dict[str, Any] | None:
        """Read the single newest retained finished job and its items atomically."""
        terminal = ("completed", "completed_with_errors", "failed", "cancelled")
        placeholders = ",".join("?" for _ in terminal)
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN")
            job = self._decode_job(connection.execute(
                f"""SELECT * FROM jobs
                    WHERE status IN ({placeholders})
                    ORDER BY COALESCE(finished_at, updated_at) DESC, id DESC
                    LIMIT 1""",
                terminal,
            ).fetchone())
            if job is None:
                connection.commit()
                return None
            items = self._decode_items(connection.execute(
                "SELECT * FROM job_items WHERE job_id=? ORDER BY position",
                (job["id"],),
            ).fetchall())
            last_event_id = connection.execute(
                "SELECT COALESCE(MAX(id), 0) AS id FROM job_events WHERE job_id=?",
                (job["id"],),
            ).fetchone()["id"]
            connection.commit()
        return {"job": job, "items": items, "last_event_id": int(last_event_id)}

    def get_job_snapshot(self, job_id: str) -> dict[str, Any] | None:
        """Read job, its full item snapshot, and event cursor from one SQLite snapshot."""
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN")
            job = self._decode_job(connection.execute(
                "SELECT * FROM jobs WHERE id=?", (job_id,)
            ).fetchone())
            if job is None:
                connection.rollback()
                return None
            items = self._decode_items(connection.execute(
                "SELECT * FROM job_items WHERE job_id=? ORDER BY position", (job_id,)
            ).fetchall())
            last_event_id = connection.execute(
                "SELECT COALESCE(MAX(id), 0) AS id FROM job_events WHERE job_id=?", (job_id,)
            ).fetchone()["id"]
            connection.commit()
        return {"job": job, "items": items, "last_event_id": int(last_event_id)}

    def list_items(self, job_id: str) -> list[dict[str, Any]]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM job_items WHERE job_id=? ORDER BY position", (job_id,)
            ).fetchall()
        return self._decode_items(rows)

    def list_items_by_ids(self, job_id: str, item_ids: Iterable[int]) -> list[dict[str, Any]]:
        ids = list(dict.fromkeys(int(item_id) for item_id in item_ids))
        if not ids:
            return []
        placeholders = ",".join("?" for _ in ids)
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM job_items WHERE job_id=? AND id IN ({placeholders}) ORDER BY position",
                (job_id, *ids),
            ).fetchall()
        return self._decode_items(rows)

    def append_item_activity(self, job_id: str, item_id: int, path: str, message: str) -> None:
        """Persist one live processor message without waiting for item completion."""
        now = _now()
        payload = {"item_id": item_id, "path": path, "message": str(message)[:2000]}
        with self._lock, self._connect() as connection:
            self._append_event(connection, job_id, "item_activity", payload, now)
            connection.commit()

    def list_events(self, job_id: str, *, after_id: int = 0) -> list[dict[str, Any]]:
        """Return retained events for internal callers and diagnostics."""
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

    def list_events_page(self, job_id: str, *, after_id: int = 0,
                         limit: int = MAX_EVENTS_PER_RESPONSE) -> dict[str, Any]:
        bounded_limit = max(1, min(int(limit), MAX_EVENTS_PER_RESPONSE))
        with self._lock, self._connect() as connection:
            bounds = connection.execute(
                "SELECT COALESCE(MIN(id), 0) AS oldest, COALESCE(MAX(id), 0) AS latest "
                "FROM job_events WHERE job_id=?", (job_id,)
            ).fetchone()
            oldest, latest = int(bounds["oldest"]), int(bounds["latest"])
            initial_event_retained = connection.execute(
                "SELECT 1 FROM job_events WHERE job_id=? AND event_type='job_queued' LIMIT 1",
                (job_id,),
            ).fetchone() is not None
            reset_required = bool(not initial_event_retained and oldest and after_id < oldest)
            if reset_required:
                rows = []
            else:
                rows = connection.execute(
                    "SELECT * FROM job_events WHERE job_id=? AND id>? ORDER BY id LIMIT ?",
                    (job_id, after_id, bounded_limit + 1),
                ).fetchall()
        has_more = len(rows) > bounded_limit
        rows = rows[:bounded_limit]
        events = []
        for row in rows:
            event = dict(row)
            event["payload"] = json.loads(event.pop("payload_json"))
            events.append(event)
        next_after_id = int(events[-1]["id"]) if events else after_id
        return {
            "events": events,
            "has_more": has_more,
            "next_after_id": next_after_id,
            "latest_event_id": latest,
            "reset_required": reset_required,
        }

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
            age_cursor = connection.execute(
                f"""DELETE FROM jobs
                    WHERE status IN ({placeholders})
                      AND finished_at IS NOT NULL
                      AND finished_at < ?""",
                (*terminal, cutoff),
            )
            age_deleted = age_cursor.rowcount
            cap_cursor = connection.execute(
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
            cap_deleted = cap_cursor.rowcount
            event_cursor = connection.execute(
                """DELETE FROM job_events
                   WHERE id NOT IN (
                       SELECT id FROM job_events AS recent
                       WHERE recent.job_id = job_events.job_id
                       ORDER BY recent.id DESC
                       LIMIT ?
                   )""",
                (MAX_EVENTS_PER_JOB,),
            )
            events_deleted = event_cursor.rowcount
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
