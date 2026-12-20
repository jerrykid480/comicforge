"""ComicSmith FastAPI application entry point."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from comicsmith.api.comics import router as upload_router
from comicsmith.api.files import router as files_router

app = FastAPI(
    title="ComicSmith API",
    description="Mapped-folder comic metadata inspection and identification.",
    version="0.1.0",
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


@app.get("/api/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "application": "comicsmith"}


@app.get("/api/status", tags=["system"])
def status() -> dict[str, str]:
    return {"name": "ComicSmith", "version": "0.1.0", "phase": "mapped-folder-selection"}


frontend_dist = Path(__file__).resolve().parents[1] / "frontend-dist"
if frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
