from pathlib import Path

import asyncio

import pytest

from archive_manager.services.job_store import JobStore
from archive_manager.services.job_worker import JobWorker
from archive_manager.services.storage_paths import StoragePaths


def test_job_database_is_separate_from_cache_and_persistent(tmp_path: Path):
    paths = StoragePaths(tmp_path)
    store = JobStore(tmp_path)

    assert store.db_path == paths.jobs_database
    assert store.db_path != paths.cache_database
    assert store.db_path.exists()
    assert store.schema_version() == 1


def test_job_creation_persists_job_items_snapshots_and_event(tmp_path: Path):
    store = JobStore(tmp_path)
    job_id = store.create_job(
        [
            {"path": "/comics/one.cbz", "snapshot": {"series": "Example", "year": 2024}},
            {"path": "/comics/two.cbz"},
        ],
        options={"dry_run": True},
    )

    reopened = JobStore(tmp_path)
    job = reopened.get_job(job_id)
    items = reopened.list_items(job_id)
    events = reopened.list_events(job_id)

    assert job is not None
    assert job["status"] == "queued"
    assert job["total_items"] == 2
    assert job["options"] == {"dry_run": True}
    assert items[0]["snapshot"] == {"series": "Example", "year": 2024}
    assert items[1]["snapshot"] == {}
    assert [event["event_type"] for event in events] == ["job_queued"]


def test_job_creation_rejects_duplicate_or_empty_paths(tmp_path: Path):
    store = JobStore(tmp_path)
    with pytest.raises(ValueError, match="Duplicate"):
        store.create_job([{"path": "/same.cbz"}, {"path": "/same.cbz"}])
    with pytest.raises(ValueError, match="must have a path"):
        store.create_job([{"path": "  "}])


def test_job_schema_migration_is_idempotent(tmp_path: Path):
    JobStore(tmp_path)
    JobStore(tmp_path)
    store = JobStore(tmp_path)
    assert store.schema_version() == 1
    assert store.get_job("not-a-job") is None


def test_worker_lifecycle_starts_and_stops_cleanly():
    async def exercise():
        worker = JobWorker()
        assert not worker.running
        await worker.start()
        assert worker.running
        await worker.stop()
        assert not worker.running
        await worker.stop()

    asyncio.run(exercise())



def test_cleanup_removes_old_finished_jobs_and_cascades_items(tmp_path: Path):
    from datetime import datetime, timedelta, timezone

    store = JobStore(tmp_path)
    old_id = store.create_job([{"path": "/old.cbz"}])
    active_id = store.create_job([{"path": "/active.cbz"}])
    now = datetime.now(timezone.utc)
    old = (now - timedelta(days=91)).isoformat()

    with store._connect() as connection:
        connection.execute(
            "UPDATE jobs SET status='completed', finished_at=?, updated_at=? WHERE id=?",
            (old, old, old_id),
        )
        connection.execute(
            "UPDATE jobs SET status='running', started_at=? WHERE id=?",
            (now.isoformat(), active_id),
        )

    result = store.cleanup(now=now)
    assert result["deleted_jobs"] == 1
    assert store.get_job(old_id) is None
    assert store.list_items(old_id) == []
    assert store.get_job(active_id)["status"] == "running"


def test_cleanup_caps_finished_jobs_and_per_job_events(tmp_path: Path):
    from datetime import datetime, timezone
    from archive_manager.services.job_store import MAX_EVENTS_PER_JOB, MAX_FINISHED_JOBS

    store = JobStore(tmp_path)
    now = datetime.now(timezone.utc).isoformat()
    job_ids = [store.create_job([]) for _ in range(MAX_FINISHED_JOBS + 2)]
    with store._connect() as connection:
        from datetime import timedelta
        base_time = datetime.now(timezone.utc)
        connection.executemany(
            "UPDATE jobs SET status='completed', finished_at=?, updated_at=? WHERE id=?",
            [
                ((base_time + timedelta(seconds=index)).isoformat(),
                 (base_time + timedelta(seconds=index)).isoformat(), job_id)
                for index, job_id in enumerate(job_ids)
            ],
        )
        connection.executemany(
            "INSERT INTO job_events(job_id,event_type,payload_json,created_at) VALUES(?,?,?,?)",
            [(job_ids[-1], "progress", "{}", now) for _ in range(MAX_EVENTS_PER_JOB + 5)],
        )

    result = store.cleanup()
    remaining = sum(store.get_job(job_id) is not None for job_id in job_ids)
    assert remaining == MAX_FINISHED_JOBS
    assert result["deleted_jobs"] == 2
    assert len(store.list_events(job_ids[-1])) == MAX_EVENTS_PER_JOB
