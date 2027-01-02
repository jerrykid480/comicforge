# ComicForge Architecture and Developer Guide

**Current baseline:** `main` at `ffb59c210ac209cbd6beaf67403ca4e37bd93985` (2027-01-02).  
**Purpose:** Describe the current implemented system. Source code and current CI are authoritative when implementation details change.

## 1. System overview

The root URL (`/`) serves the primary ComicForge workspace presentation. It uses the shared `AppContent` state, existing workspace handlers, mapped-file APIs, and backend operations. Production layout styles are scoped under `.app-shell` in `frontend/src/styles.css`. The header places an icon-only hamburger at the left, Activity Center in the horizontal center, and the app name with API connection status at the right on desktop and mobile. The hamburger opens a fixed, viewport-height side drawer containing only top-level workspaces and a pinned Settings action; there is no Home destination or Home workspace. File selection remains available through the existing file-selection drawer. Desktop mode requires both at least 681 CSS pixels of width and more than 500 CSS pixels of height; shorter landscape viewports retain the narrow single-workspace layout and slide-out file drawer. The drawer is rendered through a portal attached to `document.body`, outside the app's transformed/layout containers, so fixed positioning and full-viewport sizing remain reliable on narrow screens. The drawer scrolls independently and is not clipped by the header or narrow viewport. Workspace-specific actions render within the active workspace. Pages remains reachable from Edit and is not a global navigation destination. The file list continues to open files from mapped directories and retains its existing selection and paging behavior. No library search/filter is introduced. The former redesign-specific route and presentation directory have been removed; `/` is the sole application entry point.

Auto Run, Bulk Edit, Rename, and Move occupy the active workspace as direct surfaces, without an outer detail-modal card or workspace-closing X. Auto Run, Bulk Edit, and Rename share Edit's outer three-section structure: workspace action bar, information section, and workspace-specific main content. The information section uses the orange eyebrow label and an accessible information button to reveal explanatory text. It is a non-landmark container nested within the named workspace region, avoiding a duplicate region landmark with the same accessible name. The metadata panel is the single vertical scroll owner for Auto Run, Bulk Edit, and Rename on desktop and narrow screens, matching Edit. Their action bar, information section, and main content scroll together, while inner configuration, field-list, and filename-preview content expands naturally without nested vertical scrollers. Auto Run retains its two-column desktop layout and stacked narrow layout. Bulk Edit retains its field-group tabs. Move retains its existing destination-list scroll behavior. The separate filename formatter, destination folder picker, and confirmation prompts remain real dialogs.

ComicForge is a single-container, self-hosted web application for inspecting comic archives, identifying issues with ComicVine, editing embedded ComicInfo metadata, and running background identification jobs.

- Backend: Python 3.15, FastAPI, Pydantic, SQLite, Pillow, lxml/defusedxml, and rarfile with 7-Zip support for RAR archives.
- Frontend: React, TypeScript, Vite, and Lucide icons.
- Production serves the compiled frontend from FastAPI's `frontend-dist` directory.
- The normal browser workflow uses mapped files under `/comics`. The browser does not upload the library.
- Persistent application data lives under `/config`.
- The application listens on port 8000 in the container.
- ComicVine credentials are supplied through the `COMIC_VINE_API_KEY` environment variable, not the browser or application preferences.

Application-owned data is stored in `/config/settings.sqlite3`: preferences (`app_settings`), confirmed ComicVine series history (`comicvine_series`), remembered Move destinations (`series_move_destinations`), and persistent ComicVine request history (`comicvine_request_history`). PR #373 centralizes these schemas in `services/application_database.py`; the application database initializer creates the tables and indexes, while ordinary history connections perform no DDL. The provider cache at `/config/cache/application.sqlite3` owns only `cache_meta` and `cache_entries`. The application does not read or import the former `/config/settings.json` file.

The primary runtime is intentionally simple: one API process, one in-process sequential Auto Run worker, SQLite persistence, and one mapped comic-library directory.

## Backend dependency management

The backend uses `backend/pyproject.toml` as its sole dependency declaration and commits `backend/uv.lock` as the universal resolved dependency graph. Python 3.15 is the declared minimum, matching the Docker runtime and CI matrix. uv 0.10.0 is pinned in both build and CI paths.

- Docker installs production dependencies with `uv sync --locked --no-dev --no-install-project` (the container prepends `/app/.venv/bin` to `PATH`)..
- CI installs the development extra with `uv sync --locked --project backend --extra dev --no-install-project`, then adds `backend/.venv/bin` to the CI `PATH`..
- Both locked sync commands fail if the lock no longer matches project metadata.
- `backend/requirements.txt` is retired to avoid a second independently resolved runtime dependency list.

To update backend dependencies, edit the runtime or `dev` extra in `backend/pyproject.toml`, run `uv lock --project backend`, review the resolved changes, and commit both files. Verify with `uv lock --check --project backend`. Do not hand-edit `uv.lock` or restore a separately maintained requirements file.

## ComicVine request scheduling

Uncached outbound requests pass through `services/comicvine_rate_limiter.py`. The scheduler applies the ComicTagger-observed custom-key budgets of 10 requests per 10 seconds and 200 per hour independently to normalized ComicVine resource endpoints (`search`, `issues`, `volume`, and `issue`). The 10/10-second burst setting is a compatibility target observed in ComicTagger, not a published ComicVine guarantee. HTTP 420/429 responses continue to use the existing retry/backoff path.

Reservations are committed atomically to `comicvine_request_history` in `/config/settings.sqlite3` before the HTTP request, so concurrent ComicForge workers and process restarts share the same local budget. The API key is represented only by a SHA-256 credential identity, never stored in plaintext. Failed outbound attempts remain counted because the provider may have received them. Cache hits and coalesced requests do not reserve another slot. The history table is durable application state and is not part of disposable provider-cache cleanup.

The status endpoint exposes the active in-process wait. Manual Identify polls that status while busy, and Auto Run records a wait message through its existing progress/activity callback. ComicForge cannot account for requests made by other applications using the same API key, so provider throttling and retry handling remain necessary.

## Shared identification and metadata comparison

`services/identification_engine.py` owns ComicVine provider orchestration, saved-ID verification, cover verification, volume/issue searches, and cross-volume orchestration. `api/providers.py` retains request validation, HTTP routes, and translation of application errors into HTTP responses. Auto Run calls the identification engine directly and no longer imports API route functions. Manual Identify continues through the API. Both execution paths use `services/identification_workflow.py` for shared series/issue selection and metadata proposal rules, while retaining their distinct interactive and durable-job lifecycles.

The manual Identify modal's Stage 3 **Use this match** action calls `/api/providers/comicvine/issue-metadata` to validate the selected issue/volume and build a metadata proposal. That explicit action records the selected volume in `comicvine_series` history after ID/relationship validation, before optional issue-detail enrichment. It does not save the archive or write ComicInfo.xml. Generic issue metadata lookups and candidate browsing do not record history. The later metadata-save path retains its existing history write for successful archive-save workflows.

`services/metadata_comparison.py` owns Auto Run proposal comparison, Notes provenance normalization, and construction of the final metadata update set. It preserves populated baseline values when a proposal is blank, ignores only ComicForge-generated version/timestamp differences in Notes, and separately reports filename-derived values that must still be written. The frontend's `compareComicRecord()` derives pending state and field indicators from the ComicRecord baseline/current values. Saving sends the complete current record through the normal metadata-save API; the backend canonicalizes and serializes that payload. The frontend does not call a separate metadata-comparison endpoint before save.

The Rename Settings live example calls `POST /api/comics/rename-example`, which renders fixed sample metadata through the same `_rename_target` formatter used by rename preview and apply. Rename preview and apply accept optional per-source `filename_overrides` containing filename stems only. The backend retains the original archive extension and revalidates every manual stem, duplicate destination, and existing-file conflict during both preview and apply. Overrides are transient to the current preview and do not change the saved filename format.

## ComicVine cover matching

ComicVine cover verification extracts the archive's ComicInfo-aware front cover once through `extract_cover_image_bytes(page_index=0)`. It computes the existing image transformations for that single cover, including border/spread handling and contrast normalization. Interior archive pages are not hashed for ComicVine matching.

The matcher compares those local transformations against the issue's primary `image` entry only. ComicVine issue `associated_images` gallery entries are not used because the issue API does not expose that gallery. The `original_url`, `medium_url`, and `small_url` fields are resolution alternatives for the same primary image: lower resolutions are tried only if downloading the preferred URL fails, not to expand a weak comparison. Strong/probable thresholds, inconclusive and strong-mismatch outcomes, and saved-ID evidence rules remain unchanged. The provider image/hash cache uses a versioned key so matcher changes do not reuse stale algorithm records.

Local front-cover fingerprints are stored separately in the bounded SQLite cache under `local_cover_fingerprint`, with a 30-day TTL. The cache key is a SHA-256 digest of the normalized resolved path and lightweight file identity/change metadata (device, inode, size, modification time, and change time), plus a fingerprint algorithm version. The cached payload contains only page index, transformation labels, and the three 64-bit hashes, not image bytes. A fingerprint is written only when the file metadata is unchanged across extraction and hashing. Normal file edits or replacements produce a new key; old entries expire after 30 days or can be removed by clearing that cache category. As with other metadata fingerprints, deliberately preserving all recorded filesystem metadata while changing file contents is outside the invalidation guarantee.

## ComicForge-owned OfficialSeries extension

ComicForge supports one explicit non-standard XML element, `<OfficialSeries>`, represented in application metadata as `official_series`. It stores the official series title used for ComicVine searches independently of the standard `Series` value. The Metadata Editor exposes it through the edit control beside Series; it is intentionally excluded from Bulk Edit. The copy icon sits beside that edit control only while the Official Series editor is expanded, and copies the current Series draft without saving.

The pinned upstream ComicInfo v2.0 XSD is not modified. Validation removes only a single, plain-text `OfficialSeries` child from the parsed validation copy before applying the pinned XSD. Duplicate or nested extension elements are rejected. The original serialized XML retains the extension. All other unknown XML remains subject to the existing discard/reject behavior.

Manual Identify and Auto Run choose the trimmed `official_series` value first and fall back to `series`. The persistent `comicvine_match_to_official_series` application preference controls where an accepted ComicVine match is proposed: OFF (default) updates standard `series`; ON leaves `series` unchanged and updates `official_series`. The preference is stored in `/config/settings.sqlite3`, exposed under Settings → Inspection, and applied by the shared identification metadata builder for Manual Identify and Auto Run. The default is OFF for existing and new installations.

## Shared application contract

`services/app_contract.py` owns the backend-defined bulk operation limit, rename defaults and padding choices, and Auto Run job/item lifecycle states. `GET /api/app-contract` exposes those values to the frontend. The frontend's `shared/appContract.ts` loads the contract once and retains a static fallback for startup or API-loading failures. The fallback mirrors the backend defaults only for offline startup; runtime UI behavior uses the loaded contract when available.

`services/job_contract.py` owns the job and item status sets used by the durable job database constraints and worker validation. The frontend uses the corresponding contract values for Activity Center classification and typed item statuses. Workspace menu action IDs remain frontend-owned in `navigation/menuOptionLibrary.ts`.

Rename settings, preview/example requests, and rename execution share the same padding choices and validator. Issue and volume defaults remain 3 and 2 digits; accepted values are 0, 2, 3, 4, and 5. The API rejects 1 consistently. For numeric issue ranges, configured issue padding applies only to the first number and preserves the range endpoint, for example `7-14` becomes `007-14`.

Both cover-preview ETags and local cover-hash cache keys use `services/file_fingerprint.py`, which records device, inode, size, modification time, and change time without reading archive contents. The local cover-cache key version changes when the key representation changes.

## Metadata field contract

`services/metadata_contract.py` is the canonical application-level registry for supported ComicInfo fields, XML tag mappings, editor groups, control types, enumerated options, and scalar validation constraints. Both metadata editors load the same cached frontend contract from `GET /api/comics/metadata-fields`. The ComicInfo serializer derives its writable and recognized extension tag maps and scalar validation from that registry. The pinned ComicInfo v2.0 XSD remains authoritative for XML structure and final document validation. Computed PageCount is read-only and is not offered as an editable field.

## 2. Runtime and API map

### Application startup

`backend/archive_manager/main.py` creates the FastAPI application, registers routers, serves the built frontend, and owns the application lifespan.

At startup it:
1. Cleans expired/oversized cache entries.
2. Creates the durable Auto Run job store.
3. Creates and starts the single background job worker.
4. Runs job-history cleanup.
5. Starts cache maintenance every 6 hours and job-history maintenance every 24 hours.

On shutdown it stops the worker and cancels the maintenance tasks. If the process stops while an item is running, the job store's startup recovery handles the interrupted item on the next start.

### API route groups

| Route | Responsibility |
|---|---|
| `GET /api/health`, `GET /api/status` | Health and product/version/schema information |
| `GET /api/app-contract` | Backend-owned bulk limits, rename defaults/validation choices, and Auto Run lifecycle values |
| `GET /api/files` | Paginated browsing of the mapped library |
| `GET /api/comics/discover-folder` | Create or page through a recursive folder-discovery snapshot |
| `POST /api/comics/inspect-mapped` | Inspect selected mapped CBZ/CBR files |
| `POST /api/comics/inspect-folder` | Inspect up to 100 comics in a folder |
| `GET /api/comics/metadata-fields` | Canonical metadata field, editor group, option, and validation contract |
| `POST /api/comics/save-metadata` | Validate and save ComicInfo metadata |
| `POST /api/comics/delete-tags` | Remove embedded ComicInfo metadata |
| `POST /api/comics/rename-preview`, `POST /api/comics/rename` | Preview and apply collision-checked archive renames |
| `POST /api/comics/move-preview`, `POST /api/comics/move` | Preview and apply collision-checked moves using saved ComicInfo.xml Series destination history |
| `GET /api/comics/cover-preview`, `GET /api/comics/cover-lightbox` | Separate thumbnail and high-resolution cover endpoints |
| `POST /api/providers/comicvine/search` | Search and rank ComicVine series volumes |
| `POST /api/providers/comicvine/issues` | Load and rank issue records |
| `POST /api/providers/comicvine/issue-metadata` | Retrieve full issue metadata and credits |
| `GET /api/providers/comicvine/status` | Provider configuration and usage information |
| `POST /api/jobs` | Create a durable Auto Run job |
| `GET /api/jobs`, `GET /api/jobs/{id}` | List jobs or return a consistent full job snapshot and event cursor |
| `GET /api/jobs/{id}/updates`, `GET /api/jobs/{id}/events` | Read bounded event pages after a cursor; updates include only changed item records |
| `POST /api/jobs/{id}/items/{item_id}/retry` | Retry one failed item with a fresh baseline |
| `GET /api/cache`, `POST /api/cache/cleanup`, `DELETE /api/cache`, `DELETE /api/cache/{category}` | Cache statistics, cleanup, and category clearing |
| `GET /api/settings`, `PUT /api/settings` | Persistent application preferences, including the Auto Migration toggle |
| `POST /api/comics/repair-metadata` | Explicitly repair one CBZ after the user chooses Repair now |


### Replace Cover modal

The Technical & Pages tab opens a dedicated Replace Cover modal. While the modal is open, a temporary document-level paste listener accepts clipboard image files regardless of which element has focus. The drop area accepts drag-and-drop, and the separate Browse Image button opens the file picker. All three input methods set the same pending `File`, which remains staged for the existing metadata-save transaction. The listener is removed when the modal closes, and the modal does not write the archive until the user saves metadata.

### Series-based Move

The Move work area uses the existing selected-comic set. The backend reopens each archive and reads the saved ComicInfo.xml `Series` value. The normal inspector may fill missing fields from filenames for editor convenience, so Move explicitly rejects `series` when it appears in `filename_derived_fields`, and also requires `metadata_source == "ComicInfo.xml"`. It does not infer identity from the filename or the current folder.

Move destination history lives in `series_move_destinations` in `/config/settings.sqlite3`. It is separate from provider cache entries, so cache expiry, cleanup, and schema resets do not erase remembered destinations. Lookup uses trim, whitespace collapse, and case-folding while retaining punctuation and words. A selection's remembered destinations are loaded in one SQLite query.

The preview is read-only. Apply rebuilds the preview while holding the existing archive write lock, checks mapped-root confinement, symlinks, existing target names, and duplicate targets, then performs same-filesystem no-overwrite hard-link/unlink moves. The destination link is created atomically, so a file that appears after preview is not overwritten. If a later move fails, completed moves are rolled back in reverse order where possible. Both folders must share a filesystem, and the mapped filesystem must support hard links; unsupported filesystems fail safely. Only after the filesystem operation succeeds is destination history updated. If the same normalized Series has conflicting target folders in one operation, its existing history is retained. The archive bytes and ComicInfo.xml are not modified. The frontend moves the corresponding IndexedDB page-name record with `movePageNames`. A per-comic manual destination override exists only while that comic remains selected: deselecting it removes the override, and reselecting it rebuilds the preview from saved XML Series and remembered destination history. There is no separate clear-override action in the row.

The separate `POST /inspect` upload endpoint in `api/comics.py` is not the primary mapped-library UI flow.

### Backend module guide

| Module | Responsibility |
|---|---|
| `api/files.py` | Library browsing, discovery, metadata save/delete, cover endpoints, request validation, and HTTP response handling |
| `api/providers.py` | ComicVine request models, HTTP routes, and application-error response mapping |
| `api/jobs.py` | Durable job creation, listing, item retry, and progress event endpoints |
| `api/cache.py`, `api/settings.py` | Cache and preference endpoints |
| `services/application_errors.py` | Framework-independent application errors mapped to HTTP responses at the FastAPI boundary |
| `services/mapped_paths.py` | Resolve relative paths inside the configured comic root and reject traversal/symlinks |
| `services/comic_inspection.py` | Inspect mapped archives and apply the existing safe legacy/duplicate metadata repair workflow |
| `services/rename.py`, `services/move.py` | Rename and Move previews, validation, filesystem operations, and operation-specific rollback |
| `services/identification_engine.py` | ComicVine identification orchestration, saved-ID/cover verification, candidate evidence, and issue retrieval |
| `services/archive_safety.py` | Validate archive member names, symlinks, entry counts, and declared expansion costs |
| `services/archive_inspector.py` | Read CBZ/CBR metadata, page order, cover candidates, and cover images |
| `services/metadata_contract.py` | Canonical metadata field IDs, labels, XML mappings, editor groups, options, and scalar validation rules |
| `services/comicinfo_xml.py`, `comicinfo_schema.py` | Parse, normalize, and validate ComicInfo v2.0 XML using the contract and pinned XSD |
| `services/cbz_writer.py` | Stage CBZ updates, CBR-to-CBZ conversion, duplicate ComicInfo repair, and archive integrity checks |
| `services/metadata_save.py` | Serialize application archive writes, install staged files, verify saved metadata, and handle rollback |
| `services/legacy_metadata.py` | Import supported legacy metadata formats into ComicInfo |
| `services/comicvine.py` | ComicVine HTTP client, request throttling, response limits, retries, request coalescing, and provider cache use |
| `services/candidate_ranking.py` | Explainable series-volume ranking and publisher/format evidence |
| `services/text_matching.py` | Unicode-aware title/series matching keys and shared issue-number normalization; Move stored identity remains separately conservative |
| `services/identification_matching.py` | Conservative automatic series and issue selection rules |
| `services/identification_workflow.py` | Shared series/issue selection adapters, metadata proposal construction, and single-record provenance generation for manual identification and Auto Run |
| `services/cover_hash.py`, `cover_matching.py` | Local/provider cover fingerprints and verification |
| `services/filename_parser.py` | Filename metadata readings and alternate interpretations |
| `services/series_grouping.py` | Group inspected files by likely series |
| `services/collection_candidate_evidence.py`, `collected_edition_numbering.py` | Compare collected-edition issue ranges and counts |
| `services/comicvine_notes.py`, `identification_history.py` | Read saved ComicVine IDs/provenance and retain confirmed series history |
| `services/auto_run_processor.py` | Backend Auto Run pipeline using service-layer inspection, identification, metadata comparison, and save operations; it does not import API routes |
| `services/job_store.py`, `job_worker.py` | SQLite job persistence, claiming, recovery, sequential processing, and retention |
| `services/cache.py`, `cache_store.py`, `discovery_store.py` | Shared cache instance, SQLite cache implementation, and short-lived directory snapshots |
| `services/app_settings.py`, `storage_paths.py` | SQLite-backed preferences and canonical persistent paths |

### Frontend module guide

- `src/main.tsx`: React entry point.
- `src/App.tsx`: primary application orchestrator. It owns library browsing, selection, editor navigation, identification sessions, settings, rename and Move navigation, pending drafts, active-job reconnection, and responsive workspace behavior.
- `src/MoveWorkspace.tsx`: Move preview/apply work area, per-comic destination overrides, and mapped-folder selection.
- `src/MetadataEditor.tsx`: single-comic metadata and page editing, proposals, save, clear, discard, and ComicInfo deletion.
- `src/BulkMetadataEditor.tsx`: sequential per-comic bulk metadata updates.
- `src/AutoRunModal.tsx`: current Auto Run job, polling, live item activity, saved-item updates, and selection removal.
- `src/activity/ActivityCenter.tsx` and `ActivityContext.tsx`: the Activity Center separates live session operations, recent session-only notifications, and durable Auto Run history. Auto Run summaries are refreshed from the server (up to 100 records per request), include all active/queued jobs plus only the most recent finished job, include per-outcome counts, and load individual comic results from the existing job snapshot endpoint when expanded. Expanded outcomes reuse the active Auto Run status-label styling, and the count cards filter results within the selected job without another API request after its snapshot is loaded.
- `src/ConfirmDialog.tsx`: shared accessible confirmation dialog.
- `src/shared/comicVineApi.ts`: typed frontend wrappers for ComicVine API routes.
- `src/shared/inspectionStore.ts`: browser IndexedDB storage for page-name data.
- `src/shared/metadataFields.ts`, `comicTypes.ts`, `batchProcessing.ts`, and `productProvenance.ts`: shared field definitions, types, sequential batch helper, and display-only Notes normalization for dirty-state comparison.
- `src/styles.css`: global application styling.

The expanded cover lightbox closes from its close button, the Escape key, or a click on empty space outside the cover image. Click handling is attached to both the backdrop and the dialog's empty area, while clicks on the image itself do not close the viewer.

The frontend is intentionally not split into a large component tree yet. `App.tsx` is a large stateful orchestrator, so changes to navigation, selection, and pending metadata need careful regression review.

## 3. Archive handling and data integrity

### Supported formats

- CBZ and CBR are supported for inspection.
- CBZ is the native writable format.
- Saving metadata to a CBR converts it to CBZ, validates the new archive, and only then removes the original CBR.
- Deleting ComicInfo from a CBR also produces a CBZ without ComicInfo and removes the original only after successful validation.
- CB7 and other archive types are not supported.

### CBR-to-CBZ conversion

CBR metadata saves first inspect the RAR member listing with `rarfile` and apply the existing archive safety checks. Conversion then prefers a single `bsdtar`/libarchive pass into a disposable temporary CBZ, with ZIP compression set to stored and a UTF-8 locale. ComicInfo is read from that temporary CBZ and patched there with the existing `zipremove` raw-record compaction approach, avoiding a separate metadata read from the source RAR. Each conversion attempt performs exactly one full ZIP CRC scan and one CBZ inspection after metadata patching. That single validation pass checks readable updated ComicInfo, page names, natural reading order, and page count before the staged CBZ can be installed.

If libarchive is unavailable, times out, rejects the RAR, or produces output that fails validation, ComicForge deletes the temporary output and retries with the existing `rarfile`/7-Zip conversion path. The fallback output receives the same single full CRC scan and inspection. The original CBR remains untouched until the caller installs the fully validated staged CBZ. The Docker image intentionally keeps 7-Zip for inspection and fallback, adds `bsdtar` from Debian's `libarchive-tools` package, and sets `LANG` and `LC_ALL` to `C.UTF-8`.

### Archive safety limits

The current default archive limits in `archive_safety.py` are:

- 10,000 entries per archive.
- 2 GiB maximum declared uncompressed size for one member.
- 20 GiB maximum declared total uncompressed size.
- Maximum declared compression ratio of 1,000:1.
- Reject absolute paths, drive-qualified paths, traversal members, NUL names, and symbolic links.

ComicInfo XML is limited to 2 MiB. Cover source members are limited to 32 MiB and 50 million pixels. Provider cover downloads are separately bounded in the cover-matching code. The lightbox image is separately generated and bounded to 2,400 pixels.

### Inspection and explicit CBZ metadata repair

Mapped CBZ inspection is read-only when the persistent Auto Migration setting is Off (the default). If it detects supported legacy embedded metadata or duplicate ComicInfo.xml entries, it returns a preview and marks the result as requiring repair. The frontend presents Repair now, Open without repair, and Enable Auto Migration.

Legacy sources include ComicBookInfo in the ZIP comment, MetronInfo, CoMet, and ACBF. Existing ComicInfo values take precedence and missing values are filled from recognized legacy sources. Repair migrates the existing information into the current ComicInfo v2.0 standard. After the generated ComicInfo file has been staged and validated, all recognized legacy metadata members, including MetronInfo, and the ComicBookInfo ZIP comment are removed from the replacement archive. The source formats remain listed in the migration result for provenance. Open without repair uses the existing embedded metadata and leaves the archive unchanged.

When duplicate ComicInfo.xml entries exist, read-only inspection uses the newest entry for its preview. Explicit repair keeps the newest entry by ZIP timestamp, with the later archive entry winning a timestamp tie, normalizes it to root-level `ComicInfo.xml`, and removes the other copies.

Enable Auto Migration turns on the setting for future inspections and does not repair the comic that triggered the prompt. When Auto Migration is On, inspection automatically applies supported legacy migration and duplicate repair, then includes the completed repairs in its inspection result. Legacy migration streams retained archive members in bounded 1 MiB chunks. CBZ metadata saves, duplicate ComicInfo repair, and ComicInfo deletion use a bounded 4 MiB archive copy followed by ZIP-record compaction, then append or remove ComicInfo without decompressing comic pages. Metadata-only patch validation checks archive structure and unchanged non-ComicInfo member records without a full CRC scan; explicit integrity validation and CBR conversions retain full CRC checks.

### ComicInfo XML policy

- The repository carries a pinned ComicInfo v2.0 XSD.
- XML parsing rejects unsafe DTD/entity input.
- Saves normalize the supported ComicInfo fields and validate the generated XML.
- Unknown XML metadata preservation was explicitly rejected by the project owner. Do not add preservation of arbitrary unknown elements or root attributes without a new decision.
- The current serializer does not preserve unsupported/draft extension fields such as GTIN and StoryArcNumber.

### Write behavior

- Application archive writes are serialized through `archive_write_lock()`.
- CBZ metadata writes and ComicInfo deletion are staged in the same directory using copy-and-patch ZIP record compaction. The original is retained for rollback by hard link where supported, with same-directory rename as the fallback. Metadata-only patches avoid a full CRC scan because page payload records are unchanged. Explicit integrity validation and CBR conversions still perform full CRC validation.
- CBR writes stage a new CBZ and verify it before deleting the source CBR.
- Rename preview checks destination collisions. The apply route rechecks before renaming and attempts rollback if a multi-file operation fails.
- There is no long-term backup archive retained after a successful metadata save.
- The application lock coordinates ComicForge operations only. It cannot lock out external tools modifying the same library.

## 4. ComicVine identification model

Identification is evidence-based and intentionally conservative. Candidate scores are ranking points, not probabilities.

### Shared identification and metadata proposal

The backend is the single source of truth for automatic series selection, issue selection, cross-volume resolution, and identified ComicInfo metadata construction. The provider search responses include the backend's automatic-selection result so the manual UI does not repeat those decisions in TypeScript. Auto Run calls the same backend selection service directly. The shared service builds the metadata fallback/enrichment result and one fresh ComicForge provenance record.

Manual identification and Auto Run remain separate execution paths by design: manual identification presents the proposal for user review, while Auto Run retains its durable job lifecycle and applies a successful result without a review step. They must not maintain separate matching thresholds, evidence precedence, metadata fallback rules, or provenance generation. Both save through the same `metadata_save.save_comic_metadata` archive-write service; the manual API endpoint and Auto Run worker are callers of that shared service.

On a successful identification save, the Notes proposal is exactly one new ComicForge provenance record and replaces the complete previous Notes value. This intentionally discards older scraper provenance and user-authored Notes. Manual identification changes Notes only if the user accepts that field proposal; Auto Run writes Notes only as part of a successful metadata save. Unmatched results and Dry Run do not write.

### Series selection

1. Read saved ComicVine Issue/Volume IDs and provenance from Notes.
2. Resolve saved IDs through ComicVine.
3. Verify the saved series title, publisher evidence, issue number/year where available, and local cover.
4. A saved ID is trusted as a shortcut only after verification. A cover mismatch triggers a broader search rather than silently trusting the stored ID.
5. Search candidate volumes using series/title and available metadata. Filename readings can provide alternate search clues when enabled.
6. Rank candidates with explicit evidence for title, format, publisher, year, and confirmed history. Sort the suggested candidates by their displayed score in descending order across all search interpretations; filename provenance does not override score order. Retain filename candidate IDs for the existing deep-search automatic-selection rules.
7. If a saved volume resolves but fails verification, expose it separately before the ranked suggestions as the first manual-review choice, with its cover and failure reason. Keep it out of the ranked candidate list and exclude it from automatic selection.
8. Automatic series selection requires supported title evidence, no publisher/year conflict, a score of at least 50, and a lead of at least 15 points over the next candidate. Ambiguous candidates remain for manual selection.

Stage 1 presents two independent search interactions. **Re-search** sends a new request to ComicVine using the editable series query. The adjacent funnel button opens a local result-filter popover; its search field filters the already loaded ordinary candidates live across series name, publisher, year, issue count, ComicVine ID, score, and evidence text. Filtering does not call the provider, reorder candidates, or alter scores. The failed previously tagged candidate remains separate and visible regardless of the filter. Dismissing the popover clears its query.

### Stage One query field preference

The SQLite setting `comicvine_search_include_title` defaults to `true` and controls the initial manual query composition before the request reaches the backend. When enabled, the frontend builds the query from Series plus Issue title; when disabled, it builds the query from Series only. That selected query is sent as `query` and shown in the Stage 1 search field. The Title value remains separately available as metadata for candidate matching and ranking evidence. The magnifying-glass control immediately before Identify exposes this preference without occupying a metadata field.

The initial request also supplies a provider-query override built from the selected query plus the existing Year rule. This prevents the backend query builder from silently adding Issue title again when the preference is disabled. The selected `query` remains the input for saved-ID verification, confirmed-series history, relevance filtering, scoring and sorting, while the Title metadata remains available to the existing matching logic. Alternate filename and format searches use the established query builder. Manual Re-search continues to use its existing query construction and does not inherit a one-time initial-search override.

Auto Run snapshots the same persisted setting into durable job options when queued, so every comic in that run uses one consistent preference. The processor applies the preference to its provider query while retaining its existing Series query and Title metadata inputs. Older queued jobs without a snapshot use the current setting.

Year has no independent preference. Its query behavior is restored to the pre-PR #328 implementation: Year is appended only when the request includes an Issue title. The setting is stored in SQLite, saves immediately, and defaults to enabled. It is not part of the metadata draft or ComicInfo save payload.

### Issue selection

- A unique verified saved Issue ID has priority.
- Collected editions can use contained issue-range or issue-count evidence, with cover corroboration where available.
- Ordinary issues use normalized issue-number matching and local/provider cover verification.
- Ambiguous matches and cover mismatches are not auto-selected.
- When a series is ambiguous, the UI and Auto Run can compare issue/year/cover evidence across a bounded set of likely volumes.
- The user reviews the selected series and issue before a manual identification is applied.

### Confirmed series history

Confirmed ComicVine volume associations are stored in the application database for up to 365 days of inactivity. When the comic has no publisher value, a consistent publisher across confirmed history can act as a ranking preference. Conflicting history is treated as ambiguous. History is a preference, not a filter that removes alternate publishers.

### ComicVine client behavior

The service throttles requests globally, coalesces identical in-flight requests, caches provider responses, bounds response size, and retries transient failures. The API key remains server-side. Provider image hosts and redirects are allowlisted by the cover-matching service.

The expanded cover comparison ranks the strongest qualifying result first: a comparison meeting all three existing strong thresholds takes precedence, followed by one meeting the existing probable thresholds. Combined hash distance ranks candidates only within the selected confidence tier. If neither tier has a qualifying comparison, the lowest-distance result remains the diagnostic basis for the existing strong-mismatch or inconclusive decision.

## 5. Auto Run lifecycle

Finished-job history retains only the newest terminal run. The Activity Center uses the regular job list, which includes active/queued work plus that one finished run. There is no startup missed-completion endpoint or popup. If the browser is closed, the backend job continues and its result remains available in Activity Center history when the user returns.


Auto Run is a durable backend job, not a browser-only loop.

1. The frontend submits selected relative paths, starting metadata snapshots, and options.
2. The API validates the paths and captures file fingerprints.
3. The job and items are persisted in `/config/jobs/jobs.sqlite3`.
4. One in-process worker claims jobs and processes items sequentially.
5. Each item uses the same conservative ComicVine matching pipeline.
6. Dry Run reports proposed changes without writing archives.
7. A normal run checks the archive fingerprint again before saving. If the file changed after queueing or during identification, the item fails without applying stale changes.
8. Each successful save returns fresh inspection data. Unmatched and failed items remain distinguishable.

Auto Run fingerprints include the file's device, inode, size, modification time in nanoseconds, and change time in nanoseconds. Device/inode detects path replacement even when size and modification time are preserved; change time detects ordinary in-place writes whose modification time is restored. This is a lightweight filesystem-identity/change fingerprint, not a cryptographic content hash. Filesystems that do not provide meaningful inode or change-time values offer weaker protection. No full-archive hashing is performed, avoiding an additional read of potentially multi-gigabyte comics.

### Restart and retry behavior

- On startup, an item left in the running state is marked failed for review, and its job is requeued.
- Remaining pending items can continue.
- The interrupted item is not blindly replayed.
- Retrying a failed item re-inspects the current archive and captures a fresh snapshot/fingerprint. It does not reuse the old starting snapshot.
- Closing the browser does not cancel a job. The backend worker continues while the container is running.
- There is no user-facing cancel endpoint in the current API.

### History and events

- Finished jobs are retained for 30 days, with a maximum of one finished job.
- Active and queued jobs are exempt from finished-job cleanup and remain visible alongside the one most recent finished job.
- The job-list API returns all active/queued jobs plus only the newest finished job, so older runs are not shown even before the daily cleanup physically removes their records.
- The store retains at most 2,000 events per job, enforcing the cap as each event is appended. Periodic cleanup remains responsible for finished-job age/count retention and database maintenance.
- The Auto Run UI loads a consistent full item snapshot once, then polls the incremental updates endpoint every 1.5 seconds. Per-file status labels shown in the Selected Files list are transient workspace indicators and are cleared when the user leaves the Auto Run workspace; durable results remain in Activity Center history. Dry Run is the default mode whenever the Auto Run workspace is opened, with Normal Run available as an explicit choice. Dry Run Changes proposals are also handed into Edit's existing path-keyed Identify proposal state, where the normal per-field Use match controls allow review. These proposals and their field selections survive workspace/comic switching in the current app session; they are not a separate persistence layer across browser restarts.
- Each update response is limited to 200 events and includes only item records referenced by those events. A next-event cursor allows the client to drain backlogs in bounded pages.
- If a client cursor predates retained event history, the API requests a full snapshot resynchronization rather than silently skipping item changes.
- Auto Run progress events are persisted in SQLite.
- The Activity Center is the history surface. The Auto Run screen is for the current run only. The Activity Center lists every running operation, including a running Auto Run, in its Active operations section with its current message, elapsed time, and progress percentage/bar. Finished Auto Run jobs appear separately in Auto Run history, which shows saved, unchanged, unmatched, failed, and skipped counts and loads per-comic results on demand from `GET /api/jobs/{job_id}`. Outcome labels reuse the Auto Run workspace's compact status-label styling. Each outcome count is a button that filters the expanded result list for that job; **Show all** clears the filter. Filtering is client-side against the already-loaded snapshot and does not alter durable job history or issue additional requests. The Activity Center does not show aggregate Running, Completed, or Needs attention counters at the top. The job-list endpoint includes aggregate per-outcome counts and is limited to 100 records, returning at most one finished job plus active/queued jobs. Ordinary operation notifications remain browser-session-only and can be dismissed or cleared without affecting durable Auto Run history. Refreshing replaces the Auto Run portion with the server's current snapshot, so stale local copies cannot override backend state.

### Browser-closed completion

Closing the browser does not cancel Auto Run. No popup or startup recovery request is shown when a job finishes while the browser is closed. Durable results remain in the Activity Center and can be reviewed when the user returns.

## 6. Bulk editing, renaming, and editor state

- Single-comic metadata drafts are held in frontend state until saved, rejected, or discarded.
- Auto Run Dry Run Changes proposals are applied to the existing per-comic ComicRecord through the shared edit operation. The proposal updates selected scalar fields while preserving unrelated edits, Page records, and staged cover state. The shared ComicRecord comparison drives pending-save highlighting and Save eligibility across workspaces. The Changes label remains a transient Auto Run workspace indicator; the durable job result remains in Auto Run history.
- The unsaved-metadata warning applies to navigation and bulk edit/rename selection as implemented, but must not block Auto Run. This is an explicit owner decision.
- Bulk Edit applies only fields selected in the bulk editor. A selected blank value means clear that field and requires confirmation. Unselected fields remain unchanged.
- Bulk Edit processes comics sequentially, with each comic saved independently. It is not a durable backend job and is not a single all-or-nothing transaction.
- Rename uses a preview followed by a separate apply request. The backend currently accepts at most 500 paths per request.
- The folder-inspection endpoint inspects at most 500 comics in one call and reports truncation. Folder discovery and browsing use paginated snapshots. The Open Files picker reuses a browse snapshot only for pagination; opening the picker again, pressing Refresh, or returning to Comics root must request a fresh snapshot so newly added, removed, or moved entries appear.
- Browser page-name data is stored in IndexedDB and is moved when a comic is renamed.

## 7. Persistent storage map

All server-side persistent data is rooted under `/config`.

| Location | Contents | Retention/behavior |
|---|---|---|
| `/config/settings.sqlite3` | Application preferences, ComicVine series history, and Move destination history | `app_settings`, `comicvine_series`, and `series_move_destinations`. PR #373 centralizes their schema initialization in `services/application_database.py`. |
| `/config/cache/application.sqlite3` | Provider/cover cache | Contains only `cache_entries` and `cache_meta`. Durable ComicVine and Move history belongs to `/config/settings.sqlite3`. PR #373 implements this ownership correction. |
| `/config/cache/discovery.sqlite3` | Browse and recursive-discovery snapshots | 10-minute inactivity TTL; maximum 4 browse sessions and 4 discovery sessions |
| `/config/jobs/jobs.sqlite3` | Durable jobs, job items, snapshots, results, and events | Finished-job retention: 30 days and one job; active/queued jobs exempt |
| Browser IndexedDB | Cached page-name data keyed by comic path | Browser-local, not part of the server backup |

Cache category defaults:

| Category | TTL |
|---|---:|
| `series_search` | 7 days |
| `series_metadata` | 365 days |
| `issue_metadata` | 365 days |
| `provider_response` | 30 days |
| `cover_thumbnail` | 30 days |
| `cover_lightbox` | 30 days |

The Settings cache-clearing controls delete cache-entry rows. They do not delete confirmed-series history, Move destination history, application preferences, job data, discovery snapshots, or browser IndexedDB. The two durable history tables now live in the application database, structurally separate from provider cache eviction.

Cache cleanup runs at startup and every 6 hours. Job cleanup runs at startup and every 24 hours. Discovery snapshots are purged as discovery/browse operations access the store.

## Database ownership and lifecycle

The current implementation has four backend SQLite files and one browser IndexedDB database. Their paths and initialization behavior are described in [docs/DATA_MODEL.md](docs/DATA_MODEL.md).

At the PR #372 baseline, durable ComicVine series history (`comicvine_series`) and remembered Move destinations (`series_move_destinations`) shared `/config/cache/application.sqlite3` with disposable provider cache entries. PR #373 moves both history tables to `/config/settings.sqlite3`, alongside `app_settings`, while preserving all existing paths. The provider cache owns only `cache_meta` and `cache_entries`. Jobs and Discovery remain separate databases; browser page-name data remains in IndexedDB.

The owner has approved implementation using a fresh Docker `/config` and does not need old user data retained. No copy-forward migration is included. PR #373 implements the ownership move without changing retention, normalization, transaction, or API behavior.

`services/database.py` centralizes only the common SQLite connection defaults: `sqlite3.connect(path, timeout=30)`, `sqlite3.Row`, and `PRAGMA busy_timeout=30000`. Each owning store retains its own path selection, schema initialization, and additional PRAGMAs. Jobs retains WAL, foreign keys, and `synchronous=FULL`; Discovery retains WAL and foreign keys; provider cache configures incremental auto-vacuum before enabling WAL. PR #378 corrected the earlier initialization order and added coverage for fresh and existing WAL databases. The owner verified the deployed cache database reports `PRAGMA auto_vacuum=2` (INCREMENTAL). Application WAL remains enabled during schema initialization. Locks, connection lifetimes, transaction scopes, and explicit `BEGIN IMMEDIATE` operations remain local to their stores. The helper does not create directories, run DDL, manage transactions, or close connections.

## 8. Deployment and CI

### Container contract

- `/comics` is the mapped library mount.
- `/config` is required and must be a mounted persistent directory. The entrypoint verifies the mount.
- Default container identity is UID 99, GID 100, umask 0002, configurable with `PUID`, `PGID`, and `UMASK`.
- The app needs appropriate write permissions on the comic library for metadata saves, deletes, and renames.
- The current product direction does not require login for the single-user trusted-LAN deployment. This means anyone who can reach the app port can invoke its write operations. Keep the port on a trusted network or protect it with network controls.

### Docker tags

The current workflow resolves the application version from the latest reachable Git tag matching `v*`.

- Pushes to `main` publish the `develop` Docker tag.
- Manually dispatched workflow runs publish the `latest` tag.
- Pull-request builds load a local image and run the Docker runtime smoke test.
- The post-merge push workflow publishes the image but skips that PR-only smoke-test step.

### CI workflow

The Application CI workflow checks repository integrity, branding, backend tests, frontend tests/build, Compose configuration, and Docker build/publish. A change-detection job skips the Docker job when a push or pull request changes only Markdown files, files under `docs/`, or files under `.github/`; application, dependency, Docker, and other build-context changes still run it. Manual workflow dispatch always runs the Docker job. The repository, branding, backend, frontend, and Compose checks continue to run for documentation-only changes. The Docker job depends on change detection and all five validation jobs.

The frontend test command runs the Node regression suites for identification matching and product provenance, followed by the Playwright browser regression suite and TypeScript/Vite production build. Playwright tests cover Auto Migration settings persistence, unsaved-metadata selection protection, Bulk Edit clear-field confirmation, rename preview/confirmation, and verify startup does not request the removed latest-finished endpoint or show a browser-closed completion popup. API responses are mocked so the browser suite does not depend on ComicVine or an external comic library.

### Main branch ruleset

The active `Protect Main` ruleset requires pull requests and prevents non-fast-forward updates, but its required status-check list is currently empty. Therefore GitHub does not enforce CI completion as a merge prerequisite. Do not rely on GitHub native Auto-merge to wait for CI until required checks are configured. Continue to inspect the actual PR checks and follow [DEVELOPMENT_WORKFLOW.md](DEVELOPMENT_WORKFLOW.md).

## 9. Important owner decisions

- Do not require login for the current single-user LAN deployment without new approval.
- Do not preserve arbitrary unknown ComicInfo XML elements or root attributes.
- Keep Auto Run history in the Activity Center, not on the Auto Run screen.
- Do not show a popup for Auto Run completion that occurs while the browser is closed. Keep durable results in Activity Center history, active-run reconnection, and the in-session completion UI.
- Unsaved metadata warnings must not interfere with Auto Run.
- ComicInfo save and deletion activities use the same display pattern: show the operation title and progress bar without a redundant changing progress message, then show the resulting archive path on success. Do not display the comic path while the operation is still running.
- The editor lightbox uses a separately cached high-resolution cover endpoint, not an enlarged thumbnail.
- Preserve explicitly rejected proposals recorded in [DECISIONS.md](DECISIONS.md). In particular, the exact scope of a previously rejected step 3 has not yet been recovered.

## 10. Where to look first for common changes

| Change area | Start with |
|---|---|
| Archive inspection or safety | `archive_inspector.py`, `archive_safety.py`, `mapped_paths.py`, related backend tests |
| ComicInfo serialization/schema | `comicinfo_xml.py`, schema files, `comicinfo_schema.py`, `test_comicinfo_xml.py` |
| Metadata save/delete/CBR conversion | `metadata_save.py`, `cbz_writer.py`, `files.py`, save/delete/writer tests |
| ComicVine search/ranking | `services/identification_engine.py`, `api/providers.py`, `comicvine.py`, `candidate_ranking.py`, `identification_matching.py` |
| Cover verification | `cover_hash.py`, `cover_matching.py`, archive inspector tests |
| Auto Run/recovery/history | `auto_run_processor.py`, `job_store.py`, `job_worker.py`, `api/jobs.py`, `AutoRunModal.tsx` |
| Activity Center | `ActivityContext.tsx`, `ActivityCenter.tsx`, `App.tsx` |
| Bulk edit | `BulkMetadataEditor.tsx`, `batchProcessing.ts`, `MetadataEditor.tsx` |
| Rename | `services/rename.py`, `api/files.py`, rename tests |
| Persistent settings/cache | `app_settings.py`, `cache_store.py`, `discovery_store.py`, `storage_paths.py` |
| Product identity | `branding.json`, `product_identity.py`, and identity tests |

Before changing behavior, read the relevant tests and [DECISIONS.md](DECISIONS.md). Record new decisions and update the relevant documentation in the same PR as the code change.


## Optional cover replacement in metadata save

The individual Metadata Editor can stage a replacement cover together with ComicInfo metadata. The normal JSON save endpoint and its behavior remain unchanged. A separate multipart endpoint accepts the replacement image and delegates to the existing serialized save_comic_metadata transaction with replace_cover=True.

The optional writer lives in services/cbz_writer.py as stage_cbz_cover_replacement. It retains the existing cover member path and natural-sort slot, removes the prior ZIP record through the existing zipremove repacking dependency, writes the replacement under the same name, and updates only Page dimension/size attributes already present for that image. The staged archive is reinspected, the replacement member is read back and compared byte-for-byte, and the existing save transaction performs its normal archive checks before installation. CBZ replacement does not add a full CRC scan of every unchanged page, preserving the existing copy-and-patch performance model; CBR conversion retains its full validation path. The existing metadata-save rollback and CBR-to-CBZ conversion flow remain responsible for installation and source preservation.

The first implementation refuses duplicate file paths and image sets spread across multiple archive folders. These are explicit safety boundaries, not automatic flattening or path-repair behavior. The frontend keeps the selected File in its pending metadata draft so changing editor sections does not silently discard the replacement.

Removal boundary: remove the multipart route, the optional replace_cover and replacement_cover parameters and branch in metadata_save.py, stage_cbz_cover_replacement and its copy-patch options in cbz_writer.py, the cover UI/state in MetadataEditor.tsx, the coverEntry prop in App.tsx, and the focused tests. The ordinary metadata-save path remains the default and must continue to pass its existing regression tests.


## Move workspace completion lifecycle

`MoveWorkspace` keeps successful move results in a local completed-results list, separate from the active preview rows driven by the shared bulk selection. `App.tsx` removes successfully moved source paths from the inspected results that populate the Selected Files list, then retains only backend-reported unchanged paths in `bulkSelection`. It transfers browser page-name storage to each destination path. The Move workspace separately retains the visible Moved result and final path for the current workspace session. Do not rewrite a moved row to the destination path in Selected Files, because that would let a later click reintroduce a comic whose source location no longer exists. Manual destination selection remains on active rows for comics without a saved destination.


### Move activity results

Successful Move operations attach the moved comic names, final paths, and destination folders to their session activity entry. Activity Center renders that entry as a collapsed disclosure row, matching Auto Run's expand/collapse interaction. The result list is held in the existing session-only activity state and does not introduce a second persisted move-history store.

## CI workflow and browser test setup

The Application CI workflow validates repository integrity, branding, backend tests, frontend identification tests, Playwright browser workflows, frontend build, Compose configuration, and the Docker image. Pull requests build and smoke-test the Docker image; successful pushes to `main` publish the image and update its Docker Hub description. The push workflow remains enabled, so direct main-branch updates still receive validation.

The frontend installs its pinned `@playwright/test` runner separately after `npm ci`, without modifying the frontend package manifest or lockfile. CI caches `~/.cache/ms-playwright` using the runner OS and Playwright version. Chromium system dependencies are installed on every fresh runner; the browser download is skipped only when the matching browser cache is restored.


## Shared archive-entry rules

`services/archive_entries.py` is the canonical location for interpreting archive member names and classifying ComicInfo and page-image entries. It provides slash-normalized `PurePosixPath` interpretation, root-level macOS `__MACOSX/` filtering, case-insensitive ComicInfo basename detection, supported image-page filtering for ZIP and RAR entry protocols, and the public natural-sort key.

This module intentionally does not replace `archive_safety.py`. Archive safety rejects unsafe member names, symbolic links, and excessive declared resource use; archive-entry helpers classify entries after the safety check. It also does not own archive extraction, staging, validation, or installation. Those operations remain in the existing inspector, writer, migration, and metadata-save services.

Phase 2 consolidation was completed in PR #371. The behavior contract is unchanged: mixed slash interpretation, case-insensitive ComicInfo basename matching, the existing root-level case-sensitive `__MACOSX/` exclusion, the existing image extension set, and the established natural ordering are preserved.


## Production navigation and redesign integration

The approved responsive navigation is implemented in the frontend layer, not the backend. `frontend/src/navigation/menuOptionLibrary.ts` owns canonical option IDs, labels, icons, action IDs and the shared Main ordering. `frontend/src/navigation/menuActionRegistry.ts` binds those stable action IDs to existing React application handlers; it does not implement domain operations. The renderer presents the same active context menu on desktop and mobile. Main uses the shared Edit, Auto Run, Bulk Edit, Rename and Move order, with a width-measured capacity that adapts to the actual navigation area on desktop and mobile; Edit and Edit Tags contexts also render the same options at both viewport sizes. Remaining options appear in a generated More control with both icon and text label. The Actions mode and duplicate file-toolbar Actions/Start controls are retired. Backend APIs and services remain authoritative for mapped-folder access, archive operations, ComicVine, jobs, metadata writes, rename/move, settings and cache operations. The production redesign is complete. See `docs/REDESIGN_MIGRATION.md` for its concise completion record. PR #433 delivered the initial shared navigation; this follow-up replaces its fixed visible-option counts with measured width fitting.


## Unified pending metadata changes

Manual Edit changes and accepted Auto Run Dry Run proposals update the same per-comic `ComicRecord`. A Dry Run proposal is applied to the current record, preserving unrelated edits, the complete Page list, and staged cover state. Pending status and field indicators derive from the record's current metadata compared with its inspection baseline through the shared ComicRecord comparison. There is no separate path-keyed pending metadata store. The Selected Files row, Save/Save All eligibility, workspace guards, and Metadata Editor consume that shared comparison. Identify match state remains context for match review, not a second pending-state source. Rows with pending metadata display a compact `Changes` status label in the Selected Files list instead of a green row highlight. Auto Run's per-file outcome labels use the same shared status-label styling, with the current run outcome taking precedence so a row never shows duplicate labels.


### Batch workspace scrolling

Auto Run, Bulk Edit, and Rename use the metadata panel as their single vertical scroll owner, matching Edit. Their action bar, information section, and main workspace content remain in normal document flow inside that panel. Workspace content expands naturally instead of creating nested vertical scroll regions. Auto Run keeps its two-column desktop layout and stacked narrow layout; Bulk Edit keeps its field-group tabs; Rename keeps its filename preview and formatter action. Move is excluded and retains its existing destination-list scrolling.


### Redesigned Activity Center ComicVine usage

The primary Activity Center includes a ComicVine provider usage panel. Its status endpoint reports the limiter's rolling-hour limits and request counts from the persistent `comicvine_request_history` table, scoped to the configured API credential. The Volume bar uses the greater of the independent `search` and `volume` bucket counts; the Issue bar uses the greater of `issues` and `issue`. This displays the most constrained endpoint in each family without incorrectly summing separate quota buckets.

While Auto Run's ComicVine limiter has an active wait, the panel replaces both bars with a countdown derived from that wait. Non-Auto Run ComicVine requests do not trigger the paused display. The panel polls the status endpoint while the Activity Center is open and decrements the displayed timer locally between refreshes. The panel is part of the root Activity Center.


## Shared batch workspace layout and scrolling

Auto Run, Bulk Edit, and Rename use the shared `WorkspaceInformationHeader` immediately below the workspace action bar. The section follows Edit's heading treatment: an orange eyebrow label, consistent inset and divider, and an information icon that reveals workspace-specific explanatory text on demand. The outer three-section structure and vertical scroll ownership are shared. The metadata panel is the sole vertical scroll container for all three workspaces on desktop and narrow screens, matching Edit. The workspace action bar, information section, and main content scroll together. Auto Run's configuration and activity columns, Bulk Edit's active field group, and Rename's filename preview expand naturally without nested vertical scroll containers. Auto Run retains its two-column desktop layout and stacked narrow layout; Bulk Edit retains its tabs; Rename retains its filename formatter action. Move remains outside this change and retains its existing destination-list scroll container.
