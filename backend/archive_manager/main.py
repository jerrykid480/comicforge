"""FastAPI application entry point."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from archive_manager import __version__
from archive_manager.api.comics import router as upload_router
from archive_manager.api.files import router as files_router
from archive_manager.api.cache import router as cache_router, cache_store
from archive_manager.api.providers import router as providers_router
from archive_manager.api.settings import router as settings_router
from archive_manager.api.jobs import router as jobs_router
from archive_manager.api.app_contract import router as app_contract_router
from archive_manager.product_identity import PRODUCT_NAME
from archive_manager.services.application_errors import ApplicationError
from archive_manager.services.comicinfo_schema import COMICINFO_SCHEMA_VERSION
from archive_manager.services.storage_paths import APPLICATION_ID
from archive_manager.services.job_store import JobStore
from archive_manager.services.job_worker import JobWorker
from archive_manager.services.auto_run_processor import process_auto_run_item


async def _cache_maintenance() -> None:
    while True:
        await asyncio.sleep(6 * 60 * 60)
        cache_store.cleanup()


async def _job_maintenance(job_store: JobStore) -> None:
    while True:
        await asyncio.sleep(24 * 60 * 60)
        await asyncio.to_thread(job_store.cleanup)


@asynccontextmanager
async def lifespan(application: FastAPI):
    cache_store.cleanup()
    job_store = JobStore()
    worker = JobWorker(job_store, process_auto_run_item)
    application.state.job_store = job_store
    application.state.job_worker = worker
    maintenance_task = asyncio.create_task(_cache_maintenance())
    job_store.cleanup()
    job_maintenance_task = asyncio.create_task(_job_maintenance(job_store))
    await worker.start()
    try:
        yield
    finally:
        await worker.stop()
        maintenance_task.cancel()
        job_maintenance_task.cancel()
        try:
            await maintenance_task
        except asyncio.CancelledError:
            pass
        try:
            await job_maintenance_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title=f"{PRODUCT_NAME} API",
    description="Mapped-folder comic metadata inspection and identification.",
    version=__version__,
    lifespan=lifespan,
)

@app.exception_handler(ApplicationError)
async def application_error_handler(_request: Request, exc: ApplicationError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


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
app.include_router(settings_router)
app.include_router(jobs_router)
app.include_router(app_contract_router)


@app.get("/api/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "application": APPLICATION_ID}


@app.get("/api/status", tags=["system"])
def status() -> dict[str, str]:
    return {
        "name": PRODUCT_NAME,
        "product_name": PRODUCT_NAME,
        "application_id": APPLICATION_ID,
        "version": __version__,
        "phase": "mapped-folder-selection",
        "comicinfo_schema_version": COMICINFO_SCHEMA_VERSION,
    }


frontend_dist = Path(__file__).resolve().parents[1] / "frontend-dist"


@app.get("/", include_in_schema=False)
def root_index() -> FileResponse:
    """Serve the primary ComicForge application entry point."""
    return FileResponse(frontend_dist / "index.html")


@app.get("/redesigned", include_in_schema=False)
@app.get("/redesigned/", include_in_schema=False)
def redesigned_compatibility_redirect() -> RedirectResponse:
    """Keep existing redesigned bookmarks working after the layout becomes primary."""
    return RedirectResponse(url="/", status_code=308)

if frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
