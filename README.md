# ComicSmith

ComicSmith is an independent, self-hosted comic tagging and library management application. It selectively reuses proven comic-domain capabilities from the ComicTagger ecosystem while building a modern application architecture and user experience.

## Current status

The project is in **Phase 2: Comic archive and metadata foundation**. The first read-only CBZ inspection service is implemented, including a frontend upload flow, page listing, and a normalized subset of embedded ComicInfo.xml. CBR/RAR, 7Z, cover rendering, metadata writing, and ComicTagger/comicapi integration are not implemented yet.

## Development stack

- Python 3.12 and FastAPI backend
- React and TypeScript frontend
- Vite development server
- Docker Compose for local development

## Run with Docker

From the repository root:

```bash
docker compose up --build
```

Then open:

- Frontend: http://localhost:5173
- API health: http://localhost:8000/api/health
- API documentation: http://localhost:8000/docs

## Inspect a CBZ

Send a CBZ as multipart form field `file` to `POST /api/comics/inspect`. The endpoint inspects the uploaded archive without saving or modifying the original. The initial upload limit is 256 MiB.

## Run the backend tests

```bash
cd backend
pip install -e ".[dev]"
pytest
```

## Project direction

ComicSmith will reuse stable archive and metadata capabilities where practical, adapt selected ComicTagger search and matching behavior, and independently implement its API, web UI, ranking/evidence model, background jobs, review workflows, and safe-write behavior.

See [ROADMAP.md](ROADMAP.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the project plan and architecture decisions.
