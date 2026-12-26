# ComicForge

ComicForge is a self-hosted comic archive inspection, identification, and metadata editing application. It provides a web workspace for browsing comics stored on your server, reviewing ComicVine matches, and updating embedded ComicInfo metadata.

## Features

- Browse a mapped comics directory and inspect individual files or a selected folder.
- Read CBZ and CBR archives and preview their covers.
- Group likely related files by series using filename, folder, and embedded metadata evidence.
- Search ComicVine for series and issues, review candidate details, and compare local and provider cover art.
- Read saved ComicVine identifiers from ComicInfo notes and verify them against provider information.
- Edit ComicInfo metadata for individual comics or in bulk.
- Select comics and move them into mapped library folders. Move suggests the last destination used for the saved ComicInfo.xml Series and allows a different folder per comic.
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
- ComicVine identification is a guided, manual-review workflow. Candidate preselection and cover comparison assist the decision, but ComicForge does not automatically tag and save an entire library.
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
10. To move comics, select them in the file list, choose **Move** in the Actions area, review each proposed destination, and use **Choose folder** to override any row. Move uses the saved ComicInfo.xml Series value, so save pending metadata changes when prompted. 

## Metadata and archive safety

ComicForge reads and writes ComicInfo XML inside comic archives. Metadata changes and an optional cover replacement are staged together, and the resulting CBZ is checked for archive integrity and readable ComicInfo metadata before the operation is considered successful. Cover replacement retains the existing cover member's exact archive path and natural-sort position. It is refused when image files span multiple folders or duplicate archive file paths make the target ambiguous.

- CBZ updates replace the existing archive only after a staged update has passed validation. A temporary rollback copy is used during the operation and removed after success.
- CBR metadata saves create a new CBZ beside the source. The source CBR is deleted only after the new CBZ has passed validation.
- If a CBZ with the destination name already exists, CBR conversion is stopped and the source is left untouched.
- Archive paths are constrained to the mapped comics directory. Symbolic links are not followed during browsing and inspection.
- Move never overwrites an existing archive. It uses an atomic no-overwrite hard-link/unlink operation, so source and destination folders must share a filesystem that supports hard links. Its destination history is remembered by saved ComicInfo.xml Series, and moving a comic does not alter its embedded metadata.

## ComicVine

ComicVine is used for series search, issue search, issue details, and metadata retrieval. The API key is read server-side from `COMIC_VINE_API_KEY` and is not sent to the browser. Cover comparison uses ComicInfo cover-page information and perceptual image matching against ComicVine artwork, with versioned image and hash caching, using the original archive image bytes rather than a recompressed preview, while UI previews remain size-bounded. It does not currently read printed text from comic covers; OCR is a separate future feature.

ComicForge caches provider responses to reduce repeat requests and handle provider rate limits more gracefully. ComicVine access is subject to the provider's availability, API limits, and terms.
