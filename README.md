# ComicSmith

ComicSmith is an independent, self-hosted comic tagging and library management application. It selectively reuses proven comic-domain capabilities from the ComicTagger ecosystem while building a modern application architecture and user experience.

## Current status

The project is in **Phase 2: Comic archive and metadata foundation**. Read-only CBZ and CBR inspection is implemented, including a frontend upload flow, page listing, and a normalized subset of embedded ComicInfo.xml. 7Z, cover rendering, metadata writing, and ComicTagger/comicapi integration are not implemented yet.

## Development stack

- Python 3.12 and FastAPI backend
- React and TypeScript frontend
- Vite development server
- Docker Compose for local development
- rarfile with the unar utility for CBR/RAR reading

## Run with Docker

From the repository root:

```bash
docker compose up --build
```

Then open:

- Frontend: http://localhost:5173
- API health: http://localhost:8000/api/health
- API documentation: http://localhost:8000/docs

The backend image installs unar, which rarfile uses to read compressed RAR members. For local backend development outside Docker, install unar (or another supported RAR backend) and install the Python dependencies.

## Inspect a comic

Send a CBZ or CBR as multipart form field file to POST /api/comics/inspect. The endpoint inspects the uploaded archive without retaining or modifying the original. The initial upload limit is 256 MiB. Password-protected ComicInfo.xml entries are rejected rather than prompting for or storing passwords.

## Run the backend tests

```bash
cd backend
pip install -e ".[dev]"
pytest
```

## Real archive regression samples

A real CBZ and RAR5 CBR sample have been inspected during development. Their copyrighted archive files are not stored in GitHub. The repository records their expected page counts and provides optional integration tests that run when local sample paths are supplied.

See [test-data/README.md](test-data/README.md) for the reference cases and commands. Keep local copies under `test-data/real-comics/`; that directory is ignored by Git.

## Project direction

ComicSmith will reuse stable archive and metadata capabilities where practical, adapt selected ComicTagger search and matching behavior, and independently implement its API, web UI, ranking/evidence model, background jobs, review workflows, and safe-write behavior.

See [ROADMAP.md](ROADMAP.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the project plan and architecture decisions.
