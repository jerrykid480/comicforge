# ComicForge

ComicForge is a self-hosted comic archive inspection, identification, and metadata editing application. It provides a web workspace for browsing comics stored on your server, reviewing ComicVine matches, and updating embedded ComicInfo metadata.

## Features

- Browse a mapped comics directory and inspect individual files or a selected folder.
- Read CBZ and CBR archives and preview their covers.
- Group likely related files by series using filename, folder, and embedded metadata evidence.
- Search ComicVine for series and issues, review candidate details, and compare local and provider cover art.
- Read saved ComicVine identifiers from ComicInfo notes and verify them against provider information.
- Edit ComicInfo metadata for individual comics or in bulk.
- Save updated CBZ files with archive validation.
- Convert a CBR to CBZ when saving metadata. The source CBR is removed only after the converted archive has been written and validated.
- Cache provider responses and cover previews in persistent application storage.

## Current scope and limitations

ComicForge is actively developed. The current workflow is user-directed: you choose files or a folder, inspect them, search and review identification candidates, and approve metadata changes.

- Supported input formats: **CBZ and CBR**.
- **CBZ**: inspection, metadata editing, and validated in-place saving.
- **CBR**: inspection and cover preview. Saving metadata creates a validated CBZ and then removes the original CBR. A same-name CBZ prevents conversion.
- **CB7 and other archive formats are not currently supported**.
- ComicVine identification is a guided, manual-review workflow. Candidate preselection and cover comparison assist the decision, but ComicForge does not automatically tag and save an entire library.
- ComicForge edits embedded ComicInfo metadata. It is not a comic reader or library server replacement.

## Install on Unraid

ComicForge runs in a single Docker container. In Unraid, open the **Docker** tab, choose **Add Container**, and configure the following settings.

### Basic settings

| Setting | Value |
|---|---|
| Name | `archive-manager` |
| Repository | `jerrykid480/comicforge:latest` |
| Network Type | `Bridge` |

### Port mapping

| Container Port | Host Port | Purpose |
|---|---:|---|
| `8000` | `8000` | ComicForge web interface |

You can choose a different host port if port 8000 is already in use. Keep the container port set to `8000`.

### Path mappings

Add these two **Path** mappings. Replace the example host paths with the locations used on your Unraid server. The generated Unraid template derives the appdata folder from the GitHub repository name, so this path currently uses `comicforge`.

| Container Path | Example Host Path | Access |
|---|---|---|
| `/comics` | `/mnt/user/Comics` | Read/write |
| `/config` | `/mnt/user/appdata/comicforge` | Read/write |

- **Comics**: Map the folder containing your comic library. Read/write access is required because ComicForge saves metadata and converts CBR files to CBZ.
- **Config**: Stores ComicForge's persistent application data and cache. Keep this mapping so that data survives container updates and recreations.

### User and file permissions

ComicForge runs as a non-root process. The default environment variables are:

| Variable | Default | Purpose |
|---|---:|---|
| `PUID` | `99` | Process user ID, Unraid's `nobody` |
| `PGID` | `100` | Process group ID, Unraid's `users` |
| `UMASK` | `002` | New files and directories are group-writable |

These defaults are intended for typical Unraid shares. The host folder mapped to `/comics` must be writable by the configured user and group. If your comic share uses different ownership, change PUID and PGID to match. You can also change UMASK if you need different permissions for newly created files.

The `/config` mapping must be read/write. At startup, the container prepares `/config/archive-manager` and assigns that application-data directory to the configured user and group. This also makes existing application data from older root-running containers writable. ComicForge does not change ownership of the `/comics` library.

### Environment variable

Add this variable if you want to use ComicVine search and identification:

| Name | Value |
|---|---|
| `COMIC_VINE_API_KEY` | Your ComicVine API key |

The API key is optional for browsing and editing existing metadata. ComicVine features require a valid key.

The generated Unraid template is available as the `unraid-template` artifact in each successful **Application CI** workflow run. Download and use its `my-template.xml` file to get the repository-specific defaults. See [Unraid template generation](unraid/README.md) for details.

### Finish installation

1. Click **Apply** in Unraid to create and start the container.
2. Open `http://UNRAID-IP:8000` in a browser, replacing `UNRAID-IP` with your server's IP address.
3. Open the comics browser and confirm that your mapped library is visible.

When updating ComicForge, use **Check for Updates** on the Unraid Docker tab and then update the container. Your comics and application data remain in their mapped host directories.

**Important:** ComicForge modifies comic archives when you save metadata. CBR saves create a CBZ and remove the original CBR after the new archive has been validated. Keep a separate backup of your comic library.

## Using ComicForge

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

ComicForge reads and writes ComicInfo XML inside comic archives. Metadata changes are staged and the resulting CBZ is checked for archive integrity and readable ComicInfo metadata before the operation is considered successful.

- CBZ updates replace the existing archive only after a staged update has passed validation. A temporary rollback copy is used during the operation and removed after success.
- CBR metadata saves create a new CBZ beside the source. The source CBR is deleted only after the new CBZ has passed validation.
- If a CBZ with the destination name already exists, CBR conversion is stopped and the source is left untouched.
- Archive paths are constrained to the mapped comics directory. Symbolic links are not followed during browsing and inspection.

**Keep a separate backup of your comic library.** ComicForge's temporary rollback handling is not a substitute for a library backup, and successful CBR conversion intentionally replaces the CBR with a CBZ.

## ComicVine

ComicVine is used for series search, issue search, issue details, and metadata retrieval. The API key is read server-side from `COMIC_VINE_API_KEY` and is not sent to the browser. Cover comparison uses ComicInfo cover-page information and perceptual image matching against ComicVine artwork, with versioned image and hash caching, using the original archive image bytes rather than a recompressed preview, while UI previews remain size-bounded. It does not currently read printed text from comic covers; OCR is a separate future feature.

ComicForge caches provider responses to reduce repeat requests and handle provider rate limits more gracefully. ComicVine access is subject to the provider's availability, API limits, and terms.

## Troubleshooting

**The comics folder is empty or unavailable**

- Confirm the host path exists in Unraid.
- Confirm the path is mapped to the container path `/comics`.
- Confirm the comics directory is writable by the configured PUID and PGID.

**Metadata saves fail**

- Confirm the `/comics` mapping is read/write for the configured PUID and PGID, and the `/config` mapping is read/write.
- Check the container logs for archive validation errors.
- Keep a separate backup before making bulk changes.

**ComicVine search is unavailable**

- Confirm `COMIC_VINE_API_KEY` is set to a valid key in the container's environment variables.
- Apply the container configuration again after changing the variable.
- Check the ComicVine provider status in the application and review the container logs.

**A CBR will not convert**

- Confirm the CBR can be read and inspected.
- Confirm there is not already a CBZ with the same base filename in that directory.
- Ensure the comics mapping is writable and enough disk space is available for a temporary converted archive.

ComicForge's goal is to provide careful, reviewable comic identification and metadata management while keeping the comic archive files under the owner's control.
