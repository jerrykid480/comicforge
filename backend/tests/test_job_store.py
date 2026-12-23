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
