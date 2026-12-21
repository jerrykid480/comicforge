# ComicSmith

ComicSmith is an independent, self-hosted comic tagging and library management application. It selectively reuses proven comic-domain capabilities from the ComicTagger ecosystem while building a modern application architecture and user experience.

## Current status

The project is in **Phase 2: Comic archive and metadata foundation**. The current workspace browses a read-only mapped comics folder, lets you inspect a selected folder recursively, or choose individual CBZ/CBR files. Inspection runs directly against the mapped files, with no browser upload. Automatic and scheduled scanning are not included. 7Z, cover rendering, metadata writing, and ComicTagger/comicapi integration are not implemented yet.

## Development stack

- Python 3.12 and FastAPI backend
- React and TypeScript frontend
- Vite production build
- One Docker image and one container for the complete application
- rarfile with the unar utility for CBR/RAR reading

## Run with Docker

From the repository root:

```bash
docker compose up --build -d
```

Then open:

- ComicSmith: http://localhost:8000
- API health: http://localhost:8000/api/health
- API documentation: http://localhost:8000/docs

The single container serves the compiled React frontend and the FastAPI API. It installs unar, which rarfile uses to read compressed RAR members. For local backend development outside Docker, install unar (or another supported RAR backend) and install the backend dependencies. For local frontend development, run Vite separately and use its development proxy.

To use a published Docker Hub image instead of building locally, replace the Compose build section with the image tag you want, or run it directly:

```bash
docker pull YOUR_DOCKERHUB_USERNAME/comicsmith:develop
docker run -d --name comicsmith --restart unless-stopped -p 8000:8000 YOUR_DOCKERHUB_USERNAME/comicsmith:develop
```

The container listens on port 8000. Set `COMICSMITH_PORT` to change the host port when using Compose.

## Docker Hub publishing

The GitHub Actions workflow publishes one image, `YOUR_DOCKERHUB_USERNAME/comicsmith`:

- A successful CI run caused by a push to `main` publishes the `develop` tag.
- Manually running **Publish ComicSmith Docker image** from the Actions tab publishes the `latest` tag.
- Pull request CI runs do not publish images.

Configure these repository Actions secrets before the first publish:

- `DOCKERHUB_USERNAME`: your Docker Hub username.
- `DOCKERHUB_TOKEN`: a Docker Hub access token with permission to push to the repository.

## Browse and inspect mapped comics

ComicSmith reads comic files from the host folder mounted at `/comics`. The mount is read-only. Use the folder browser to open subdirectories and inspect the selected folder recursively, or select individual CBZ/CBR files for inspection. No browser upload is required. The API exposes `GET /api/files?path=.` for browsing, `POST /api/comics/inspect-folder` for recursive folder inspection, and `POST /api/comics/inspect-mapped` for individual files. Paths are confined to the mapped root, and symbolic links are not followed. The optional legacy upload inspection endpoint remains available for development, but it is not the primary workflow.

Compose mounts `COMICSMITH_COMICS_PATH` (default `./comics`) at `/comics:ro` and `COMICSMITH_CONFIG_PATH` (default `./config`) at `/config`. For Unraid, map your comics share to container path `/comics` with read-only access and an appdata folder to `/config`.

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
