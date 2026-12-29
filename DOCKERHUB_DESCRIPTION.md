# ComicForge

ComicForge is a self-hosted comic archive inspection, identification, and metadata editing application. It provides a web workspace for browsing comics stored on your server, reviewing ComicVine matches, and updating embedded ComicInfo metadata.

## Features

- Browse a mapped comics directory and inspect individual files or a selected folder.
- Read CBZ and CBR archives and preview their covers.
- Group likely related files by series using filename, folder, and embedded metadata evidence.
- Search ComicVine for series and issues, review candidate details, and compare local and provider cover art.
- Read saved ComicVine identifiers from ComicInfo notes and verify them against provider information.
- Edit ComicInfo metadata for individual comics or in bulk.
- Run background ComicVine identification on selected comics with Auto Run and per-comic results.
- Rename selected archives with configurable, collision-checked previews.
- Move selected comics into mapped library folders using saved Series-based destination history.
- Save updated CBZ files with archive validation.
- Convert a CBR to CBZ when saving metadata. The source CBR is removed only after the converted archive has been written and validated.
- Cache provider responses and cover previews in persistent application storage.

## Current scope and limitations

ComicForge is actively developed. The current workflow is user-directed: you choose files or a folder, inspect them, search and review identification candidates, and approve metadata changes.

- Supported input formats: **CBZ and CBR**.
- **CBZ**: inspection, metadata editing, and validated in-place saving.
- **CBR**: inspection and cover preview. Saving metadata creates a validated CBZ and then removes the original CBR. A same-name CBZ prevents conversion.
- **CB7 and other archive formats are not currently supported**.
- Manual Identify provides guided review; Auto Run processes a user-selected batch in the background with the existing identification safeguards. ComicForge does not scan the entire mapped library without a user-selected file or folder set.
- ComicForge edits embedded ComicInfo metadata. It is not a comic reader or library server replacement.

## Install on Unraid

ComicForge runs in a single Docker container. In Unraid, open the **Docker** tab, choose **Add Container**, and configure the following settings.

### Basic settings

| Setting | Value |
|---|---|
| Name | `ComicForge` |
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

### Environment variable

Add this variable if you want to use ComicVine search and identification:

| Name | Value |
|---|---|
| `COMIC_VINE_API_KEY` | Your ComicVine API key |

The API key is optional if you are manually editing existing metadata. ComicVine features require a valid key.

**Important:** ComicForge modifies comic archives when you save metadata. CBR saves create a CBZ and remove the original CBR after the new archive has been validated. Keep a separate backup of your comic library.

## Using ComicForge

1. Open the mapped comics browser.
2. Select one or more CBZ or CBR files, or choose a folder to inspect recursively.
3. Review the extracted ComicInfo fields, archive details, and cover preview.
4. Open identification for a comic to search ComicVine.
5. Choose the series, select an issue, and compare the provider cover with the local cover.
6. Apply the reviewed match to the workspace.
7. Edit metadata individually or select multiple comics for bulk editing.
8. Save the changes. 

## Metadata and archive safety

ComicForge reads and writes ComicInfo XML inside comic archives. Metadata changes are staged and the resulting CBZ is checked for archive integrity and readable ComicInfo metadata before the operation is considered successful.

- CBZ updates replace the existing archive only after a staged update has passed validation. A temporary rollback copy is used during the operation and removed after success.
- CBR metadata saves create a new CBZ beside the source. The source CBR is deleted only after the new CBZ has passed validation.
- If a CBZ with the destination name already exists, CBR conversion is stopped and the source is left untouched.
- Archive paths are constrained to the mapped comics directory. Symbolic links are not followed during browsing and inspection.

## ComicVine

ComicVine is used for series search, issue search, issue details, and metadata retrieval. The API key is read server-side from `COMIC_VINE_API_KEY` and is not sent to the browser. Cover comparison uses ComicInfo cover-page information and perceptual image matching against ComicVine artwork, with versioned image and hash caching, using the original archive image bytes rather than a recompressed preview, while UI previews remain size-bounded. It does not currently read printed text from comic covers; OCR is a separate future feature.

ComicForge caches provider responses to reduce repeat requests and handle provider rate limits more gracefully. ComicVine access is subject to the provider's availability, API limits, and terms.
