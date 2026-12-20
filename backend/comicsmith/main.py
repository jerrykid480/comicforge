"""ComicSmith FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from comicsmith.api.comics import router as comics_router

app = FastAPI(
    title="ComicSmith API",
    description="API for comic library inspection, metadata, and identification.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(comics_router)


@app.get("/api/health", tags=["system"])
def health() -> dict[str, str]:
    """Return a lightweight liveness response."""
    return {"status": "ok", "application": "comicsmith"}


@app.get("/api/status", tags=["system"])
def status() -> dict[str, str]:
    """Return basic application identity and current development status."""
    return {
        "name": "ComicSmith",
        "version": "0.1.0",
        "phase": "cbz-inspection",
    }
