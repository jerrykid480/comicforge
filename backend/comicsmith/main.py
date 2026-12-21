"""ComicSmith FastAPI application entry point."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from comicsmith.api.comics import router as upload_router
from comicsmith.api.files import router as files_router
from comicsmith.api.cache import router as cache_router, cache_store
from comicsmith.api.providers import router as providers_router
from comicsmith.api.gcd import router as gcd_router
from comicsmith.services.gcd import refresh_gcd_auth_status
from comicsmith import __version__
from comicsmith.services.comicinfo_schema import COMICINFO_SCHEMA_VERSION


async def _cache_maintenance() -> None:
    while True:
        await asyncio.sleep(6 * 60 * 60)
        cache_store.cleanup()


@asynccontextmanager
async def lifespan(_: FastAPI):
    cache_store.cleanup()
    # Verify GCD credentials once per container process, not on each UI visit or search.
    await asyncio.to_thread(refresh_gcd_auth_status)
    task = asyncio.create_task(_cache_maintenance())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="ComicSmith API",
    description="Mapped-folder comic metadata inspection and identification.",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload_router)
app.include_router(files_router)
app.include_router(cache_router)
app.include_router(providers_router)
app.include_router(gcd_router)


@app.get("/api/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "application": "comicsmith"}


@app.get("/api/status", tags=["system"])
def status() -> dict[str, str]:
    return {"name": "ComicSmith", "version": __version__, "phase": "mapped-folder-selection", "comicinfo_schema_version": COMICINFO_SCHEMA_VERSION}


frontend_dist = Path(__file__).resolve().parents[1] / "frontend-dist"
if frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
