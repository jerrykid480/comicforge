"""Single-worker durable queue coordinator."""
from __future__ import annotations

import asyncio
import inspect
from collections.abc import Callable
from typing import Any

from .job_store import JobStore
from .job_contract import JOB_ITEM_RESULT_STATUSES

ItemProcessor = Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]]


class JobWorker:
    """Processes one comic at a time and leaves durable progress in JobStore."""

    def __init__(
        self,
        store: JobStore | None = None,
        processor: ItemProcessor | None = None,
    ) -> None:
        self.store = store
        self.processor = processor
        self._stopping = asyncio.Event()
        self._wake = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        if self.running:
            return
        self._stopping = asyncio.Event()
        self._wake = asyncio.Event()
        if self.store is not None and self.processor is not None:
            await asyncio.to_thread(self.store.recover_interrupted_jobs)
        self._task = asyncio.create_task(self._run(), name="comicforge-job-worker")
        self._wake.set()

    def notify(self) -> None:
        """Wake the processor after a job is submitted."""
        self._wake.set()

    async def stop(self) -> None:
        task = self._task
        if task is None:
            return
        self._stopping.set()
        self._wake.set()
        try:
            await task
        finally:
            self._task = None

    async def _run(self) -> None:
        while not self._stopping.is_set():
            if self.store is None or self.processor is None:
                await self._wait_for_work()
                continue

            job_id = await asyncio.to_thread(self.store.claim_next_job)
            if job_id is None:
                await self._wait_for_work()
                continue

            job = await asyncio.to_thread(self.store.get_job, job_id)
            if job is None:
                continue

            while not self._stopping.is_set():
                item = await asyncio.to_thread(self.store.claim_next_item, job_id)
                if item is None:
                    break
                try:
                    parameters = inspect.signature(self.processor).parameters
                    if "progress_callback" in parameters:
                        callback = lambda message: self.store.append_item_activity(
                            job_id, item["id"], item["path"], message
                        )
                        result = await asyncio.to_thread(
                            self.processor, job, item, progress_callback=callback
                        )
                    else:
                        result = await asyncio.to_thread(self.processor, job, item)
                    if inspect.isawaitable(result):
                        result = await result
                    status = str(result.get("status", "failed"))
                    if status not in JOB_ITEM_RESULT_STATUSES:
                        status = "failed"
                    await asyncio.to_thread(
                        self.store.complete_item,
                        item["id"],
                        status=status,
                        result=result.get("result"),
                        error=result.get("error"),
                    )
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    await asyncio.to_thread(
                        self.store.complete_item,
                        item["id"],
                        status="failed",
                        error=str(exc)[:2000],
                    )

            if not self._stopping.is_set():
                await asyncio.to_thread(self.store.finish_job, job_id)

    async def _wait_for_work(self) -> None:
        try:
            await asyncio.wait_for(self._wake.wait(), timeout=5)
        except asyncio.TimeoutError:
            pass
        self._wake.clear()
