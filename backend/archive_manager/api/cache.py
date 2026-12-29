"""Cache management endpoints for the settings workspace."""
from fastapi import APIRouter, HTTPException

from archive_manager.services.cache_store import DEFAULT_TTLS_DAYS
from archive_manager.services.cache import cache_store

router = APIRouter(prefix="/api/cache", tags=["cache"])


@router.get("")
def cache_stats():
    return cache_store.stats()


@router.post("/cleanup")
def cleanup_cache():
    return {"cleanup": cache_store.cleanup(), "stats": cache_store.stats()}


@router.delete("")
def clear_all_cache():
    removed = cache_store.clear()
    return {"removed": removed, "stats": cache_store.stats()}


@router.delete("/{category}")
def clear_cache_category(category: str):
    if category not in DEFAULT_TTLS_DAYS:
        raise HTTPException(status_code=404, detail="Unknown cache category")
    removed = cache_store.clear(category)
    return {"category": category, "removed": removed, "stats": cache_store.stats()}
