# ComicSmith

ComicSmith is an independent, self-hosted comic tagging and library management application. It selectively reuses proven comic-domain capabilities from the ComicTagger ecosystem while building a modern application architecture and user experience.

## Current status

The project is in **Phase 1: Application skeleton**. The initial backend and frontend shells are being established. Comic scanning, metadata reading, search, and tagging are not implemented yet.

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

## Run the backend tests

```bash
cd backend
pip install -e ".[dev]"
pytest
```

## Project direction

ComicSmith will reuse stable archive and metadata capabilities where practical, adapt selected ComicTagger search and matching behavior, and independently implement its API, web UI, ranking/evidence model, background jobs, review workflows, and safe-write behavior.

See [ROADMAP.md](ROADMAP.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the project plan and architecture decisions.
