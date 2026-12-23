"""Shared helpers for streaming long-running API operation progress."""

from __future__ import annotations

import asyncio
import json
import queue
import threading
from collections.abc import Callable
from typing import Any

from fastapi import HTTPException
from fastapi.responses import StreamingResponse


def stream_with_progress(
    operation: Callable[[Callable[[int, int], None]], dict[str, Any]],
    error_message: str,
) -> StreamingResponse:
    """Run an operation in a worker thread and stream its progress as NDJSON."""
    events: queue.Queue[dict[str, Any] | None] = queue.Queue()

    def report_progress(completed: int, total: int) -> None:
        percent = min(99, round(completed / total * 90)) if total else 90
        events.put({"type": "progress", "percent": percent})

    def run_operation() -> None:
        try:
            result = operation(report_progress)
            events.put({"type": "complete", "data": result})
        except HTTPException as exc:
            events.put({"type": "error", "detail": exc.detail})
        except Exception:
            events.put({"type": "error", "detail": error_message})
        finally:
            events.put(None)

    threading.Thread(target=run_operation, daemon=True).start()

    async def stream_events():
        while True:
            event = await asyncio.to_thread(events.get)
            if event is None:
                break
            yield json.dumps(event, separators=(",", ":")) + "\\n"

    return StreamingResponse(stream_events(), media_type="application/x-ndjson")
