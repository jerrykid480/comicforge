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
    recent_id = store.create_job([{"path": "/recent.cbz"}])
    now = datetime.now(timezone.utc)
    old = (now - timedelta(days=31)).isoformat()
    recent = (now - timedelta(days=29)).isoformat()

    with store._connect() as connection:
        connection.execute(
            "UPDATE jobs SET status='completed', finished_at=?, updated_at=? WHERE id=?",
            (old, old, old_id),
        )
        connection.execute(
            "UPDATE jobs SET status='running', started_at=? WHERE id=?",
            (now.isoformat(), active_id),
        )
        connection.execute(
            "UPDATE jobs SET status='completed', finished_at=?, updated_at=? WHERE id=?",
            (recent, recent, recent_id),
        )

    result = store.cleanup(now=now)
    assert result["deleted_jobs"] == 1
    assert store.get_job(old_id) is None
    assert store.list_items(old_id) == []
    assert store.get_job(active_id)["status"] == "running"
    assert store.get_job(recent_id)["status"] == "completed"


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


def test_job_claim_complete_and_finish_lifecycle(tmp_path: Path):
    store = JobStore(tmp_path)
    job_id = store.create_job([{"path": "/one.cbz"}, {"path": "/two.cbz"}])

    assert store.claim_next_job() == job_id
    first = store.claim_next_item(job_id)
    assert first is not None and first["path"] == "/one.cbz"
    store.complete_item(first["id"], status="saved", result={"path": "/one.cbz"})
    second = store.claim_next_item(job_id)
    assert second is not None and second["path"] == "/two.cbz"
    store.complete_item(second["id"], status="unmatched")
    assert store.finish_job(job_id) == "completed"
    job = store.get_job(job_id)
    assert job["status"] == "completed"
    assert job["completed_items"] == 2
    assert job["failed_items"] == 0
    assert [event["event_type"] for event in store.list_events(job_id)][-1] == "job_completed"


def test_restart_marks_inflight_item_for_review_and_requeues_job(tmp_path: Path):
    store = JobStore(tmp_path)
    job_id = store.create_job([{"path": "/inflight.cbz"}, {"path": "/pending.cbz"}])
    assert store.claim_next_job() == job_id
    item = store.claim_next_item(job_id)
    assert item is not None

    assert store.recover_interrupted_jobs() == 1
    job = store.get_job(job_id)
    items = store.list_items(job_id)
    assert job["status"] == "queued"
    assert items[0]["status"] == "failed"
    assert "interrupted" in items[0]["error"].lower()
    assert items[1]["status"] == "pending"
    assert store.claim_next_job() == job_id
    next_item = store.claim_next_item(job_id)
    assert next_item is not None and next_item["path"] == "/pending.cbz"


def test_worker_processes_items_one_at_a_time(tmp_path: Path):
    async def exercise():
        store = JobStore(tmp_path)
        job_id = store.create_job([{"path": "/one.cbz"}, {"path": "/two.cbz"}])
        active = 0
        maximum_active = 0

        async def processor(job, item):
            nonlocal active, maximum_active
            active += 1
            maximum_active = max(maximum_active, active)
            await asyncio.sleep(0.01)
            active -= 1
            return {"status": "unchanged", "result": {"path": item["path"]}}

        worker = JobWorker(store, processor)
        await worker.start()
        worker.notify()
        for _ in range(100):
            job = store.get_job(job_id)
            if job and job["status"] == "completed":
                break
            await asyncio.sleep(0.01)
        await worker.stop()

        assert store.get_job(job_id)["status"] == "completed"
        assert maximum_active == 1
        assert [item["status"] for item in store.list_items(job_id)] == ["unchanged", "unchanged"]

    asyncio.run(exercise())


def test_job_item_persists_submission_fingerprint(tmp_path: Path):
    store = JobStore(tmp_path)
    job_id = store.create_job([{
        "path": "/fingerprinted.cbz",
        "snapshot": {"startingMetadata": {"series": "Example"}},
        "file_fingerprint": "1234:5678",
    }])
    assert store.claim_next_job() == job_id
    item = store.claim_next_item(job_id)
    assert item is not None
    assert item["file_fingerprint"] == "1234:5678"


def test_worker_records_processor_failures_and_continues(tmp_path: Path):
    async def exercise():
        store = JobStore(tmp_path)
        job_id = store.create_job([{"path": "/bad.cbz"}, {"path": "/good.cbz"}])

        def processor(job, item):
            if item["path"] == "/bad.cbz":
                raise RuntimeError("simulated processing failure")
            return {"status": "saved", "result": {"path": item["path"]}}

        worker = JobWorker(store, processor)
        await worker.start()
        for _ in range(100):
            if store.get_job(job_id)["status"] == "completed_with_errors":
                break
            await asyncio.sleep(0.01)
        await worker.stop()

        job = store.get_job(job_id)
        items = store.list_items(job_id)
        assert job["status"] == "completed_with_errors"
        assert items[0]["status"] == "failed"
        assert "simulated processing failure" in items[0]["error"]
        assert items[1]["status"] == "saved"

    asyncio.run(exercise())


def test_list_jobs_returns_active_jobs_and_only_the_most_recent_finished_job(tmp_path: Path):
    from datetime import datetime, timedelta, timezone

    store = JobStore(tmp_path)
    older = store.create_job([{"path": "/older.cbz"}], options={"dry_run": True})
    newest = store.create_job([{"path": "/newest.cbz"}], options={"dry_run": False})
    active = store.create_job([{"path": "/active.cbz"}])
    now = datetime.now(timezone.utc)
    with store._connect() as connection:
        connection.execute(
            "UPDATE jobs SET status='completed', finished_at=?, updated_at=? WHERE id=?",
            ((now - timedelta(seconds=1)).isoformat(), (now - timedelta(seconds=1)).isoformat(), older),
        )
        connection.execute(
            "UPDATE jobs SET status='completed_with_errors', finished_at=?, updated_at=? WHERE id=?",
            (now.isoformat(), now.isoformat(), newest),
        )
        connection.execute(
            "UPDATE jobs SET status='running', started_at=? WHERE id=?",
            (now.isoformat(), active),
        )

    jobs = store.list_jobs(limit=100)
    assert {job["id"] for job in jobs} == {newest, active}
    assert all(isinstance(job["options"], dict) for job in jobs)


def test_live_item_activity_is_persisted_as_ordered_job_events(tmp_path: Path):
    store = JobStore(tmp_path)
    job_id = store.create_job([{"path": "/live.cbz"}])
    assert store.claim_next_job() == job_id
    item = store.claim_next_item(job_id)
    assert item is not None

    store.append_item_activity(job_id, item["id"], item["path"], "Searching ComicVine.")
    store.append_item_activity(job_id, item["id"], item["path"], "Loading issue details.")

    events = store.list_events(job_id)
    activity = [event for event in events if event["event_type"] == "item_activity"]
    assert [event["payload"]["message"] for event in activity] == [
        "Searching ComicVine.",
        "Loading issue details.",
    ]
    assert all(event["payload"]["item_id"] == item["id"] for event in activity)


def test_worker_persists_live_progress_callback(tmp_path: Path):
    async def exercise():
        store = JobStore(tmp_path)
        job_id = store.create_job([{"path": "/one.cbz"}])

        def processor(job, item, progress_callback=None):
            assert progress_callback is not None
            progress_callback("Searching series.")
            progress_callback("Comparing issue evidence.")
            return {"status": "unchanged", "result": {"activity": ["done"]}}

        worker = JobWorker(store, processor)
        await worker.start()
        for _ in range(100):
            if store.get_job(job_id)["status"] == "completed":
                break
            await asyncio.sleep(0.01)
        await worker.stop()

        messages = [
            event["payload"]["message"]
            for event in store.list_events(job_id)
            if event["event_type"] == "item_activity"
        ]
        assert messages == ["Searching series.", "Comparing issue evidence."]

    asyncio.run(exercise())

def test_retry_failed_item_uses_refreshed_snapshot_and_requeues_job(tmp_path: Path):
    store = JobStore(tmp_path)
    job_id = store.create_job([
        {"path": "/saved.cbz"},
        {"path": "/failed.cbz", "snapshot": {"startingMetadata": {"series": "Old"}}},
    ])
    assert store.claim_next_job() == job_id
    saved = store.claim_next_item(job_id)
    assert saved is not None
    store.complete_item(saved["id"], status="saved", result={"path": "/saved.cbz"})
    failed = store.claim_next_item(job_id)
    assert failed is not None
    store.complete_item(failed["id"], status="failed", error="interrupted")
    assert store.finish_job(job_id) == "completed_with_errors"

    refreshed = {
        "startingMetadata": {"series": "Current archive metadata", "issue_number": "4"},
        "startingSeriesYear": "2022",
    }
    store.retry_failed_item(
        job_id, failed["id"], snapshot=refreshed, file_fingerprint="9876:5432"
    )

    job = store.get_job(job_id)
    items = store.list_items(job_id)
    retried = next(item for item in items if item["id"] == failed["id"])
    assert job["status"] == "queued"
    assert job["finished_at"] is None
    assert job["completed_items"] == 1
    assert job["failed_items"] == 0
    assert retried["status"] == "pending"
    assert retried["snapshot"] == refreshed
    assert retried["file_fingerprint"] == "9876:5432"
    assert retried["error"] is None
    assert retried["result"] is None
    assert store.claim_next_job() == job_id
    claimed = store.claim_next_item(job_id)
    assert claimed is not None
    assert claimed["id"] == failed["id"]
    assert claimed["file_fingerprint"] == "9876:5432"


def test_retry_rejects_non_failed_or_active_items(tmp_path: Path):
    store = JobStore(tmp_path)
    job_id = store.create_job([{"path": "/saved.cbz"}, {"path": "/failed.cbz"}])
    assert store.claim_next_job() == job_id
    saved = store.claim_next_item(job_id)
    assert saved is not None
    store.complete_item(saved["id"], status="saved")
    failed = store.claim_next_item(job_id)
    assert failed is not None
    store.complete_item(failed["id"], status="failed", error="test failure")
    assert store.finish_job(job_id) == "completed_with_errors"

    with pytest.raises(ValueError, match="Only failed items"):
        store.retry_failed_item(job_id, saved["id"], snapshot={}, file_fingerprint="1:2")

    active_job_id = store.create_job([{"path": "/active.cbz"}])
    active_item = store.list_items(active_job_id)[0]
    assert store.claim_next_job() == active_job_id
    with pytest.raises(ValueError, match="finished job"):
        store.retry_failed_item(
            active_job_id, active_item["id"], snapshot={}, file_fingerprint="1:2"
        )




def test_job_snapshot_includes_consistent_event_cursor_and_full_items(tmp_path: Path):
    store = JobStore(tmp_path)
    job_id = store.create_job([{"path": "/one.cbz"}, {"path": "/two.cbz"}])
    snapshot = store.get_job_snapshot(job_id)
    assert snapshot is not None
    assert [item["path"] for item in snapshot["items"]] == ["/one.cbz", "/two.cbz"]
    assert snapshot["last_event_id"] == store.list_events(job_id)[-1]["id"]


def test_event_pages_are_bounded_and_report_cursor_recovery(tmp_path: Path):
    from archive_manager.services.job_store import MAX_EVENTS_PER_JOB, MAX_EVENTS_PER_RESPONSE

    store = JobStore(tmp_path)
    job_id = store.create_job([{"path": "/events.cbz"}])
    item = store.list_items(job_id)[0]
    for index in range(MAX_EVENTS_PER_JOB + 25):
        store.append_item_activity(job_id, item["id"], item["path"], f"Progress {index}")

    retained = store.list_events(job_id)
    assert len(retained) == MAX_EVENTS_PER_JOB
    assert retained[0]["id"] > 1

    stale = store.list_events_page(job_id, after_id=1, limit=MAX_EVENTS_PER_RESPONSE)
    assert stale["reset_required"] is True
    assert stale["events"] == []
    assert stale["latest_event_id"] == retained[-1]["id"]

    page = store.list_events_page(job_id, after_id=retained[0]["id"], limit=25)
    assert page["reset_required"] is False
    assert len(page["events"]) == 25
    assert page["has_more"] is True
    assert page["next_after_id"] == page["events"][-1]["id"]

def test_latest_finished_job_snapshot_ignores_newer_active_jobs(tmp_path: Path):
    from datetime import datetime, timedelta, timezone

    store = JobStore(tmp_path)
    older = store.create_job([{"path": "/older.cbz"}])
    latest = store.create_job([{"path": "/latest.cbz"}])
    active = store.create_job([{"path": "/active.cbz"}])
    now = datetime.now(timezone.utc)
    with store._connect() as connection:
        connection.execute(
            "UPDATE jobs SET status='completed', finished_at=?, updated_at=? WHERE id=?",
            ((now - timedelta(seconds=1)).isoformat(), (now - timedelta(seconds=1)).isoformat(), older),
        )
        connection.execute(
            "UPDATE jobs SET status='completed_with_errors', finished_at=?, updated_at=? WHERE id=?",
            (now.isoformat(), now.isoformat(), latest),
        )
        connection.execute(
            "UPDATE jobs SET status='running', started_at=? WHERE id=?",
            ((now + timedelta(seconds=1)).isoformat(), active),
        )

    snapshot = store.get_latest_finished_job_snapshot()
    assert snapshot is not None
    assert snapshot["job"]["id"] == latest
    assert [item["path"] for item in snapshot["items"]] == ["/latest.cbz"]
    assert snapshot["last_event_id"] == store.list_events(latest)[-1]["id"]
