"""Persistent Auto Run job submission and inspection endpoints."""
from __future__ import annotations

import asyncio

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from archive_manager.services.mapped_paths import safe_mapped_path
from archive_manager.api.limits import MAX_BULK_COMIC_ITEMS
from archive_manager.services.metadata_save import archive_write_lock
from archive_manager.services.file_fingerprint import file_fingerprint
from archive_manager.services.app_settings import settings_store

MAX_AUTO_RUN_ITEMS = MAX_BULK_COMIC_ITEMS

router = APIRouter(prefix="/api/jobs", tags=["background jobs"])


class JobItemRequest(BaseModel):
    path: str = Field(min_length=1, max_length=2000)
    snapshot: dict[str, Any] = Field(default_factory=dict)


class CreateJobRequest(BaseModel):
    items: list[JobItemRequest] = Field(min_length=1, max_length=MAX_AUTO_RUN_ITEMS)
    source: str = Field(default="selected_files", pattern="^(selected_files|folder)$")
    options: dict[str, Any] = Field(default_factory=dict)


def _store(request: Request):
    store = getattr(request.app.state, "job_store", None)
    if store is None:
        raise HTTPException(status_code=503, detail="Background job storage is unavailable.")
    return store


def _prepare_items(items: list[JobItemRequest]) -> list[dict[str, Any]]:
    """Persist the inspected ComicRecord snapshot without rereading archive metadata."""
    normalized = []
    for item in items:
        snapshot = item.snapshot
        metadata = snapshot.get("startingMetadata")
        inspection_context = snapshot.get("inspectionContext")
        inspected_fingerprint = snapshot.get("fileFingerprint")
        if (
            not isinstance(metadata, dict)
            or not isinstance(inspection_context, dict)
            or "metadataSource" not in inspection_context
            or not isinstance(inspection_context.get("filenameDerivedFields"), list)
            or not isinstance(inspected_fingerprint, str)
            or not inspected_fingerprint
        ):
            raise HTTPException(
                status_code=409,
                detail="The comic's inspected record is missing. Reopen or re-add the comic before running Auto Run.",
            )
        with archive_write_lock():
            archive = safe_mapped_path(item.path)
            if not archive.is_file() or archive.suffix.casefold() not in {".cbz", ".cbr"}:
                raise HTTPException(status_code=400, detail="The comic archive is no longer available.")
            current_fingerprint = file_fingerprint(archive)
            if current_fingerprint != inspected_fingerprint:
                raise HTTPException(
                    status_code=409,
                    detail="The comic archive changed after it was inspected. Reopen or re-add it before running Auto Run.",
                )
        normalized.append({
            "path": item.path,
            "snapshot": snapshot,
            "file_fingerprint": current_fingerprint,
        })
    return normalized


@router.post("")
async def create_job(payload: CreateJobRequest, request: Request) -> dict[str, Any]:
    """Validate selected mapped archives and enqueue a durable Auto Run job."""
    normalized = await asyncio.to_thread(_prepare_items, payload.items)
    store = _store(request)
    settings, _ = await asyncio.to_thread(settings_store.read)
    options = {
        **payload.options,
        "include_title_in_query": settings.get("comicvine_search_include_title", True) is not False,
    }
    job_id = await asyncio.to_thread(store.create_job, normalized, source=payload.source, options=options)
    worker = getattr(request.app.state, "job_worker", None)
    if worker is not None:
        worker.notify()
    return {"job_id": job_id, "status": "queued", "total_items": len(normalized)}


@router.post("/{job_id}/items/{item_id}/retry")
async def retry_job_item(job_id: str, item_id: int, request: Request) -> dict[str, Any]:
    """Retry using the original ComicRecord snapshot, never a refreshed inspection."""
    store = _store(request)
    job = await asyncio.to_thread(store.get_job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Background job was not found.")
    items = await asyncio.to_thread(store.list_items, job_id)
    item = next((entry for entry in items if entry["id"] == item_id), None)
    if item is None:
        raise HTTPException(status_code=404, detail="Job item was not found.")
    if item["status"] != "failed":
        raise HTTPException(status_code=409, detail="Only failed items can be retried.")
    snapshot = item.get("snapshot", {})
    inspection_context = snapshot.get("inspectionContext")
    if (
        not item.get("file_fingerprint")
        or not isinstance(snapshot.get("startingMetadata"), dict)
        or not isinstance(inspection_context, dict)
        or "metadataSource" not in inspection_context
        or not isinstance(inspection_context.get("filenameDerivedFields"), list)
    ):
        raise HTTPException(
            status_code=409,
            detail="This job has no valid inspected ComicRecord snapshot. Reopen or re-add the comic before running Auto Run.",
        )
    try:
        with archive_write_lock():
            archive = safe_mapped_path(item["path"])
            if not archive.is_file() or archive.suffix.casefold() not in {".cbz", ".cbr"}:
                raise HTTPException(status_code=409, detail="The comic archive is no longer available.")
            if file_fingerprint(archive) != item["file_fingerprint"]:
                raise HTTPException(
                    status_code=409,
                    detail="The comic archive changed after its original inspection. Reopen or re-add it before retrying.",
                )
        await asyncio.to_thread(store.retry_failed_item, job_id, item_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    worker = getattr(request.app.state, "job_worker", None)
    if worker is not None:
        worker.notify()
    return {"job_id": job_id, "item_id": item_id, "status": "queued"}


@router.get("")
async def list_jobs(
    request: Request, limit: int = Query(default=50, ge=1, le=100),
) -> dict[str, Any]:
    """List recent jobs so clients can reconnect after closing the browser."""
    store = _store(request)
    jobs = await asyncio.to_thread(store.list_jobs, limit=limit)
    return {"jobs": jobs}


@router.get("/{job_id}")
async def get_job(job_id: str, request: Request) -> dict[str, Any]:
    """Return a consistent full snapshot for initial load and recovery."""
    store = _store(request)
    snapshot = await asyncio.to_thread(store.get_job_snapshot, job_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Background job was not found.")
    return snapshot


@router.get("/{job_id}/updates")
async def get_job_updates(
    job_id: str,
    request: Request,
    after_id: int = Query(default=0, ge=0),
    limit: int = Query(default=200, ge=1, le=200),
) -> dict[str, Any]:
    """Return bounded events and only the item records changed by those events."""
    store = _store(request)
    job = await asyncio.to_thread(store.get_job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Background job was not found.")
    page = await asyncio.to_thread(
        store.list_events_page, job_id, after_id=after_id, limit=limit
    )
    item_ids = {
        int(event["payload"]["item_id"])
        for event in page["events"]
        if event.get("payload", {}).get("item_id") is not None
    }
    items = await asyncio.to_thread(store.list_items_by_ids, job_id, item_ids)
    return {"job": job, "items": items, **page}


@router.get("/{job_id}/events")
async def get_job_events(
    job_id: str,
    request: Request,
    after_id: int = Query(default=0, ge=0),
    limit: int = Query(default=200, ge=1, le=200),
) -> dict[str, Any]:
    """Return a bounded event page for clients that only need activity events."""
    store = _store(request)
    if await asyncio.to_thread(store.get_job, job_id) is None:
        raise HTTPException(status_code=404, detail="Background job was not found.")
    return await asyncio.to_thread(
        store.list_events_page, job_id, after_id=after_id, limit=limit
    )
