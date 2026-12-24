import asyncio
import json

from fastapi import HTTPException

from archive_manager.api.progress import stream_with_progress


def _read_events(response):
    async def collect():
        return [chunk async for chunk in response.body_iterator]

    return [json.loads(line) for line in asyncio.run(collect())]


def test_stream_with_progress_reports_progress_and_completion():
    def operation(report_progress):
        report_progress(5, 10)
        return {"ok": True}

    response = stream_with_progress(operation, "Operation failed.")

    assert response.media_type == "application/x-ndjson"
    assert _read_events(response) == [
        {"type": "progress", "percent": 45},
        {"type": "complete", "data": {"ok": True}},
    ]


def test_stream_with_progress_preserves_http_error_detail():
    def operation(_report_progress):
        raise HTTPException(status_code=400, detail="Invalid operation.")

    response = stream_with_progress(operation, "Operation failed.")

    assert _read_events(response) == [
        {"type": "error", "detail": "Invalid operation."},
    ]
