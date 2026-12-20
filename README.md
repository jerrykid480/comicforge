# ComicSmith

ComicSmith is an independent, self-hosted comic tagging and library management application. It selectively reuses proven comic-domain capabilities from the ComicTagger ecosystem while building a modern application architecture and user experience.

## Current status

The project is in **Phase 2: Comic archive and metadata foundation**. The current workspace browses a read-only mapped comics folder, supports folder navigation and individual CBZ/CBR selection, and inspects selected archives directly from disk. Automatic scanning is not enabled. 7Z, cover rendering, metadata writing, and ComicTagger/comicapi integration are not implemented yet.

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
