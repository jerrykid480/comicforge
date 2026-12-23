"""Application-lifetime worker coordinator.

Job execution is deliberately added in the next implementation stage. This
coordinator establishes clean startup, wake-up, and shutdown ownership now.
"""
from __future__ import annotations

import asyncio


class JobWorker:
    """Owns the long-lived asyncio task used by the persistent job processor."""

    def __init__(self) -> None:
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
        self._task = asyncio.create_task(self._run(), name="comicforge-job-worker")

    def notify(self) -> None:
        """Wake the processor when new work is queued."""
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
        # The durable queue is intentionally not claimed until Stage 3 adds
        # processing and crash-safe item recovery.
        while not self._stopping.is_set():
            await self._wake.wait()
            self._wake.clear()
