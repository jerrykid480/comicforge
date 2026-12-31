# ComicForge

![ComicForge app icon](frontend/public/comicforge-icon-192.png)

ComicForge is a self-hosted comic archive inspection, identification, and metadata editing application. It provides a web workspace for browsing comics stored on your server, reviewing ComicVine matches, and updating embedded ComicInfo metadata.

## Branding

The official ComicForge book mark is stored at `frontend/public/comicforge-icon-192.png`. The application uses it as its browser icon and Apple touch icon, and `frontend/public/manifest.webmanifest` provides the installable app name, theme colors, and icon metadata.

The GitHub repository social preview is configured separately in repository settings and is not changed by files in this repository.

## Features

- Browse a mapped comics directory and inspect individual files or a selected folder.
- Read CBZ and CBR archives and preview their covers.
- Group likely related files by series using filename, folder, and embedded metadata evidence.
- Search ComicVine for series and issues, review candidate details, and compare local and provider cover art.
- Read saved ComicVine identifiers from ComicInfo notes and verify them against provider information.
- Edit ComicInfo metadata for individual comics or in bulk.
- Run background ComicVine identification on selected comics with Auto Run, including a dry-run option and per-comic results.
- Rename selected archives with a configurable filename format and editable, collision-checked previews.
- Use ComicInfo OfficialSeries as an optional filename token with `{officialseries}`.
- Move selected comics into mapped library folders. Move suggests the last destination used for the saved ComicInfo.xml Series and allows a different folder per comic.
- Save updated CBZ files with archive validation.
- Optionally replace the existing front-cover image during the same metadata save, retaining its archive filename and reading-order position.
- Convert a CBR to CBZ when saving metadata. The source CBR is removed only after the converted archive has been written and validated.
- Cache provider responses and cover previews in persistent application storage.

## Current scope and limitations

ComicForge is actively developed. The current workflow is user-directed: you choose files or a folder, inspect them, search and review identification candidates, and approve metadata changes.

- Supported input formats: **CBZ and CBR**.
- **CBZ**: inspection, metadata editing, optional cover replacement during save, and validated in-place saving.
- **CBR**: inspection and cover preview. Saving metadata creates a validated CBZ and then removes the original CBR. A same-name CBZ prevents conversion. Optional cover replacement follows the same conversion transaction.
- **CB7 and other archive formats are not currently supported**.
- Manual Identify provides guided review before applying a match. Auto Run can process a user-selected batch in the background, using the existing identification safeguards. It does not scan the entire mapped library without a user-selected file or folder set.
- ComicForge edits embedded ComicInfo metadata. It is not a comic reader or library server replacement.


## Using ComicForge

1. Open the mapped comics browser.
2. Select one or more CBZ or CBR files, or choose a folder to inspect recursively.
3. Review the extracted ComicInfo fields, archive details, and cover preview.
4. Open identification for a comic to search ComicVine.
5. Choose the series, select an issue, and compare the provider cover with the local cover.
6. Apply the reviewed match to the workspace.
7. Edit metadata individually or select multiple comics for bulk editing.
8. In an individual editor, open Technical & Pages and choose **Replace Cover** to open the cover dialog. Use **Browse Image** to open the file picker, drag and drop an image, or press Ctrl+V / Cmd+V anywhere in the open Replace Cover dialog to paste an image from the clipboard. No preliminary click or focus action is required. Closing the dialog keeps the selected replacement; use Remove pending replacement to clear it.
9. Save the changes.
10. To run Auto Run, select comics, open **Auto Run**, choose Normal Run or Dry Run, review the options, and start the job. Results remain available in Activity Center.
11. To rename or move comics, select them and open the corresponding workspace from navigation. Review the preview and conflicts before starting. Move uses the saved ComicInfo.xml Series value, so save pending metadata changes when prompted. Use **Choose folder** to override an individual destination. 

## Metadata and archive safety

ComicForge reads and writes ComicInfo XML inside comic archives. Metadata changes and an optional cover replacement are staged together, and the resulting CBZ is checked for archive integrity and readable ComicInfo metadata before the operation is considered successful. Cover replacement retains the existing cover member's exact archive path and natural-sort position. It is refused when image files span multiple folders or duplicate archive file paths make the target ambiguous.

- Notes comparison ignores changes to the generated ComicForge provenance timestamp, but detects changes to the ComicForge version and other Notes content.

- CBZ updates replace the existing archive only after a staged update has passed validation. A temporary rollback copy is used during the operation and removed after success.
- CBR metadata saves create a new CBZ beside the source. The source CBR is deleted only after the new CBZ has passed validation.
- If a CBZ with the destination name already exists, CBR conversion is stopped and the source is left untouched.
- Archive paths are constrained to the mapped comics directory. Symbolic links are not followed during browsing and inspection.
- Move never overwrites an existing archive. It uses an atomic no-overwrite hard-link/unlink operation, so source and destination folders must share a filesystem that supports hard links. Its destination history is remembered by saved ComicInfo.xml Series, and moving a comic does not alter its embedded metadata.

## ComicVine

ComicVine is used for series search, issue search, issue details, and metadata retrieval. The API key is read server-side from `COMIC_VINE_API_KEY` and is not sent to the browser. Cover comparison uses ComicInfo cover-page information and perceptual image matching against ComicVine artwork, with versioned image and hash caching, using the original archive image bytes rather than a recompressed preview, while UI previews remain size-bounded. It does not currently read printed text from comic covers; OCR is a separate future feature.

ComicForge caches provider responses to reduce repeat requests and handle provider rate limits more gracefully. ComicVine access is subject to the provider's availability, API limits, and terms.

## Backend dependency maintenance

The backend supports Python 3.15 and newer. Runtime and development dependencies are declared in `backend/pyproject.toml`, with exact resolved versions recorded in `backend/uv.lock`. Docker and CI use uv 0.10.0 and locked installs. When changing dependencies, update `pyproject.toml`, regenerate the lock with `uv lock --project backend`, and commit both files.

## Developer and project documentation

- [Architecture and developer guide](ARCHITECTURE.md): current runtime, APIs, services, archive handling, and workflows.
- [Project status](PROJECT_STATUS.md): verified baseline and current outstanding work.
- [Roadmap](ROADMAP.md): approved direction and optional research, without historical implementation diaries.
- [Decisions](DECISIONS.md): behavior and constraints to preserve.
- [Code review](CODE_REVIEW.md): current engineering research findings and review boundaries.
- [Data model](docs/DATA_MODEL.md): persistent storage ownership and ComicRecord lifecycle.
- [Development workflow](DEVELOPMENT_WORKFLOW.md): branch, CI, review, and release requirements.
- [Changelog](CHANGELOG.md): user-visible changes from merged, verified PRs.
