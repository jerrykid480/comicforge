"""Worker shutdown and restart recovery integration tests."""
from __future__ import annotations

import asyncio
import threading

from archive_manager.services.job_store import JobStore
from archive_manager.services.job_worker import JobWorker


def test_graceful_stop_finishes_current_item_and_restart_resumes_pending_items(tmp_path):
    async def exercise():
        store = JobStore(tmp_path)
        job_id = store.create_job([
            {"path": "/first.cbz"},
            {"path": "/second.cbz"},
        ])
        processor_started = threading.Event()
        allow_processor_to_finish = threading.Event()

        def slow_processor(job, item):
            processor_started.set()
            if not allow_processor_to_finish.wait(timeout=5):
                raise RuntimeError("test processor timed out")
            return {"status": "saved", "result": {"path": item["path"]}}

        worker = JobWorker(store, slow_processor)
        await worker.start()
        assert await asyncio.to_thread(processor_started.wait, 2)

        stopping = asyncio.create_task(worker.stop())
        await asyncio.sleep(0.02)
        assert not stopping.done()
        allow_processor_to_finish.set()
        await stopping

        items = store.list_items(job_id)
        assert [item["status"] for item in items] == ["saved", "pending"]
        assert store.get_job(job_id)["status"] == "running"

        async def finish_remaining(job, item):
            return {"status": "unchanged", "result": {"path": item["path"]}}

        restarted_worker = JobWorker(store, finish_remaining)
        await restarted_worker.start()
        for _ in range(200):
            if store.get_job(job_id)["status"] == "completed":
                break
            await asyncio.sleep(0.01)
        await restarted_worker.stop()

        assert store.get_job(job_id)["status"] == "completed"
        assert [item["status"] for item in store.list_items(job_id)] == [
            "saved", "unchanged"
        ]

    asyncio.run(exercise())


def test_worker_start_recovers_interrupted_item_and_processes_remaining_queue(tmp_path):
    async def exercise():
        store = JobStore(tmp_path)
        job_id = store.create_job([
            {"path": "/interrupted.cbz"},
            {"path": "/pending.cbz"},
        ])
        assert store.claim_next_job() == job_id
        interrupted = store.claim_next_item(job_id)
        assert interrupted is not None

        processed = []

        def processor(job, item):
            processed.append(item["path"])
            return {"status": "unchanged"}

        worker = JobWorker(store, processor)
        await worker.start()
        for _ in range(200):
            if store.get_job(job_id)["status"] == "completed_with_errors":
                break
            await asyncio.sleep(0.01)
        await worker.stop()

        items = store.list_items(job_id)
        assert items[0]["status"] == "failed"
        assert "interrupted" in items[0]["error"].lower()
        assert items[1]["status"] == "unchanged"
        assert processed == ["/pending.cbz"]
        assert store.get_job(job_id)["status"] == "completed_with_errors"

    asyncio.run(exercise())
