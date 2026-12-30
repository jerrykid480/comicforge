import asyncio
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

from archive_manager.api import jobs as jobs_api
from archive_manager.services.job_store import JobStore
from archive_manager.services.file_fingerprint import file_fingerprint
from pydantic import ValidationError
import pytest


def test_auto_run_submission_snapshots_persistent_title_search_preference(tmp_path: Path, monkeypatch):
    store = JobStore(tmp_path / "data")
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(
        job_store=store, job_worker=None
    )))
    monkeypatch.setattr(jobs_api, "_prepare_items", lambda items: [
        {"path": item.path, "snapshot": {}, "file_fingerprint": "fingerprint"}
        for item in items
    ])
    monkeypatch.setattr(jobs_api.settings_store, "read", lambda: ({
        "comicvine_search_include_title": False,
    }, True))

    payload = jobs_api.CreateJobRequest(
        items=[jobs_api.JobItemRequest(path="/mapped/comic.cbz")],
        options={"dry_run": True},
    )
    result = asyncio.run(jobs_api.create_job(payload, request))
    saved_job = store.get_job(result["job_id"])

    assert saved_job["options"]["dry_run"] is True
    assert saved_job["options"]["include_title_in_query"] is False


def test_retry_endpoint_reuses_original_record_snapshot_and_wakes_worker(tmp_path: Path, monkeypatch):
    archive = tmp_path / "retry.cbz"
    archive.write_bytes(b"original archive bytes")
    fingerprint = file_fingerprint(archive)
    original_snapshot = {
        "startingMetadata": {"series": "Inspected Series", "issue_number": "7"},
        "startingSeriesYear": "2021",
        "inspectionContext": {"metadataSource": "ComicInfo.xml", "filenameDerivedFields": []},
        "fileFingerprint": fingerprint,
    }
    store = JobStore(tmp_path / "data")
    job_id = store.create_job([{
        "path": "/mapped/retry.cbz",
        "snapshot": original_snapshot,
        "file_fingerprint": fingerprint,
    }])
    assert store.claim_next_job() == job_id
    item = store.claim_next_item(job_id)
    assert item is not None
    store.complete_item(item["id"], status="failed", error="interrupted")
    store.finish_job(job_id)

    class Worker:
        notified = False
        def notify(self):
            self.notified = True

    worker = Worker()
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(
        job_store=store, job_worker=worker
    )))
    lock_state = {"held": False}

    @contextmanager
    def tracking_archive_lock():
        lock_state["held"] = True
        try:
            yield
        finally:
            lock_state["held"] = False

    def fingerprint_while_locked(path):
        assert lock_state["held"], "retry fingerprint validation must share the archive write lock"
        return file_fingerprint(path)

    monkeypatch.setattr(jobs_api, "archive_write_lock", tracking_archive_lock)
    monkeypatch.setattr(jobs_api, "safe_mapped_path", lambda _path: archive)
    monkeypatch.setattr(jobs_api, "file_fingerprint", fingerprint_while_locked)
    monkeypatch.setattr(
        jobs_api, "inspect_mapped_comics",
        lambda *_args: (_ for _ in ()).throw(AssertionError("Retry must not inspect the archive")),
        raising=False,
    )

    result = asyncio.run(jobs_api.retry_job_item(job_id, item["id"], request))

    retried = store.list_items(job_id)[0]
    assert result == {"job_id": job_id, "item_id": item["id"], "status": "queued"}
    assert retried["status"] == "pending"
    assert retried["snapshot"] == original_snapshot
    assert retried["file_fingerprint"] == fingerprint
    assert worker.notified


def test_retry_rejects_changed_archive_without_reinspection(tmp_path: Path, monkeypatch):
    archive = tmp_path / "retry.cbz"
    archive.write_bytes(b"original archive bytes")
    fingerprint = file_fingerprint(archive)
    store = JobStore(tmp_path / "data")
    job_id = store.create_job([{
        "path": "/mapped/retry.cbz",
        "snapshot": {"startingMetadata": {"series": "Inspected Series"}, "inspectionContext": {"metadataSource": "ComicInfo.xml", "filenameDerivedFields": []}},
        "file_fingerprint": fingerprint,
    }])
    assert store.claim_next_job() == job_id
    item = store.claim_next_item(job_id)
    assert item is not None
    store.complete_item(item["id"], status="failed", error="interrupted")
    store.finish_job(job_id)
    archive.write_bytes(b"externally changed archive")

    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(job_store=store, job_worker=None)))
    monkeypatch.setattr(jobs_api, "safe_mapped_path", lambda _path: archive)
    monkeypatch.setattr(
        jobs_api, "inspect_mapped_comics",
        lambda *_args: (_ for _ in ()).throw(AssertionError("Changed archive must not be inspected")),
        raising=False,
    )
    with pytest.raises(Exception, match="changed after its original inspection"):
        asyncio.run(jobs_api.retry_job_item(job_id, item["id"], request))
    assert store.list_items(job_id)[0]["status"] == "failed"


def test_submission_uses_inspected_record_snapshot_and_fingerprint_without_inspection(tmp_path: Path, monkeypatch):
    archive = tmp_path / "submission.cbz"
    archive.write_bytes(b"latest archive bytes")
    fingerprint = file_fingerprint(archive)
    snapshot = {
        "startingMetadata": {"series": "ComicRecord Series", "issue_number": "12"},
        "startingSeriesYear": "2023",
        "inspectionContext": {"metadataSource": "ComicInfo.xml", "filenameDerivedFields": ["series"]},
        "fileFingerprint": fingerprint,
    }
    lock_state = {"held": False}

    @contextmanager
    def tracking_archive_lock():
        lock_state["held"] = True
        try:
            yield
        finally:
            lock_state["held"] = False

    def fingerprint_while_locked(path):
        assert lock_state["held"], "submission fingerprint validation must share the archive write lock"
        return file_fingerprint(path)

    monkeypatch.setattr(jobs_api, "archive_write_lock", tracking_archive_lock)
    monkeypatch.setattr(jobs_api, "safe_mapped_path", lambda _path: archive)
    monkeypatch.setattr(jobs_api, "file_fingerprint", fingerprint_while_locked)
    monkeypatch.setattr(
        jobs_api, "inspect_mapped_comics",
        lambda *_args: (_ for _ in ()).throw(AssertionError("Submission must not inspect the archive")),
        raising=False,
    )

    prepared = jobs_api._prepare_items([
        jobs_api.JobItemRequest(path="/mapped/submission.cbz", snapshot=snapshot)
    ])

    assert prepared[0]["snapshot"] == snapshot
    assert prepared[0]["snapshot"]["startingMetadata"]["series"] == "ComicRecord Series"
    assert prepared[0]["file_fingerprint"] == fingerprint


def test_submission_rejects_archive_changed_since_inspection(tmp_path: Path, monkeypatch):
    archive = tmp_path / "submission.cbz"
    archive.write_bytes(b"archive after inspection")
    snapshot = {
        "startingMetadata": {"series": "Inspected Series"},
        "inspectionContext": {"metadataSource": "ComicInfo.xml", "filenameDerivedFields": []},
        "fileFingerprint": "old-fingerprint",
    }
    monkeypatch.setattr(jobs_api, "safe_mapped_path", lambda _path: archive)
    with pytest.raises(Exception, match="changed after it was inspected"):
        jobs_api._prepare_items([
            jobs_api.JobItemRequest(path="/mapped/submission.cbz", snapshot=snapshot)
        ])



def test_auto_run_job_request_limit_is_500():
    item = {"path": "comics/one.cbz"}
    accepted = jobs_api.CreateJobRequest(items=[item] * 500)
    assert len(accepted.items) == 500

    with pytest.raises(ValidationError):
        jobs_api.CreateJobRequest(items=[item] * 501)



def test_incremental_updates_return_only_changed_items_and_bounded_events(tmp_path: Path):
    store = JobStore(tmp_path)
    job_id = store.create_job([{"path": "/one.cbz"}, {"path": "/two.cbz"}])
    initial = store.get_job_snapshot(job_id)
    assert initial is not None

    assert store.claim_next_job() == job_id
    item = store.claim_next_item(job_id)
    assert item is not None
    store.append_item_activity(job_id, item["id"], item["path"], "Searching.")

    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(job_store=store)))
    result = asyncio.run(jobs_api.get_job_updates(
        job_id, request, after_id=initial["last_event_id"], limit=10
    ))

    assert [entry["id"] for entry in result["items"]] == [item["id"]]
    assert result["items"][0]["status"] == "running"
    assert [event["event_type"] for event in result["events"]] == [
        "job_started", "item_started", "item_activity"
    ]
    assert result["next_after_id"] == result["events"][-1]["id"]
    assert result["has_more"] is False
    assert result["reset_required"] is False



def test_job_history_includes_per_outcome_item_counts(tmp_path: Path):
    store = JobStore(tmp_path)
    job_id = store.create_job([
        {"path": "/saved.cbz"},
        {"path": "/unchanged.cbz"},
        {"path": "/unmatched.cbz"},
        {"path": "/failed.cbz"},
        {"path": "/skipped.cbz"},
        {"path": "/pending.cbz"},
    ])
    assert store.claim_next_job() == job_id
    items = store.list_items(job_id)
    statuses = ["saved", "unchanged", "unmatched", "failed", "skipped"]
    for item, status in zip(items, statuses):
        claimed = store.claim_next_item(job_id)
        assert claimed is not None
        store.complete_item(claimed["id"], status=status, error="example failure" if status == "failed" else None)
    history = store.list_jobs(limit=10)
    job = next(entry for entry in history if entry["id"] == job_id)
    assert {
        "saved_items": job["saved_items"],
        "unchanged_items": job["unchanged_items"],
        "unmatched_items": job["unmatched_items"],
        "failed_items": job["failed_item_count"],
        "skipped_items": job["skipped_items"],
        "pending_items": job["pending_items"],
        "running_items": job["running_items"],
    } == {
        "saved_items": 1,
        "unchanged_items": 1,
        "unmatched_items": 1,
        "failed_items": 1,
        "skipped_items": 1,
        "pending_items": 1,
        "running_items": 0,
    }
