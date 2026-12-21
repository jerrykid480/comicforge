# ComicSmith

ComicSmith is a self-hosted comic archive inspection, identification, and metadata editing application. It provides a web workspace for browsing comics stored on your server, reviewing ComicVine matches, and updating embedded ComicInfo metadata.

ComicSmith is designed to keep your comic files on your own storage. The application reads from a mapped comics directory and performs archive operations inside the container. It does not require uploading your library through the browser.

## Features

- Browse a mapped comics directory and inspect individual files or a selected folder.
- Read CBZ and CBR archives and preview their covers.
- Group likely related files by series using filename, folder, and embedded metadata evidence.
- Search ComicVine for series and issues, review candidate details, and compare local and provider cover art.
- Read saved ComicVine identifiers from ComicInfo notes and verify them against provider information.
- Edit ComicInfo metadata for individual comics or in bulk.
- Save updated CBZ files with archive validation.
- Convert a CBR to CBZ when saving metadata. The source CBR is removed only after the converted CBZ has been written and validated.
- Cache provider responses and cover previews in persistent application storage.

## Current scope and limitations

ComicSmith is actively developed. The current workflow is user-directed: you choose files or a folder, inspect them, search and review identification candidates, and approve metadata changes.

- Supported input formats: **CBZ and CBR**.
- **CBZ**: inspection, metadata editing, and validated in-place saving.
- **CBR**: inspection and cover preview. Saving metadata creates a validated CBZ and then removes the original CBR. A same-name CBZ prevents conversion.
- **CB7 and other archive formats are not currently supported**.
- ComicVine identification is a guided, manual-review workflow. Candidate preselection and cover comparison assist the decision, but ComicSmith does not automatically tag and save an entire library.
- Folder inspection is started by the user. There is no automatic or scheduled library scan.
- ComicSmith edits embedded ComicInfo metadata. It is not a comic reader or library server replacement.

## Quick start with Docker Compose

1. Clone the repository:

   ```bash
   git clone https://github.com/jerrykid480/comicsmith.git
   cd comicsmith
   ```

2. Create the host folders and environment file:

   ```bash
   mkdir -p comics config
   cp .env.example .env
   ```

3. Edit `.env`. Set the host paths for your comics and configuration storage. Add a ComicVine API key if you want to use ComicVine search and identification.

4. Build and start ComicSmith:

   ```bash
   docker compose up -d --build
   ```

5. Open [http://localhost:8000](http://localhost:8000).

The default Compose configuration maps the host comics directory to `/comics` and application data to `/config`. The comics directory is mounted read/write because saving metadata changes comic archives.

To view startup logs:

```bash
docker compose logs -f comicsmith
```

To stop the application:

```bash
docker compose down
```

## Docker Compose configuration

The repository includes `docker-compose.yml`. These are the supported environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `COMICSMITH_PORT` | `8000` | Host port mapped to container port 8000 |
| `COMICSMITH_COMICS_PATH` | `./comics` | Host directory containing comic archives |
| `COMICSMITH_CONFIG_PATH` | `./config` | Host directory for persistent application cache |
| `COMIC_VINE_API_KEY` | empty | Optional ComicVine API key |
| `COMICSMITH_IMAGE` | `comicsmith:develop` | Local image name used by Compose |

The container paths are fixed by the Compose file:

- `/comics`: comic archive storage, mounted read/write.
- `/config`: persistent application configuration and cache storage.

Example `.env`:

```dotenv
COMICSMITH_PORT=8000
COMICSMITH_COMICS_PATH=/path/to/your/comics
COMICSMITH_CONFIG_PATH=/path/to/comicsmith/config
COMIC_VINE_API_KEY=your_comicvine_api_key
```

The ComicVine API key is optional for browsing, inspecting, and editing existing metadata. It is required for ComicVine search and issue metadata retrieval. Keep the key private and do not commit your `.env` file.

## Run the published Docker image

The GitHub Actions workflow publishes images to the Docker Hub account configured in the repository's `DOCKERHUB_USERNAME` secret.

- `develop`: published after successful CI on pushes to `main`.
- `latest`: published when the **ComicSmith CI** workflow is manually run from GitHub Actions.

Replace `YOUR_DOCKERHUB_USERNAME` with the account that hosts the image:

```bash
docker pull YOUR_DOCKERHUB_USERNAME/comicsmith:latest

docker run -d \
  --name comicsmith \
  --restart unless-stopped \
  -p 8000:8000 \
  -e COMICSMITH_COMICS_DIR=/comics \
  -e COMICSMITH_CONFIG_DIR=/config \
  -e COMIC_VINE_API_KEY=your_comicvine_api_key \
  -v /path/to/your/comics:/comics:rw \
  -v /path/to/comicsmith/config:/config \
  YOUR_DOCKERHUB_USERNAME/comicsmith:latest
```

Omit the `COMIC_VINE_API_KEY` environment variable if you do not plan to use ComicVine features. For a headless server or Unraid host, map your comics share to `/comics` with read/write permissions and a persistent appdata directory to `/config`.

### Docker Hub publishing setup

To enable image publishing from this repository, configure these GitHub Actions repository secrets:

- `DOCKERHUB_USERNAME`: Docker Hub username.
- `DOCKERHUB_TOKEN`: Docker Hub access token with permission to push to the image repository.

Pull requests run validation but do not publish images.

## Using ComicSmith

1. Open the mapped comics browser.
2. Select one or more CBZ or CBR files, or choose a folder to inspect recursively.
3. Review the extracted ComicInfo fields, archive details, and cover preview.
4. Open identification for a comic to search ComicVine.
5. Choose the series, select an issue, and compare the provider cover with the local cover.
6. Apply the reviewed match to the workspace.
7. Edit metadata individually or select multiple comics for bulk editing.
8. Save the changes. Review the resulting path when a CBR is converted to CBZ.

Series grouping is an organizational aid for folder inspection. It does not itself identify issues or change archive metadata.

## Metadata and archive safety

ComicSmith reads and writes ComicInfo XML inside comic archives. Metadata changes are staged and the resulting CBZ is checked for archive integrity and readable ComicInfo metadata before the operation is considered successful.

- CBZ updates replace the existing archive only after a staged update has passed validation. A temporary rollback copy is used during the operation and removed after success.
- CBR metadata saves create a new CBZ beside the source. The source CBR is deleted only after the new CBZ has passed validation.
- If a CBZ with the destination name already exists, CBR conversion is stopped and the source is left untouched.
- Archive paths are constrained to the mapped comics directory. Symbolic links are not followed during browsing and inspection.

**Keep a separate backup of your comic library.** ComicSmith's temporary rollback handling is not a substitute for a library backup, and successful CBR conversion intentionally replaces the CBR with a CBZ.

## ComicVine

ComicVine is used for series search, issue search, issue details, and metadata retrieval. The API key is read server-side from `COMIC_VINE_API_KEY` and is not sent to the browser.

ComicSmith caches provider responses to reduce repeat requests and handle provider rate limits more gracefully. ComicVine access is subject to the provider's availability, API limits, and terms.

## Troubleshooting

**The mapped comics folder is unavailable**

- Confirm the host path exists.
- Confirm the container has permission to read the directory.
- Confirm the Compose volume maps the host folder to `/comics`.

**Metadata saves fail**

- Confirm the comics volume is mounted read/write.
- Check the container logs for archive validation errors.
- Keep a separate backup before making bulk changes.

**ComicVine search is unavailable**

- Set a valid `COMIC_VINE_API_KEY` in the root `.env` file and recreate the container with `docker compose up -d`.
- Check the ComicVine provider status in the application and review the container logs.

**A CBR will not convert**

- Confirm the CBR can be read and inspected.
- Confirm there is not already a CBZ with the same base filename in that directory.
- Ensure the comics volume is writable and enough disk space is available for a temporary converted archive.

## Development

Requirements:

- Docker with the Compose plugin for the full container.
- Python 3.12 for backend development.
- Node.js 22 for frontend development.

Run backend tests:

```bash
cd backend
pip install -e ".[dev]"
pytest
```

Build the frontend:

```bash
cd frontend
npm install
npm run build
```

Validate the Compose configuration:

```bash
docker compose config -q
```

The CI workflow runs backend tests, the frontend production build, Compose validation, and a Docker build/publish job for non-pull-request runs.

## Project documentation

- [Roadmap](ROADMAP.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Real archive test data](test-data/README.md)

ComicSmith's goal is to provide careful, reviewable comic identification and metadata management while keeping the comic archive files under the owner's control.
