# ComicSmith

ComicSmith is an independent, self-hosted comic tagging and library management application. It selectively reuses proven comic-domain capabilities from the ComicTagger ecosystem while building a modern application architecture and user experience.

## Current status

The project is in **Phase 2: Comic archive and metadata foundation**. The workspace browses a mapped comics folder, inspects CBZ/CBR files without browser uploads, identifies issues through ComicVine, and edits ComicInfo v2.0 metadata. CBZ metadata saves validate the updated XML and archive before atomically overwriting the original file. CBR metadata writing is not yet supported. Automatic and scheduled library scanning are not included.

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

### Optional GCD authentication

GCD search is enabled only when the container has valid GCD account credentials. Set `GCD_USERNAME` (your GCD login name or email) and `GCD_PASSWORD` in the environment used by Docker Compose. For example, add these to an uncommitted `.env` file beside `docker-compose.yml`:

```dotenv
GCD_USERNAME=your-gcd-username
GCD_PASSWORD=your-gcd-password
```

Keep `.env` private and do not commit credentials. Recreate the container after changing them with `docker compose up -d --force-recreate`. ComicSmith verifies the credentials against the GCD API before offering GCD search. If credentials are missing or rejected, GCD search is disabled and ComicVine continues to work. The same variables can be passed with `docker run -e GCD_USERNAME=... -e GCD_PASSWORD=...`.

## Docker Hub publishing

The GitHub Actions workflow publishes one image, `YOUR_DOCKERHUB_USERNAME/comicsmith`:

- A successful CI run caused by a push to `main` publishes the `develop` tag.
- Manually running **Publish ComicSmith Docker image** from the Actions tab publishes the `latest` tag.
- Pull request CI runs do not publish images.

Configure these repository Actions secrets before the first publish:

- `DOCKERHUB_USERNAME`: your Docker Hub username.
- `DOCKERHUB_TOKEN`: a Docker Hub access token with permission to push to the repository.

## Browse and inspect mapped comics

ComicSmith reads comic files from the host folder mounted at `/comics`. Use the folder browser to open subdirectories and inspect the selected folder recursively, or select individual CBZ/CBR files for inspection. No browser upload is required. The API exposes `GET /api/files?path=.` for browsing, `POST /api/comics/inspect-folder` for recursive folder inspection, `POST /api/comics/inspect-mapped` for individual files, and `POST /api/comics/save-metadata` for validated CBZ metadata updates. Save operations stage and validate a complete replacement archive in the same directory, then atomically overwrite the original. No backup copy is created. Paths are confined to the mapped root, and symbolic links are not followed. CBR archives remain read-only.

Compose mounts `COMICSMITH_COMICS_PATH` (default `./comics`) at `/comics:rw` and `COMICSMITH_CONFIG_PATH` (default `./config`) at `/config`. The comics mount must be read-write to save ComicInfo metadata. For Unraid, map your comics share to container path `/comics` with read/write access and an appdata folder to `/config`. Only CBZ metadata is writable, and saving overwrites the existing CBZ without creating a backup.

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
