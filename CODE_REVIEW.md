# Post-upgrade engineering review and implementation record

**Original review:** 2026-12-27. The findings below preserve the evidence and decisions from that review; they are historical unless explicitly updated by a later implementation record.

**Original review baseline:** `main` at `7253463983e5ad625d40c625c31c1fed3fb407b2`. At that time, the open PR list was empty. The frontend dependency graph was locked in `frontend/package-lock.json`; backend dependencies used compatible version ranges without a committed lock file.

**Current repository verification:** `main` is at `11e5368490256e6bf7f4004a593452d5b65a8fa2`. Post-merge Application CI run [#52643373172](https://github.com/jerrykid480/comicforge/actions/runs/52643373172) completed successfully on that commit after PR #523. The actual image deployed by the owner cannot be established from repository state alone.

## ComicInfo save reconstruction review, 2026-12-27

**Priority: High, correctness**

The reported CBZ save failure exposed a mismatch between the documented clean-save contract and the serializer implementation. The previous serializer parsed the source XML and mutated/reused recognized elements in place. It removed unsupported elements and attributes, but retained supported elements with their original tag spelling and nested structure. That allowed a legacy lowercase `<writer>` to reach the pinned v2.0 schema validator and fail.

**Approved correction in PR #410:** This established canonical XML reconstruction and schema validation, but the save service still merged source archive metadata with submitted updates. The 2026-12-29 source-of-truth correction supersedes that merge behavior. Normal saving now serializes the complete editor state only; reading source XML remains limited to inspection and inspection-time legacy migration.

PR #410 coverage verified case-insensitive legacy fields, canonical tree reconstruction, source-only structure removal, and page normalization; it also rejected duplicate recognized fields during save. The 2026-12-29 correction supersedes that last behavior: inspection resolves duplicate legacy values into the editor state, and the subsequent value-only save must not reject them. Full backend and application CI results are required before merge.

## Findings

### 1. Runtime and CI version coverage do not fully align

**Priority: High**

- `backend/pyproject.toml` declares `requires-python = ">=3.11"`.
- Backend CI now runs the complete test suite on Python 3.15 only, matching the Docker runtime.
- The Docker runtime is based on `python:3.15-slim-trixie`.
- Frontend CI runs on Node 26 only, matching the Docker frontend build stage (`node:26-alpine`).
- The Docker smoke test checks startup, health, storage ownership, and frontend assets; the separate backend CI job runs the full test suite under Python 3.15.
- Frontend production build, unit tests, mocked Playwright workflows, and full-stack Playwright integration all run on Node 26.

Python 3.15 and Node 26 are the application runtimes used by the Docker image. References: [Python version status](https://devguide.python.org/versions/), [Python 3.15 release](https://docs.python.org/3.15/whatsnew/3.15.html), and [Node.js release schedule](https://github.com/nodejs/Release#release-schedule).

**Decisions implemented:** Backend tests run only on Python 3.15, matching the Docker runtime. The former Python 3.11 and 3.12 backend legs were removed, and branding validation also uses Python 3.15. Frontend CI runs only on Node 26, matching the Docker build stage. The Node 22 leg was removed without removing any test suite: all frontend tests and both browser configurations run in the single Node 26 job. `backend/pyproject.toml` still declares `requires-python = ">=3.11"`; this packaging compatibility declaration remains unchanged and does not mean CI verifies those older versions. Node 22 compatibility is no longer tested by CI.

### 2. Perceptual-hash calculation repeats expensive cosine evaluations

**Priority: Medium**

In `backend/archive_manager/services/cover_hash.py`, `_dct_low_frequency_hash()` calculates 64 low-frequency coefficients from a 32 by 32 pixel image. The innermost loops call `math.cos()` for each horizontal sample, resulting in 65,536 cosine evaluations per pHash. The cosine basis values depend only on the fixed sample positions and coefficient indices, so they can be precomputed and reused.

**Isolated benchmark:** I reproduced the current calculation with a synthetic 32 by 32 pixel input and compared it with the same summation order using precomputed cosine tables. Median time over 15 samples of five calculations each was approximately 10.7 ms per hash for the current form and 4.6 ms for the precomputed form. The 64 output bits were identical for the benchmark input and 50 additional randomized 32 by 32 inputs.

This is a microbenchmark of the DCT kernel, not a measured ComicForge identification-time improvement. It excludes archive I/O, Pillow decoding, transformations, caching, provider requests, and the rest of the identification workflow.

**Recommendation:** A focused precomputation change is promising and does not require a new dependency. Before implementation, add fixed regression vectors from current production behavior and compare hashes bit-for-bit. Then benchmark complete cover extraction and identification using representative local comics, including cold-cache and warm-cache cases. Do not change existing hash thresholds or identity rules as part of this optimization.

### 3. Cover transformation generation can retain substantial full-resolution image memory

**Priority: Medium**

The cover hash path accepts images up to 50 million pixels. `compute_cover_hash_variant_details()` retains the base image and any border-cropped, spread-cropped, and contrast-normalized variants in a list. Each variant is then passed to `compute_cover_hashes()`, which copies and normalizes the image before reducing it to hash dimensions. At the upper pixel limit, several full-resolution RGB or grayscale buffers can coexist during one identification request.

This is a code-level peak-memory risk, not evidence of a production out-of-memory failure. Typical comic covers are much smaller, and the existing local fingerprint cache avoids repeating the work on unchanged files.

**Recommendation:** Measure peak resident memory for typical covers and near-limit images, including concurrent identification requests. If the results justify a change, create and hash transformations sequentially and release each temporary image as soon as its hash is captured. Preserve the current pixel and byte safety limits and prove the hash outputs remain identical.

### 4. Cache cleanup and LRU updates may create avoidable SQLite write work at scale

**Priority: Medium**

In `CacheStore`, every successful `_put()` calls `cleanup()`. Cleanup deletes expired entries and calculates total payload size with `SUM(length(payload))`; if the size limit is exceeded, it orders entries by last access and evicts as needed. Every cache hit also updates `accessed_at`, so reads perform a SQLite write to maintain exact LRU ordering.

These choices maintain the existing expiry and 1 GiB cache bound. The concern is potential scan and write-lock overhead as entry count and concurrent activity grow. No production bottleneck has been measured.

**Recommendation:** Benchmark cache hits and inserts at representative entry counts and payload sizes, with concurrent readers and writers. If cleanup cost is material, consider a bounded cleanup interval while retaining an explicit size check before or after writes that could exceed the cap. If access timestamp writes dominate, evaluate a safe coalescing strategy without silently weakening LRU semantics. Preserve TTLs, the cache size limit, cache categories, and database ownership.

### 5. Real CBR conversion coverage remains incomplete

**Priority: Medium**

The repository has a genuine RAR5 fixture, but it contains generic binary members and tests archive recognition and entry enumeration only. The real-fixture suite does not exercise image extraction or metadata parsing from that RAR5 file. CBR conversion tests in `test_cbz_writer.py` use mocked RAR readers and mocked `bsdtar` behavior. No genuine RAR3 or RAR4 conversion fixture was found.

The conversion implementation has meaningful safeguards: it validates the source entries, checks page names and order, tests ZIP CRCs, inspects converted ComicInfo, and retains a 7-Zip-backed fallback. Those checks are valuable, but mocks do not prove compatibility with real archive variants or external utility behavior.

The roadmap already identifies real-world CBR performance benchmarks and RAR3/RAR4 coverage as outstanding follow-up work.

**Recommendation:** Add small, legally distributable or synthetic real RAR3, RAR4, and RAR5 fixtures containing image pages and ComicInfo metadata. Exercise the actual `bsdtar` fast path and the actual 7-Zip fallback in container CI, including Unicode filenames, page ordering, and byte/content preservation. Benchmark representative large CBR files before making speed claims.

### 6. Browser tests do not currently exercise the real frontend/backend pair

**Priority: Medium**

The 33 Playwright tests in `frontend/e2e/workflows.spec.mjs` intercept and mock `/api/**` requests. They provide valuable browser-level coverage for navigation, metadata editing, identification proposals, Move, Rename, Activity Center, and mobile behavior. Backend tests separately cover API and service behavior. The Docker smoke test checks health and static frontend assets.

There is not currently a small browser test that starts the real application stack and verifies a complete user workflow across the browser, API, filesystem, and archive.

**Recommendation:** Add one or two focused full-stack smoke tests using the existing synthetic comic fixture. A useful workflow would browse and inspect a comic, save a metadata change, then verify the resulting archive metadata and returned inspection state. Keep the existing mocked Playwright suite for broad, fast UI regression coverage.

### 7. Backend dependency resolution is less reproducible than the frontend

**Priority: Medium**

The frontend commits an npm lockfile with exact resolved versions. Backend dependencies are specified as version ranges in both `pyproject.toml` and `requirements.txt`. CI installs the editable project and development extras from `pyproject.toml`; Docker installs runtime packages from `requirements.txt`. The two runtime dependency lists currently agree, but there is no committed backend lock or constraints file fixing the resolved graph.

As a result, two builds from the same source revision can resolve different compatible backend patch or minor releases at different times.

**Recommendation:** Decide whether reproducible backend builds are a project requirement. If yes, introduce a generated lock or constraints file and make CI and Docker consume the same resolved runtime dependency set. Keep Dependabot able to update that file. Do not hand-pin arbitrary versions without checking Python 3.15 wheel availability and the supported Python matrix.

### 8. Cover-extraction docstring no longer describes identification behavior

**Status: Resolved.**

Updated the `extract_cover_image_bytes()` docstring to state that the first eight ordered image pages are available for preview selection, while ComicVine identification requests only `page_index=0` and hashes the ComicInfo-aware front cover. Existing nonzero page-selection behavior and preview tests are preserved.

## Review conclusions

- The dependency upgrades are on supported release lines. No specific dependency-induced production defect was established by this source review.
- The most important immediate improvement is to test the backend on its Python 3.15 runtime and the frontend browser/unit suites on the Node 26 build runtime.
- The most promising isolated optimization is precomputing the pHash cosine basis. Its measured kernel improvement must not be presented as an end-to-end ComicForge speedup until a full workflow benchmark confirms it.
- CBR real-format coverage and complete frontend/backend integration coverage are more valuable than broad code modernization.
- The current SQLite ownership boundaries, archive write staging/validation, ComicVine rate scheduler, front-cover-only identification policy, and local fingerprint cache should be preserved.
- `frontend/src/App.tsx` is large, but file size alone is not evidence that a rewrite or component split would improve correctness or performance. No broad refactor is recommended from this review.
- No changes to cover-match thresholds, series qualification, saved ComicVine identity verification, archive formats, cache retention, or database transaction boundaries are proposed.

**Approval boundary:** This report records research findings only. Each proposed change requires owner approval, a focused PR, regression coverage, full diff review, and corresponding project documentation. No application implementation is authorized by this review.

---

## ComicVine persistent request scheduler (PR #403, merged)

**Observed cause:** The ComicVine client used one process-wide lock and a fixed one-second gap for every uncached request, regardless of resource. That serialized unrelated endpoints and did not model the separate burst and hourly windows used by ComicTagger for a personal key.

**Chosen approach:** Replace fixed spacing with an atomic SQLite reservation service in the durable application database. Use 10 requests per 10 seconds and 200 per hour for each normalized endpoint/resource and hashed credential identity. Strip item IDs from singular `volume/{id}` and `issue/{id}` endpoints. Commit a reservation before the network attempt, including attempts that later fail. Cache hits and coalesced misses bypass reservation because they do not issue a second HTTP request. Retain the existing provider response cache, retry logic, and exponential/Retry-After backoff.

**Tradeoffs and boundaries:** The 10/10-second burst is observed ComicTagger configuration, not a guaranteed official ComicVine threshold. Persisted usage covers only ComicForge processes using this settings database; other applications sharing the API key remain invisible. The scheduler therefore does not replace provider-throttle handling. Requests may use available burst capacity without a global one-second serialization delay.

**User feedback:** The ComicVine status API reports the active process wait. Manual Identify polls it while an identification request is busy. Auto Run forwards the scheduler wait message through its existing progress callback into durable item activity.

**Regression coverage:** The limiter tests cover the tenth/eleventh request boundary, hourly limit and restart persistence, resource and credential isolation, item-ID normalization, and concurrent reservation safety. Client integration tests verify that cache hits do not reserve another slot and failed outbound attempts remain counted. PR Application CI run #1932 passed all seven jobs: 554 backend tests, frontend identification tests/build, 33 browser tests, repository integrity, Compose and branding validation, Docker build, and Docker smoke test. Post-merge Application CI run #1933 passed all seven jobs and built/published the Docker image; the push-event Docker smoke test was skipped by workflow design. No measured ComicTagger comparison is claimed yet.

---

## Manual Rename filename overrides and Official Series copy-control placement (approved 2026-12-27)

**Rename design:** Keep the existing metadata formatter as the default proposal. Allow editing only the filename stem on each preview row, with the source archive extension displayed separately and retained by the backend. Keep edits local to the active preview, carry them through Refresh preview and Apply rename, and do not mutate the saved filename format. The backend validates the override path set, rejects empty names, traversal/separators, control characters, invalid filename characters, trailing dots/spaces, and overlong stems, then performs the existing duplicate-target and existing-file checks. Apply rebuilds the preview under the archive write lock, so it does not trust stale frontend validation.

**Series copy control:** Render the Copy Series icon beside the Series edit pencil only when the Official Series editor is expanded. Keep the field collapsed by default and preserve the existing behavior of copying the current Series draft without saving.

**Regression coverage:** Backend tests cover manual override preview and apply, extension preservation, archive-content preservation, existing destination conflicts, duplicate destinations, and invalid names. Playwright covers manual editing, refresh persistence, apply payload, and copy-icon visibility/placement.

**Review boundary:** The override is a filename stem, not a path or extension. The backend remains authoritative for filesystem safety and collision detection. No archive contents, metadata, or saved filename-format preferences are changed by preview editing.

---

## Provider cache incremental auto-vacuum initialization and cleanup

**Root cause and correction in PR #378:** `CacheStore._initialize()` previously enabled WAL before requesting incremental auto-vacuum, leaving new databases at `auto_vacuum=NONE`. PR #378 configures the setting before WAL and added a one-time `VACUUM` path for existing databases, preserving cache rows. The owner deployed that version and confirmed the existing cache database had reached `PRAGMA auto_vacuum=2`.

**Follow-up cleanup in PR #379:** With the only existing installation verified as upgraded, remove the automatic existing-database rebuild path. Initialization now issues `PRAGMA auto_vacuum=INCREMENTAL` before enabling WAL, which configures newly created cache databases. It no longer reads the current mode, conditionally runs `VACUUM`, or attempts to migrate an existing database. Existing cache behavior, TTLs, the 1 GiB payload limit, LRU/expiry cleanup, and application data ownership remain unchanged.

**Regression coverage:** Retain the database-store test that verifies a newly initialized cache uses WAL and effective auto-vacuum mode 2. Remove the test whose sole purpose was exercising the now-retired existing-database upgrade path. The cache round-trip, cleanup, retention, schema ownership, and application-history isolation tests remain.

**Tradeoff:** A future installation restored from an old pre-PR #378 cache database will not be automatically upgraded. This is intentional for the single-user development deployment after the owner verified the sole existing database.

## Manual Identify confirmation records series history (PR #374)

**Root cause:** The manual Identify workflow's Stage 3 **Use this match** action calls `POST /api/providers/comicvine/issue-metadata` and creates a parent-owned metadata proposal. It does not save the comic archive. The only existing `record_confirmation` call was in `metadata_save.py`, after a successful ComicInfo.xml save. Consequently, a user-confirmed series was not remembered unless they separately saved metadata.

**Chosen correction:** Treat the explicit Stage 3 Use this match action as the confirmation event. After the backend validates that the selected issue ID matches the request and that the selected issue belongs to the selected volume when its parent ID is present, persist the selected volume ID, official volume name, publisher, and start year using the existing idempotent `record_confirmation` service. Record before optional issue-detail enrichment so a temporary ComicVine enrichment failure does not erase the user's explicit confirmation. Do not record series candidates, clicking a series to browse its issues, or generic issue metadata lookups without a selected volume/issue pair. Keep the existing metadata-save recording for successful archive-save workflows, including Auto Run.

**Behavior boundary:** Series history is application data, not archive metadata. Recording a confirmed volume does not write or modify ComicInfo.xml, create provenance Notes, or save the metadata proposal. Those remain separate actions.

**Tests-first baseline:** PR #374 first added API-level tests for manual confirmation without metadata save and for generic issue lookup without confirmation. The first backend CI run reproduced the defect: 1 new test failed because the history lookup returned no rows, while 538 other tests passed.

**Verification:** PR #374 Application CI run #1796 passed all seven jobs, including backend tests, frontend identification and browser regressions/build, repository integrity, Compose validation, branding validation, Docker build, and Docker smoke test. The final diff was reviewed; GitHub reports the PR mergeable with no unresolved review threads.
 
---

## Official series name for ComicVine searches (PR #354)

**Root cause:** A user may prefer a short or customized ComicInfo `Series` value such as `TMNT`, while ComicVine indexes the series under its official name. Searching only the preferred value can fail to find the correct volume.

**Chosen design:** Add a dedicated ComicForge-owned `<OfficialSeries>` element, exposed as `official_series`. The Series row's pencil control reveals its editor. The Copy Series action is a compact icon beside that pencil, shown only while the Official Series editor is expanded. It copies the current Series draft into that field without saving. Manual Identify and Auto Run prefer this value for ComicVine search construction when populated and otherwise retain the existing `Series` behavior. Identification proposal construction preserves the preferred `Series` value.

**Compatibility boundary:** The upstream ComicInfo v2.0 XSD remains unchanged. Validation removes only one plain-text `OfficialSeries` element from a parsed validation copy before checking the standard fields against the pinned XSD. Duplicate or nested `OfficialSeries` elements are rejected. Other unknown XML continues to be discarded, and the extension is excluded from Bulk Edit.

**Regression coverage:** XML read/write/clear and unknown-element behavior tests, Auto Run search preference, and browser coverage for copying Series into the Official series field and saving only that field. The original copy control was restored beside the Official series name label in PR #370. The current placement correction moves it beside the Series edit pencil and hides it whenever the Official Series editor is collapsed; browser coverage verifies both visibility states and the placement. The editor defaults to collapsed, including for comics with a saved OfficialSeries value, so the open state cannot carry over when the keyed MetadataEditor switches comics.

---

## Phase 1, shared text matching (PR #352, merged)

**Root cause:** Candidate ranking and identification history each used ASCII-only tokenization, dropping CJK and Cyrillic characters and reducing accented titles incorrectly. They also independently discarded leading articles, which conflated titles such as "The Batman" and "Batman". Provider issue matching and identification selection maintained separate issue-number normalizers.

**Approved matching behavior:** Reposition a trailing article such as "Batman, The" to the front so it matches "The Batman". Preserve leading articles as meaningful words, keeping "The Batman" distinct from "Batman". This is search/matching normalization only. Move history's stored identity remains trim, whitespace collapse, case-folding, and punctuation/word preserving.

**Implementation approach:** Add one shared text-matching module for NFKC/case-folding, accent folding, ampersand expansion, existing year handling, Unicode letter/digit tokens, trailing-article repositioning, and issue-number normalization. Identification history uses the shared title normalizer without franchise-specific acronym expansion. A regression test confirms `TMNT` no longer aliases `Teenage Mutant Ninja Turtles`. Candidate ranking and history consume the shared title key; identification matching and provider issue search consume the shared issue-number normalizer. No frontend, API contract, stored schema, or Move identity behavior is changed.

**Tests-first baseline:** PR #352 initially added regression tests before implementation. Application CI backend pytest reported 4 expected failures and 469 passes. The failures reproduced trailing-article order, article conflation in history, and loss of CJK text in both ranking and history.

**Final verification:** PR Application CI run #1690 and post-merge Application CI run #1691 both passed all seven jobs. Backend pytest: 501 passed, 1 existing warning. Frontend identification tests passed, all 31 Playwright browser workflow tests passed, and TypeScript/Vite production build passed (1,592 modules transformed, build completed in 1.55 seconds). Repository integrity, Compose configuration, branding validation, Docker image build, and Docker smoke test all passed.

---

## Identify proposals retained per comic (PR #350)

**Root cause:** `App` stored a single `identifiedMatch` value. Starting Identify for another comic replaced that value, and switching comics through swipe or keyboard navigation also discarded it. `MetadataEditor` kept its field-level Use match selection locally, so unmounting the editor removed that selection when the proposal was no longer supplied by the parent.

**Correction:** Store proposals and their selected Use match fields in a parent-owned map keyed by comic path. Switching comics no longer clears proposals or loses checked/unchecked field choices. Re-identifying or cancelling affects only the active comic. Successful saves clear only that comic's proposal. Rename remaps proposal keys to the new paths, while Move discards proposals for comics removed from the current result set. Opening a new inspection clears the previous inspection's proposals.

**Regression coverage:** Playwright identifies two different comics, applies separate matches, switches back and forth, and verifies each comic retains its own proposed Series value and both checked and unchecked Use match field choices.

**CI failure and correction:** Application CI run #1671 passed the new identification unit regression and 30 of 31 browser tests. The new two-comic test initially failed before inspection because its picker checkbox locator required an exact accessible-name match, unlike the established `openComic` helper. The selector was corrected to use partial accessible-name matching. Application CI run #1673 then passed all seven jobs, including the frontend identification tests, browser workflow regression tests, frontend build, backend tests, repository integrity, configuration checks, and Docker build/publish.

---

## Workspace write-operation navigation and stale Identify proposal

**Approved scope:** Lock workspace navigation and file selection while archive-writing operations are active in individual Metadata Editor save/delete, Save All and pending-selection saves, Bulk Edit, Rename, and Move. Previews and setup remain navigable until the write begins. Auto Run keeps its existing lock. Clear the Identify proposal only for the comic whose metadata save succeeded, and retain it on failure. Returning from a tool workspace should preserve the active comic if it remains in the result list.

**Implementation review:** The previous lock covered Auto Run only. Individual metadata save and deletion are owned by `MetadataEditor`; Bulk Edit and Move own their asynchronous write lifecycles; Rename is applied in `App`. Parent-owned operation IDs are used rather than a shared boolean, so completion of one operation cannot unlock navigation while another operation remains active. Each operation releases its ID in `finally`, after the corresponding parent path/inspection updates complete. Save All and pending-selection saves are already represented by `savingAllPending` and are included in the same navigation guard.

**Regression coverage:** Playwright holds each archive write request open and verifies workspace navigation remains disabled until the request and its completion updates finish. CI verification is pending.

## PR #348, remove redundant Identify Cancel action (merged)

The Identify modal already provided a header X, Escape handling, and backdrop dismissal through the same `cancelIdentification` handler. PR #348 removed only the redundant footer Cancel button, retained stage-specific Back controls and primary actions, and added Playwright regression coverage. All required checks passed, and post-merge Application CI run #52006938641 passed.

# ComicForge Code Review Report

## ComicVine front-cover-only matching (approved 2026-12-27)

**Root cause:** The local extraction helper hashed up to eight archive pages. The matcher then expanded weak comparisons across the issue's primary image resolutions and `associated_images`. ComicVine's issue API does not expose the issue gallery where alternate covers are uploaded, so interior pages cannot find those unavailable variants. Multiple page extraction also repeatedly opens and enumerates the archive.

**Chosen correction:** Extract the ComicInfo-aware front cover once and compute its existing transformation hashes. Compare those transformations only with the issue's primary ComicVine image. Keep original/medium/small image URLs as download-failure resolution fallbacks only, not as additional comparison candidates. Keep contrast normalization and existing strong/probable/mismatch thresholds. Bump the matcher/cache algorithm version.

**Alternatives considered:** Retaining interior-page hashing or downloading every primary-image resolution after a weak comparison would add archive or network work without exposing additional cover art. Removing all lower-resolution URLs would also remove a useful download-failure fallback. The selected approach keeps only the latter.

**Regression coverage:** Verify the archive extraction helper requests page index zero exactly once; gallery URLs are ignored; weak comparisons do not trigger extra provider-image downloads; resolution fallback occurs only after a download failure; contrast normalization, cache reuse, and existing confidence thresholds remain covered.

**Performance boundary:** The implementation eliminates extraction and hashing of up to seven interior pages per local comparison and avoids weak-match downloads of additional provider image resolutions. Actual end-to-end latency improvement remains to be measured against the same comic set and cache state.

## Local front-cover fingerprint cache (approved 2026-12-27)

**Purpose:** Avoid reopening the same comic archive and recomputing front-cover transformations/hashes across repeated Identify and saved-issue verification operations. Candidate ranking already computes local hashes once and reuses them across all candidate issues in one search, so this cache primarily benefits later operations on the same unchanged comic.

**Chosen design:** Store only the compact hash variants in the existing bounded SQLite cache, in a separate `local_cover_fingerprint` category with a 30-day TTL. The key is a SHA-256 digest over the normalized resolved path, device/inode, size, modification/change timestamps, and a versioned namespace. Verify the file metadata again after extraction and hashing; skip persistence if it changed during the operation. Malformed or stale cache payloads are ignored and recomputed.

**Tradeoffs and limitations:** This avoids a full-archive content hash, which would add I/O proportional to archive size. Ordinary edits and replacements change the metadata signature. A deliberate rewrite that preserves every signature field can evade invalidation, so this is a performance cache key, not a cryptographic content-integrity guarantee. Old keys from moved or changed files remain bounded by the 30-day TTL and the existing LRU/size cleanup. The cache stores no duplicate image bytes.

**Regression coverage:** Cache hit avoids a second extraction/hash; changed archive metadata produces a new cache entry and recomputes; an archive changed during hashing is not cached. Cache category retention is explicitly tested.

**Status:** Implemented and merged in PR #406 (`9a9e0c3493df61c5b15c584c9507b04fbef84b35`). Application CI run [#52119454600](https://github.com/jerrykid480/comicforge/actions/runs/52119454600) passed all seven jobs, including 557 backend tests, frontend identification/browser tests and build, repository integrity, Compose/branding validation, Docker build, and Docker smoke test.

---


## PR #347, mobile Home navigation and Replace Cover Done action (merged)

The Replace Cover modal already has three dismissal paths: its header close control, Escape, and backdrop click. The footer Done button duplicates those actions without committing anything, because the selected image is only staged for the enclosing metadata save. Remove only the Done button, retain the footer status text, and update Playwright coverage to assert Done is absent and use the header close control while verifying the pending replacement survives reopening. The Home action remains visible in the main mobile Edit navigation, but is omitted from the Tags submenu because that submenu has its own Back action. Playwright coverage verifies Home availability, Tags submenu Back behavior, and return to file selection without changing the active comic or pending metadata. The first CI attempt exposed a test setup issue: the viewport was narrowed before the shared file-picker setup completed. The regression now opens the comic first and then switches to the mobile viewport. CI verification is pending.

## PR #346, mobile Activity Center full-screen overlay

The Activity Center modal was rendered inside the sticky mobile header, whose `backdrop-filter` constrained fixed-position descendants. PR #346 portals the modal to `document.body`, uses a full-viewport mobile layout, and adds a Playwright regression at 390x844 for portal placement and viewport bounds. All seven PR checks passed. It merged as `5d777406f0707b2e06c0594680c99022ddd0dc3d`; post-merge Application CI run [#52001549914](https://github.com/jerrykid480/comicforge/actions/runs/52001549914) is queued.

## PR #345, mobile Home file-picker buttons

The Open files and Open dir buttons are rendered in the Select files heading and have working handlers. Their absence on mobile was caused by a later `@media (max-width:680px)` rule that applied `display:none !important` to the shared `.select-files-actions` container, overriding the earlier mobile grid layout. PR #345 removed only that hide rule, retained the existing two-column mobile layout and separate mobile bulk-control visibility rules, and added a Playwright regression at 390x844 that verifies both buttons are visible and each opens its corresponding picker. All seven PR checks passed. PR #345 merged as `1e02866129c616717a5761b302def1c632b2666d`; post-merge Application CI run [#52000327639](https://github.com/jerrykid480/comicforge/actions/runs/52000327639) passed.

## PR #338, Rename Settings example parity

The Settings live filename example previously duplicated token validation, padding, whitespace normalization, and invalid-character removal in frontend `App.tsx`. Both desktop and mobile Settings layouts now call `POST /api/comics/rename-example`, which renders fixed sample metadata through the existing backend `_rename_target` formatter. Rename preview and apply continue to use that same formatter. The actual rename operation, saved settings, supported tokens, and filename rules are unchanged. Regression tests cover sample output, issue and volume padding, filename cleanup, unsupported fields, and parity with a real archive rename preview. The final diff modified eight intended files, contained no deletions or unrelated changes, and passed all seven PR CI jobs in run #1607. PR #338 merged as `29780548a272e2a342f83144eb82bd4a330a225a`; post-merge run #1608 passed all seven jobs and built/published the Docker image. The push-event Docker smoke test was skipped by workflow design.


## PR #336, backend metadata and cross-volume consolidation

The implementation originally moved final metadata update construction, generated Notes normalization, and change comparison from `auto_run_processor.py` into `services/metadata_comparison.py`. Auto Run continues to use this service for its post-inspection proposal/no-op decision, including the filename-derived-field exception. The Metadata Editor's former save-time call to `/api/comics/metadata-comparison` was removed in PR #531: the complete editor state is authoritative and is sent directly to the shared save service. The comparison HTTP endpoint was removed because it had no remaining caller. Edit now uses the same normal JSON save endpoint and response contract as Bulk Edit and pending saves; Auto Run calls the same backend save service directly.

Cross-volume qualification, bounded candidate selection, issue-batch construction, and final conservative selection now run through `resolve_cross_volume_identification`. The manual workflow reaches it through `/api/providers/comicvine/cross-volume`, while Auto Run calls the same service directly. The existing issue-list endpoint and manual review stage remain unchanged. Regression tests cover generated Notes normalization, actual identity/schema changes, filename-derived writes, cross-volume candidate filtering, and missing-year behavior. The final diff contained only the intended backend, frontend, regression-test, and project-record changes, with no file deletions or unrelated changes. PR Application CI run #1601 passed all seven jobs, including the Docker build and smoke test. PR #336 merged as `3d2841974d43915b2adaf4b9fcb2dd489ffb1ba4`; post-merge run #1602 passed all seven jobs and built/published the Docker image. The push-event Docker smoke test was skipped by workflow design.


**Review baseline:** `main` commit `29780548a272e2a342f83144eb82bd4a330a225a`; shared manual/Auto Run identification workflow in merged PR #334  
**Reviewed:** 2026-12-26 (America/Phoenix), final implementation and CI review  
**Finding update:** CR-019 resolved by merged PR #311 (`8a789a0b96e120f57e35cb0b70aa8baa23c05a03`); PR Application CI run #1446 passed all seven jobs. CR-012 reviewed against `main` commit `0484b0d474a48c29c241494622723da24c7f9ee6`; CR-013 implemented by merged PR #298 (`8bb42bd4cf860eebe2eee95408b7015dfdbe8f0b`) and verified on 2026-12-25. PR #331 merged as `0031f67cac87f2e7a6221d2e1eee4b3127dd9269`; PR CI run #1560 and post-merge CI run #1561 passed all seven jobs. PR #334 merged as `fbe81fccf7c519105c83a077cf4c0e277472b010`; PR CI run #1586 and post-merge CI run #1588 passed all seven jobs. PR #336 merged as `3d2841974d43915b2adaf4b9fcb2dd489ffb1ba4`; PR CI run #1601 and post-merge CI run #1602 passed all seven jobs.  
**Review type:** Static code and architecture review, with focused regression and CI verification  
**Implementation follow-up:** CR-001 was resolved by merged PR #258. The CBZ copy-and-patch optimization was implemented by merged PR #259. CR-003 was resolved by merged PR #266. CR-010 browser regression coverage was completed by merged PR #287. Activity Center XML write/conversion method reporting was completed by merged PR #289. Merged PR #326 adds status-label styling and client-side per-run outcome filtering to Activity Center Auto Run history without changing the job API or persistence model.

This report records findings and risks. It is not an approved implementation backlog. Do not make behavior changes from this list without confirming scope with the project owner.

## PR #330, ComicVine initial Title search preference

- The persistent SQLite preference defaults to enabled and saves immediately. The Year setting and API field were removed, and the original Year query rule was restored.
- The original implementation applied the toggle only to a separate provider-query override. That kept the Stage 1 query field and downstream `request.query` unchanged, which did not match the intended manual initial-query behavior. This is corrected in follow-up PR #331.
- Auto Run snapshots the preference into durable job options when queued and applies it to the provider query while preserving its existing Series query and Title metadata inputs.
- The magnifying-glass control remains immediately before Identify, outside the metadata field layout.
- PR #330 merged as `ae2436633a569a77c9a6662dbfad60232c5da804`; post-merge Application CI run #1556 passed all seven jobs.

## PR #331, Title query composition and popover behavior

- Manual initial identification now sends the toggle-selected Series/Title composition as `query`, and initializes the Stage 1 editable search field from that same value. The backend still receives Title as separate metadata for matching evidence.
- A provider-query override based on the selected query preserves the existing Year handling and prevents the backend from adding Title again when disabled. The selected query remains the input to the existing saved-ID, history, relevance, and ranking code paths; those algorithms are unchanged.
- The popover is shown by pointer hover or keyboard-visible focus. It no longer has a click-toggled persistent-open state, and moving the pointer away closes it after mouse interaction.
- Browser regression coverage checks the initial query with Title both enabled and disabled, the persisted setting, the Stage 1 field value, and popover dismissal. Backend regression coverage confirms the selected query reaches existing ranking inputs while Title metadata remains available. The final diff contains only the intended frontend, regression-test, and project-record updates, with no deletions or unrelated changes. PR Application CI run #1560 passed all seven jobs. PR #331 merged as `0031f67cac87f2e7a6221d2e1eee4b3127dd9269`; post-merge Application CI run #1561 passed all seven jobs, including Docker image build and publish. The push-event Docker smoke test was skipped by workflow design.

## 1. Executive summary

The application has meaningful safeguards: mapped-path confinement, archive entry validation, bounded ComicInfo and cover reads, XML schema validation, staged archive writes, a serialized write lock, durable Auto Run jobs, restart recovery, retry baselines, provider request limits, and a broad backend test suite.

The review findings and risks are:
1. CR-001, bounded-memory legacy metadata migration, resolved by merged PR #258.
2. CR-002, Notes replacement and duplicated identification decisions, resolved by merged PR #334.
3. CR-003, consistent bulk comic operation limits, resolved by merged PR #266.
4. CR-004, incremental Auto Run polling and bounded event responses, resolved by merged PR #268.
5. CR-005, explicit metadata migration controls and Activity Center reporting, resolved by merged PRs #277, #279, #281, and #285.
6. CR-007, Auto Run file replacement fingerprinting, implemented by merged PR #283.
7. CR-009, Auto Run startup recovery popup, originally implemented by PR #275 and later removed by PR #511.
8. CR-010, browser-level React regression coverage, resolved by merged PR #287.
9. CR-006, CR-008, and CR-011 are also resolved as recorded in their finding entries.
10. CR-013, per-comic inspection error visibility, was implemented by PR #298 and then intentionally reverted by PR #300 at the owner's direction.
11. CR-014, individual XML activity omitted archive method priority, was resolved by merged PR #301.

Two findings from the supplied review list are already resolved by PR #247: cache disk-size reporting and stale browser cover images. The main ruleset finding is also resolved by the verified `Protect Main` configuration.

## 2. Findings

### CR-001: Legacy metadata migration reads archive members fully into memory

**Severity:** High resource-exhaustion risk  
**Area:** `backend/archive_manager/services/legacy_metadata.py:529-537`

When a CBZ contains recognized legacy metadata, `migrate_cbz_legacy_metadata` rebuilds the archive. For every retained member other than the replacement ComicInfo file, it calls `original.read(info)` and passes the resulting complete byte string to `output.writestr`.

The shared archive limits allow a member up to 2 GiB and total uncompressed content up to 20 GiB. A large page or other member can therefore require a very large allocation during an operation that is triggered automatically by inspection. This can cause memory pressure or an out-of-memory container restart.

**Suggested correction:** Stream each retained member from `original.open(info)` into `output.open(copy.copy(info), "w")` in bounded chunks, preserving the original ZIP metadata and validating the completed staged archive. Add a regression test that demonstrates bounded streaming for a large member.

**Status:** Resolved by merged PR #258. Retained members are streamed in bounded 1 MiB chunks, and the original is retained for rollback by rename rather than a full-size copy.

### CR-002: Manual and Auto Run identification rules drifted

**Severity:** Medium, inconsistent metadata and provenance  
**Area:** `frontend/src/App.tsx`, `frontend/src/shared/identificationMatching.ts`, `backend/archive_manager/services/auto_run_processor.py`, `backend/archive_manager/services/identification_matching.py`

Manual identification made automatic series/issue decisions in a TypeScript copy of the backend Python rules. Auto Run used the Python rules directly. The two paths also constructed proposed metadata separately. This allowed selection behavior and metadata handling to drift. Notes showed the same problem: manual identification generated a fresh provenance string, while Auto Run attempted to replace only recognized ComicForge records and retained scraper or user text.

**Approved correction:** Use the backend selection rules for both manual identification and Auto Run. Provider search responses expose the backend selection results to the manual UI; Auto Run calls the same backend service. Use one metadata proposal builder and one provenance generator. Keep manual review and the durable Auto Run job lifecycle separate.

The owner explicitly superseded the 2026-12-24 Notes decision on 2026-12-26. A successful manual identification save (when Notes is accepted) or successful Auto Run save replaces all prior Notes with exactly one fresh ComicForge provenance record. Failed/unmatched identification and Dry Run do not write Notes.

**Status:** Resolved by merged PR #334. Regression coverage verifies the single-note replacement, backend selection results for manual searches, cross-volume qualification, and Auto Run proposal behavior. All seven pre-merge Application CI jobs passed in run [#51927433671](https://github.com/jerrykid480/comicforge/actions/runs/51927433671), run #1586. All seven post-merge Application CI jobs passed in run [#51928009934](https://github.com/jerrykid480/comicforge/actions/runs/51928009934), run #1588. The Docker image was built and published; the push-event Docker smoke test was skipped by workflow design.

### CR-003: Bulk comic operations need one consistent selection limit

**Severity:** Medium usability defect  
**Area:** `backend/archive_manager/api/files.py`, `backend/archive_manager/api/jobs.py`, `frontend/src/App.tsx`

The former request schemas limited inspection and rename to 100 paths, while Auto Run independently allowed 500. Folder inspection also stopped at 100. This created inconsistent behavior across bulk workflows and could leave comics uninspected without a clear explanation.

**Correction:** A shared backend constant now sets a 500-comic maximum for inspection, rename preview/apply, and Auto Run. The frontend enforces the same maximum for manual selection and Select All. Folder inspection processes at most 500 comics and reports truncation when more are found. Directory browsing remains separately paginated and is not capped at 500.

Rename remains a single complete preview/apply operation. It is not split into batches, preserving whole-selection destination-conflict checks and existing rollback behavior.

**Status:** Resolved by merged PR #266. Regression tests cover the 500/501 request boundary and folder truncation.

### CR-004: Auto Run polling scales with the entire job size

**Severity:** Medium scalability concern  
**Area:** `frontend/src/AutoRunModal.tsx`, `backend/archive_manager/api/jobs.py`, `backend/archive_manager/services/job_store.py`

The original implementation repeatedly returned the full item list and allowed unbounded event batches. The approved implementation now loads one consistent snapshot, polls incremental item changes, caps event pages at 200, retains no more than 2,000 events per job, and enforces retention during event writes. A stale client cursor triggers a full snapshot resync.

**Verification:** Merged PR [#268](https://github.com/jerrykid480/comicforge/pull/268), merge commit `ba33593fbc736ae6578f003d8c6126e229af085c`. The project status and current code confirm the incremental endpoint and bounded event behavior.

**Status:** Resolved by merged PR #268. A dedicated large-job performance benchmark remains optional follow-up validation.
 
### CR-005: Inspection-triggered metadata repair needs explicit user control

**Severity:** Product behavior and data-transparency concern  
**Area:** `backend/archive_manager/api/files.py`, `services/legacy_metadata.py`, `services/cbz_writer.py`, Settings and inspection UI

Mapped CBZ inspection previously migrated legacy embedded metadata and repaired duplicate ComicInfo.xml entries without asking. The owner approved an explicit policy on 2026-12-25:

- Add an Off-by-default Auto Migration On/Off setting.
- With Auto Migration Off, inspection does not modify the archive. The popup offers Migrate now, Open without changes, and Enable Auto Migration.
- Repair moves existing metadata from its outdated embedded storage container into the current ComicInfo.xml standard. The metadata information is preserved, not wiped. For duplicate ComicInfo.xml entries, normalize by keeping the newest copy at the root-level ComicInfo.xml path.
- Open without changes uses the existing embedded metadata and leaves the archive unchanged.
- Enable Auto Migration turns the setting on for future inspections only. It does not repair the comic that triggered the popup.
- With Auto Migration On, supported migrations and normalizations run during inspection and are reported in inspection results.

**Implementation:** Completed in merged PR [#277](https://github.com/jerrykid480/comicforge/pull/277), merge commit `4fadae625bf55f2f127431be1b8f7d92022e4209`. The PR added the persistent setting, non-mutating legacy metadata preview, duplicate-aware read-only inspection, explicit migration endpoint and popup actions, and regression tests. All seven required PR CI jobs passed.

**Status:** Resolved by merged PR #285 (`c718b7774e289a8dbdde88c1506ae8f54240c257`). Successful automatic migrations during both selected-file and folder inspection now create an Activity Center result with the number of affected comics, each filename, and the migration types applied. Failed inspections and inspections with no automatic changes do not create an entry. Regression tests cover single and multiple migrations, duplicate normalization, and no-op/failed results. All seven PR Application CI jobs passed. The popup action row uses three equally sized icon-over-label buttons matching mobile navigation, merged in PR [#279](https://github.com/jerrykid480/comicforge/pull/279), commit `dcb3f591b5ea3ffb814b0e9b97c6fd0fd415551b`. The completion notice heading was updated to “Metadata migration completed” in merged PR #281 (`e083c72962b4cbdf5c4a557f1b4d440ef6539128`). Do not revert to silent migration when Auto Migration is Off.
 
### CR-006: Main ruleset required checks

**Severity:** High process risk  
**Area:** GitHub ruleset `Protect Main`, ID `30473577`

**Status:** Resolved by repository configuration, verified 2026-12-24. The active ruleset now requires all six Application CI checks: Repository integrity, Validate branding configuration, Backend tests, Frontend identification tests and build, Validate Compose configuration, and Build Docker image and publish when eligible. It also requires pull requests and prevents non-fast-forward updates. Required approving reviews remain zero and review-thread resolution is not required. Continue to inspect the actual PR diff, checks, comments, prerequisites, and repository integrity before merging. ChatGPT's merge authorization applies only to PRs it creates and only after all owner-defined conditions pass.

### CR-007: Auto Run file fingerprint is size plus modification time only

**Severity:** Low residual data-integrity risk  
**Area:** `backend/archive_manager/api/jobs.py:53-71`, `services/auto_run_processor.py:126-160,260-270`

The queued and processing fingerprints use file size and `st_mtime_ns`. This catches ordinary edits and replacements, but it is not a content hash. An external tool that replaces or modifies a file while preserving both values could evade the stale-file check. The in-process archive write lock coordinates ComicForge operations but cannot prevent external applications from changing the library.

**Suggested correction:** Consider including device/inode and change time where reliable, or a content fingerprint where the additional I/O cost is acceptable. Keep the cost of hashing large archives in mind.

**Status:** Implemented in PR #283. Auto Run now fingerprints device, inode, size, modification time, and change time. Queue submission, retry baseline capture, processing-start validation, and pre-save validation use the shared helper. A regression test replaces an archive with a same-size file while preserving its modification time and verifies rejection before inspection or writing. This is a lightweight filesystem metadata fingerprint, not a cryptographic content hash; filesystems with unreliable identity/change-time fields provide weaker protection.


### CR-008: Cache payload limit and database disk usage were conflated

**Severity:** Medium reporting concern  
**Area:** Cache statistics and settings UI

**Status:** Resolved by [PR #247](https://github.com/jerrykid480/comicforge/pull/247), merged as `d97431c7918729650b45df21ca70f3c93554e9b8`. Cache statistics now report cached payload bytes separately from physical SQLite database disk usage, including the database, WAL, and shared-memory sidecar files. The 1 GiB eviction limit continues to apply to payload bytes, not total database disk usage. Regression tests cover the disk-size reporting.

### CR-009: Startup recovery should use the single retained finished run

**Severity:** Medium reliability concern  
**Area:** `frontend/src/App.tsx`, `backend/archive_manager/api/jobs.py`, `services/job_store.py`

The original finding described multiple missed completions, but Auto Run is processed sequentially and the application retains only the newest finished job. There is no need for a multi-notification queue or to scan a page of job history. The popup should inspect exactly the same single finished run that Activity Center retains.

**Historical implementation:** Merged PR [#275](https://github.com/jerrykid480/comicforge/pull/275), commit `757481efc086438599ac9e370ed16c06089e982c`, added a dedicated `GET /api/jobs/latest-finished` endpoint and startup popup. This behavior was later intentionally removed in PR [#511](https://github.com/jerrykid480/comicforge/pull/511), including the endpoint, job-store query, and tests. Auto Run history remains available in Activity Center; active-run reconnection and in-session completion behavior remain.

**Historical verification:** The original implementation's regression tests covered latest-finished selection, item snapshots, and the no-history case. Those tests were correctly removed with the feature in PR #511. The replacement browser regression test verifies that startup does not request `/api/jobs/latest-finished` or display the retired popup.

**Status:** The original implementation was completed by PR #275. The feature was subsequently removed in merged PR [#511](https://github.com/jerrykid480/comicforge/pull/511), because the popup was no longer wanted. The endpoint and its dedicated tests are not part of the current application.

### CR-010: Frontend regression coverage does not exercise React workflows

**Severity:** Medium test-coverage gap  
**Area:** `frontend/package.json`, `frontend/tests`, CI frontend job

**Historical finding:** At the time of this review, the frontend unit command covered only identification matching and product provenance, and browser-level workflow coverage was limited. This gap was addressed by adding Playwright coverage and expanding the focused unit suite. The current `test:unit` command compiles and runs product provenance, metadata migration activity, menu context history, and menu option library tests. The Playwright suite covers the current workspace workflows.

**Suggested correction:** Introduce a browser-level test foundation and add focused end-to-end coverage for the highest-risk user workflows. Keep tests deterministic and avoid making the entire suite dependent on external ComicVine services. Wire the tests into CI.

**Status:** The initial Playwright foundation was added in merged PR [#287](https://github.com/jerrykid480/comicforge/pull/287). The browser suite has since expanded to cover current Edit, Identify, Auto Run, Bulk Edit, Rename, Move, responsive navigation, file selection, and Activity Center workflows. API responses are mocked for the workflow suite; the separate integration test exercises the real frontend/backend metadata-save path. The former latest-finished startup-recovery test was replaced by a regression test for the removed popup in PR #511.

### CR-011: Browser cover images could remain stale after archive replacement

**Severity:** Medium cache correctness concern  
**Area:** Cover preview and lightbox endpoints

**Status:** Resolved by [PR #247](https://github.com/jerrykid480/comicforge/pull/247). Cover responses now use HTTP revalidation with archive-aware ETags. The cache identity includes device, inode, size, modification time, and change time, so replacement archives are detected even when size and modification time are preserved. Browser responses use `private, no-cache, must-revalidate`, allowing the browser to validate the current representation instead of reusing a stale one-day response.

### CR-012: Mapped-folder paths containing spaces fail in the browser

**Severity:** Medium, directory browsing and folder inspection unavailable for affected folders  
**Area:** `frontend/src/App.tsx` shared `requestInspection` response handling; `backend/archive_manager/api/files.py` mapped-file batch inspection

The reported behavior is that one-word directory names open, while directory names containing spaces fail. The initial investigation found that `URLSearchParams` represents spaces as `+`, while the backend path resolver, directory enumeration, and SQLite snapshots preserve spaces. PR #295 changed browse and discovery queries to `%20`, but the user reported the same JSON parse error after updating the Docker deployment. The directory-open flow discovers paths and then calls the same `POST /api/comics/inspect-mapped` endpoint used for individual-file selection. The shared frontend `requestInspection` helper previously called `response.json()` without checking whether the response was JSON. The backend inspection loop handled known archive and filesystem exceptions but allowed unexpected exceptions to abort the entire batch. The actual production response body and server traceback have not been captured, so the exact triggering archive or upstream failure remains unconfirmed.

**Correction merged:** [PR #295](https://github.com/jerrykid480/comicforge/pull/295) emits spaces as `%20` for browse and discovery requests, replaces raw JSON parsing failures with HTTP-status diagnostics, displays discovery errors inside the picker, and adds a backend regression test for `Y The Last Man`. All seven PR Application CI jobs passed, including the Docker smoke test.

**Follow-up correction merged:** [PR #297](https://github.com/jerrykid480/comicforge/pull/297) logs and isolates unexpected per-comic inspection exceptions so the rest of a batch can continue. The shared frontend request now validates the response and reports HTTP status, content type, and a short response preview instead of exposing a native JSON parse exception. Regression coverage exercises both behaviors.

**Status:** PR #295's path-encoding correction is merged as `f2140e119fcaa78c8397aa225c3cf0d21017b859`. PR #297 is merged and the owner field-tested the deployed Docker build, confirming `comix/Y The Last Man` opens. The exact original intermediary response remains uncaptured, so its trigger is not conclusively attributed. Per-comic inspection failures are isolated and logged; their details are exposed by CR-013. The precise production trigger remains unconfirmed.


### CR-013: Per-comic inspection error visibility

**Severity:** Low, diagnostic usability gap  
**Area:** `frontend/src/App.tsx` mapped comic result list

The mapped inspection API returns a per-file error string, and the frontend preserves it in `InspectionResult`. Failed rows remain unselectable and show a red X.

**Owner direction:** Keep the red X as a static visual indicator only. Do not open a hover, focus, or tap popup, and do not add a copy-error action to the file list. The owner decided the extra popup was not useful enough to retain, particularly while the underlying archive issue remains independently diagnosable.

**Implementation history:** PR #298 briefly added an accessible error popover and clipboard action. PR #300 removes that UI and its browser test, retaining the existing failed-row selection protection.

**Status:** Current approved behavior is the static red X with failed rows disabled.

### CR-014: Individual XML save/delete activity omits archive method priority

**Severity:** Low, reporting inconsistency  
**Area:** `frontend/src/MetadataEditor.tsx`, individual save and delete Activity Center results

The backend returns `write_method` and `write_priority` separately, and Bulk Edit includes both in its activity details. The individual Metadata Editor save and delete handlers displayed only `write_method`, so a successful CBZ write appeared as `CBZ copy-and-patch` without the expected `Preferred` designation. The archive operation itself already used the preferred path; only its activity detail was incomplete.

**Correction:** Include the priority beside the method for both individual XML saves and deletes, matching Bulk Edit presentation. Add browser regression coverage that edits a field in the desktop Edit workspace and invokes its actual top-level Save action before checking the Activity Center result. Do not change archive-writing behavior or combine priority into the backend method identifier.

**Status:** Resolved by merged PR #301 (`fbd92ff0fc9c55bc2bf3bf8dd564a2a81cae5b26`).

## 3. Confirmed design constraints and accepted risks

- The current single-user LAN deployment intentionally has no mandatory login. Anyone who can reach the application port can invoke archive write, delete, and rename endpoints. This is an owner-approved deployment decision, not an accidental omission. Keep the port on a trusted network or apply network-level controls.
- CBZ and CBR are the supported archive formats. CBR writes convert to CBZ.
- Unknown ComicInfo XML preservation was explicitly rejected. Do not reintroduce it.
- Auto Run is sequential and durable. Closing the browser does not cancel it. There is no user-facing cancel endpoint.
- Bulk Edit is sequential frontend orchestration, not a durable job and not an all-or-nothing transaction.
- The Auto Run screen is for the current run. History belongs in the Activity Center.
- Auto Run retains/displays only the single most recent finished run, while keeping active and queued jobs visible. Per-job events are capped at 2,000 when cleanup runs.
- The cache clear controls delete cache-entry rows, not confirmed series history, jobs, settings, discovery snapshots, or browser-local IndexedDB data.

## 4. Test coverage assessment

### Backend

The backend suite covers archive inspection and safety, CBZ writing/repair, metadata XML/schema behavior, legacy metadata parsing/migration, ComicVine request safety and pagination, candidate ranking, saved-ID verification, cover hashing/matching, mapped-file APIs, job persistence/recovery/retry, cache behavior, settings, storage paths, and real archive fixtures.

Notable gaps identified during this review:
- No test demonstrates bounded-memory streaming during legacy migration.
- The legacy migration tests exercise the service directly; mapped-file inspection's automatic migration/repair side effect has no dedicated end-to-end API test.
- No load test covers large Auto Run job polling/event responses.

### Frontend

The frontend unit suite runs four focused test files: product provenance, metadata migration activity summaries, menu context history, and menu option library behavior. Automatic identification selection is tested in the backend against the approved series/issue/cross-volume decision fixtures and provider responses. Playwright browser tests cover the current Edit, Identify, Auto Run, Bulk Edit, Rename, Move, file-selection, responsive-navigation, and Activity Center workflows. The workflow suite mocks API responses and does not call ComicVine; the separate full-stack integration test starts the real frontend/backend and verifies a persisted metadata save. The Notes proposal acceptance interaction and full 500-item selection interaction remain without dedicated browser-level coverage. CI installs pinned Playwright and Chromium, runs the browser suite, and builds the production frontend.

### CI verification at refreshed review

- Verified `main` at `fbe81fccf7c519105c83a077cf4c0e277472b010`, after merged PR #334. Post-merge Application CI run [#51928009934](https://github.com/jerrykid480/comicforge/actions/runs/51928009934), run #1588, completed successfully with all seven jobs. The Docker image build and publish succeeded; the push-event smoke test was skipped by workflow design.
- PR Application CI run [#51927433671](https://github.com/jerrykid480/comicforge/actions/runs/51927433671), run #1586, completed successfully with all seven jobs, including the PR Docker runtime smoke test.
- Historical baseline for PR #289: merge commit `d5e9c949ee8ddcd85b59c5e7890e11efc25942fe`.
- Post-merge Application CI run [#51773549552](https://github.com/jerrykid480/comicforge/actions/runs/51773549552), run #1342, completed successfully. All seven jobs passed: frontend identification tests and build, application-change detection, repository integrity, branding validation, backend tests, Compose validation, and Docker build/publish. The Docker runtime smoke-test step was skipped on the push event by design; it passed in the PR workflow.
- The PR #289 merge commit signature is verified by GitHub.
- The repository query returned no open pull requests. The `Protect Main` ruleset was verified in the preceding review; this refresh did not re-read its ruleset configuration.
- Historical CI references for earlier fixes remain recorded above and in the relevant finding entries.

## 5. Review boundaries

This is a source review of the application at the stated commit, combined with verification of GitHub workflow and ruleset state. CI tests/builds were run by GitHub Actions and verified. This review did not perform independent production load testing, fuzzing, penetration testing, or a manual browser session against a running container.

The baseline audit itself made no application changes. CR-001 was implemented by merged PR #258. The CBZ copy-and-patch optimization was implemented by merged PR #259. CR-003 was resolved by merged PR #266. CR-009 was resolved by merged PR #275. CR-010 was resolved by merged PR #287. Activity Center XML write/conversion method reporting was implemented by merged PR #289. Remaining findings and validation gaps must be discussed and approved before being turned into code changes or roadmap items.

## 6. How to maintain this report

- Record the finding ID, affected files/lines, impact, and verification when a finding is fixed.
- Link the fixing PR and add a regression test where practical.
- Mark a finding resolved only after the PR is merged and the relevant post-merge checks pass.
- Do not remove rejected proposals from [DECISIONS.md](DECISIONS.md).
- Keep unapproved findings out of [ROADMAP.md](ROADMAP.md) until the project owner chooses to schedule them.


### CR-015: Optional cover replacement must share the metadata-save transaction

**Severity:** Medium archive-integrity concern
**Area:** backend/archive_manager/services/metadata_save.py, services/cbz_writer.py, api/files.py, frontend/src/MetadataEditor.tsx

The accepted design is an opt-in cover replacement inside the individual ComicInfo save operation. The default metadata-only save must remain behaviorally unchanged. The replacement must retain the existing cover member path and natural-sort slot, preserve all other page payloads, update existing Page dimensions only where those attributes already exist, and be installed only after staged archive validation.

**Safety boundaries:** refuse duplicate member paths and archives whose images span multiple folders. Keep the original archive recoverable until post-install validation succeeds. CBR saves continue through the existing CBR-to-CBZ conversion and destination-collision rules.

**Regression coverage added in this PR branch:** cover payload replacement and path/order retention, existing ComicInfo Page dimension updates, unchanged page payloads, source-byte preservation, multi-folder refusal, and duplicate-path refusal. CI and review must verify the complete transaction and frontend flow before this finding is marked resolved.

**Status:** The archive transaction is resolved by merged PR #305 (`6cfd6a267b6d065d559446239b9316010d1c1ff0`), and the modal UI is resolved by merged PR #306 (`f0efcd0062e9a7f068dbdec5addb74781ace0299`). The current follow-up adds a green-tinted selected state to the Front cover action row while a replacement is pending and refreshes the workspace cover preview after a successful save by changing its cache key. Its first CI run exposed a browser-test synchronization gap: the thumbnail-refresh test closed the modal immediately after setting the file, without waiting for React to render the selected-image preview. The test now waits for that preview and verifies the green pending state. The follow-up CI failure was a selector mismatch: the desktop layout hides the editor footer and exposes Save in the detail header action menu. The test now invokes that visible desktop Save action before verifying the cache-busted thumbnail reload. The default metadata-only save remains unchanged.


### CR-016: Cover replacement selection is crowded into the Technical & Pages form

**Severity:** Low usability concern  
**Area:** `frontend/src/MetadataEditor.tsx`

The initial cover-replacement UI placed previews and a native file input directly inside the Technical & Pages form. That crowded the page and offered no drag-and-drop or clipboard image workflow.

**Approved correction:** Keep only a **Replace Cover** action in the Technical & Pages tab. Open a dedicated modal in the existing work area with current/replacement previews, browse upload, drag-and-drop, and paste support. Closing the modal preserves the pending image; the explicit Remove pending replacement action clears it. All methods set the same pending File and continue using the existing metadata-save transaction.

**Status:** The modal was implemented in merged PR #306, with browse, drag-and-drop, paste, removal, close/reopen persistence, and Escape coverage. A follow-up usability defect was found: clicking the focusable paste target also invoked the file picker, forcing the user to cancel before pasting. PR #313 removed that click-to-browse behavior, but it did not solve paste when focus was elsewhere. Merged PR #314 supersedes that approach with a temporary document-level image-paste listener active only while the modal is open. The separate Browse Image button remains the explicit file-picker action.


### CR-017: Series-based Move must use saved XML identity and protect archive destinations

**Severity:** Medium, filesystem integrity and destination-selection concern  
**Area:** `frontend/src/MoveWorkspace.tsx`, `frontend/src/App.tsx`, `backend/archive_manager/api/files.py`, `services/move_history.py`

**Owner-approved behavior:** Move is a separate work area using the shared comic selection workflow. The last successful destination is associated with the exact saved ComicInfo.xml `Series` value after conservative normalization. The inspector's filename fallback must not be used as an identity. Users can override the destination per comic. Pending metadata edits must follow the existing Save Changes & Select guard. Moving does not rewrite ComicInfo.xml and must migrate browser page-name metadata to the new path.

**Implementation safeguards:** Read the archive's saved metadata on the backend, validate every destination inside the mapped library, reject symlinks and filename conflicts, and revalidate under the archive write lock before moving. A failed later filesystem move triggers reverse-order rollback where possible. Each target name is created with an atomic hard link before the source name is removed, so a file that appears after preview cannot be overwritten. This requires source and destination folders on the same filesystem and a filesystem that supports hard links; unsupported filesystems fail safely. Destination history is stored in its own SQLite table, not in expiring cache entries. If one operation selects multiple destinations for the same series, keep the prior remembered mapping.

**Regression coverage required:** XML Series differing from filename, missing XML Series with filename fallback, remembered destination lookup, per-row override, destination traversal/symlink/collision rejection, rollback after a later move fails, conflicting same-series destinations, and browser selection/pending-save behavior.

**Status:** Resolved by merged PR #308 (`461c05a7afcf41654083aad997bbf5ac12b7477f`). PR Application CI run #1438 passed all seven jobs, including backend tests, frontend browser tests/build, repository integrity, Compose/branding validation, and Docker build/smoke test.


### CR-018: Successful metadata saves can re-register a stale editor draft

**Severity:** Medium, incorrect unsaved-changes warning after a successful save  
**Area:** `frontend/src/MetadataEditor.tsx`, `frontend/src/App.tsx`

After a successful ComicInfo.xml save that includes a cover replacement, the editor clears the parent pending-draft entry before the refreshed inspection is installed. The editor's local draft can therefore be registered again, causing the next file-open action to show an unsaved-changes confirmation for changes that were already saved.

**Approved correction:** Suppress draft synchronization for the save-success transition and install the returned inspection into the parent results immediately, before waiting for IndexedDB page-name migration/storage. The editor then resets against the authoritative saved metadata. Do not change the backend archive-save transaction or weaken the unsaved-changes guard for genuinely pending edits.

**Regression coverage:** Save changed metadata together with a replacement cover, then open a second comic and verify no unsaved-metadata confirmation appears. Retain the existing unsaved-change confirmation test to ensure genuine edits remain protected.

**Status:** Resolved by merged PR #309 (`19bd54a5c7a8716943dcaa47f590168afad9e29a`). PR Application CI run #1440 passed all seven jobs, including backend tests, frontend browser tests/build, repository integrity, Compose/branding validation, and Docker build/smoke test. Post-merge Application CI run #1441 completed successfully. The Docker image built and published successfully; the push-event smoke-test step was skipped by workflow design.


### CR-019: Open Files and Refresh can display stale directory snapshots

**Severity:** Medium, stale library listing and misleading refresh action  
**Area:** `frontend/src/App.tsx`, `frontend/e2e/workflows.spec.mjs`, `backend/archive_manager/api/files.py`, `services/discovery_store.py`

The picker creates a disk-backed browse snapshot on its first request. The frontend then reuses that snapshot whenever the requested path matches the currently displayed path. Reopening Open Files after closing it, and pressing Refresh, both request the same path with the existing `session_id`. The backend correctly serves the stable snapshot rather than rescanning the directory. Consequently the explicit refresh actions can return stale contents. The behavior can affect the root and nested directories; only the root issue has been reported by the owner, and nested-folder behavior has not been field-tested.

**Approved correction:** Explicitly opening the picker, pressing Refresh, or navigating to Comics root must omit the old `session_id` and create a fresh browse snapshot. Pagination within the same listing must continue using the existing `session_id` so pages remain stable and consistent.

**Regression coverage:** Open the picker, close it, change the mocked root listing, reopen and verify the new listing appears. Then change the listing again, press Refresh, and verify the new listing appears. Assert these explicit requests omit `session_id`. Existing backend snapshot pagination coverage remains in place.

**Status:** Resolved by merged PR #311 (`8a789a0b96e120f57e35cb0b70aa8baa23c05a03`). The frontend now requests a fresh snapshot for explicit open, Refresh, and Comics root navigation, while pagination preserves its snapshot. The Playwright root-directory regression passed in PR Application CI run #1446 (all seven jobs passed). Post-merge Application CI run #1447 is in progress; final post-merge verification remains pending. Nested-folder behavior has not been field-tested.


### CR-020: Replace Cover paste depends on focus within the drop area

**Severity:** Medium, primary clipboard workflow is unreliable  
**Area:** `frontend/src/MetadataEditor.tsx`, `frontend/e2e/workflows.spec.mjs`

The Replace Cover paste handler was attached directly to the drop area. This required the browser's focused element to be that specific target, making paste fail when focus moved elsewhere in the modal. The previous regression test dispatched a synthetic paste event directly on the drop area and therefore did not verify the actual modal-wide interaction.

**Approved correction:** While Replace Cover is open, register a temporary document-level capture-phase paste listener. Accept only clipboard file items whose MIME type is an image, route them through the existing `chooseReplacementCover` function, and remove the listener when the modal closes. Do not intercept text-only paste events or change the Browse Image, drag-and-drop, pending-file, or metadata-save paths. Do not force focus onto a particular paste target.

**Regression coverage:** Open the modal, dispatch an image paste event at the document level without clicking or focusing the drop area, and verify the pending replacement preview appears. Also retain drag-and-drop, Browse Image, removal, and listener-lifecycle coverage.

**Status:** Resolved by merged PR #314 (`1df9e352554b57f77d800c95b22b6c1671a3b367`). The modal-wide document paste listener accepts image clipboard files without requiring focus on the drop area and is removed when the modal closes.

### CR-021: Move manual destination overrides outlive selection changes

**Severity:** Low, confusing destination-selection behavior  
**Area:** `frontend/src/MoveWorkspace.tsx`, `frontend/e2e/workflows.spec.mjs`

The Move workspace remains mounted while the shared selection changes. Its per-comic `overrides` state therefore survived deselection, so removing and reselecting a comic did not restore the saved-Series/remembered-destination preview. The row-level Clear override / Use saved destination action duplicated the desired reset behavior and made selection state less predictable.

**Approved correction:** Treat a manual destination override as belonging to the current selection. Filter overrides to currently selected paths for preview and apply requests, prune state when paths leave the selection, and remove the row-level clear action. Reselecting a comic then uses the normal saved XML Series and remembered destination logic. Do not change manual folder selection or backend destination history.

**Regression coverage:** Choose a manual destination, deselect the comic, and reselect it. Verify the remembered destination is restored, the preview request no longer contains the stale override, and no clear-override action is shown.

**Status:** Resolved by merged PR #315 (`2d52af86babd94ea7b8d84094654444320e1079f`). The regression and all seven PR checks passed in Application CI run #1460; all seven post-merge checks passed in run #1461.

## CI performance optimization review

**Baseline:** `main` at `54bb4796f556c2086126a2582d03c1afe08371a7`; post-merge Application CI run #1522 completed successfully.

The first implementation attempt moved Playwright into a manually edited npm lockfile. CI showed that this lockfile was not consistent with npm's dependency graph: `npm ci` failed because `fsevents@2.3.3` was missing. The attempted CLI installation also exposed incomplete binary metadata. The package manifest and lockfile changes are therefore reverted instead of continuing to hand-edit generated dependency metadata.

The revised approach retains the existing pinned `npm install --no-save --package-lock=false @playwright/test@1.56.1` step and caches the Chromium browser directory using the runner OS and Playwright version. It installs Chromium system dependencies on every runner and downloads the browser only on a cache miss. Full tests, build, repository-integrity checks, Compose/branding validation, PR Docker build/smoke test, and post-merge validation/publishing remain enabled. Verify the cache miss and cache hit paths in CI before claiming a measured speedup.


### CR-022: Workspace-operation regression tests asserted before mock completion

**Severity:** Medium, PR CI blocker  
**Area:** `frontend/e2e/workflows.spec.mjs`

Application CI run #1653 exposed three failures in the new workspace-operation Playwright tests. The individual-save test checked the shared mock request log while its higher-priority route handler was deliberately holding the request before calling `route.fallback()`, so the mock log could not contain the request yet. The Bulk Edit test used an accessible-name locator that did not reliably identify the text input inside a label that also contains a checkbox. The Move test moved the only comic, then expected Edit to be enabled even though no comic remained available to edit.

**Correction:** Remove the premature mock-log assertion and use the route-start promise as the synchronization point. Locate the Bulk Edit text control within its field row while excluding the checkbox. Give the Move test a second comic so the post-move Edit-enabled assertion verifies that the operation lock was released while another comic remains available.

**Verification:** Changes committed to PR #349 in `ae2ea3e95a91f11f5301fd0aef0fef2cb01dd169`. A fresh Application CI run for this commit is required; no passing result is claimed yet.

### CR-023: Move left the active comic pointing at a removed result

**Severity:** Medium, PR CI blocker  
**Area:** `frontend/src/App.tsx`, `frontend/e2e/workflows.spec.mjs`

Application CI run #1655 passed 29 browser workflow tests but failed the Move navigation-lock regression after the move request completed. The Move completion handler filtered moved comics from React state, then chose a replacement active comic using the render-time `results` snapshot. This could leave `activeResultPath` referring to a comic that had just been removed, keeping Edit disabled even after the operation lock was released.

**Correction:** Choose and validate the active comic from the same current result array used by the `setResults` updater. Preserve the current active comic when it remains available; otherwise select the first remaining valid inspection, or clear the active path when no results remain. The existing Move Playwright regression exercises the remaining-comic case.

**Verification:** Awaiting a fresh Application CI run for the correction.

### CR-024: Mobile Bulk Edit and Move modals bypassed the shared operation lock

**Severity:** Medium  
**Area:** `frontend/src/App.tsx`

Review of the full desktop/mobile diff found that the mobile modal instances of Bulk Edit and Move did not receive the parent operation-busy callback. As a result, the shared navigation lock covered their desktop counterparts but not the mobile archive writes. Mobile Bulk Edit also did not await the parent inspection update or clear the matching Identify proposal after a successful save.

**Correction:** Wire the mobile Bulk Edit and Move instances to the same parent-owned operation-ID set. Make mobile Bulk Edit await the parent inspection update and clear only the saved comic's Identify proposal, matching the desktop path.

**Verification:** Awaiting fresh Application CI for the updated PR head.

### CR-025: Move fallback selection updated state from inside a state updater

**Severity:** Medium, PR CI blocker  
**Area:** `frontend/src/App.tsx`

Application CI run #1659 reproduced the Move regression: 29 browser tests passed, but Edit remained disabled after the Move request completed. The prior correction called `setActiveResultPath` and `setSelectedResultsPage` from inside the `setResults` updater. Scheduling related React state updates from inside another state updater made the completion sequence unreliable for this path.

**Correction:** Calculate the remaining results from the stable render snapshot while workspace navigation is locked, then update the results, active path, and selected page as separate state updates. Preserve the current active path if it remains among the valid results; otherwise select the first remaining valid inspection or clear the active path when none remain.

**Verification:** Awaiting fresh Application CI for the updated PR head.


### CR-026: Move navigation lock waited on an unnecessary IndexedDB cache migration

**Severity:** Medium, PR CI blocker  
**Area:** `frontend/src/App.tsx`, `frontend/src/shared/inspectionStore.ts`

Application CI run #1661 again passed 29 browser workflow tests and failed only the Move navigation-lock regression. The Move completion callback awaited `movePageNames` for every moved comic before returning to `MoveWorkspace`, whose `finally` block releases the parent navigation lock. These comics are removed from the current inspection results immediately after the move. Their page-name cache is not needed by the active workspace, and a future inspection at the destination path repopulates it from the archive. Making navigation wait for this non-authoritative IndexedDB cache migration unnecessarily coupled workspace availability to browser storage.

**Correction:** Remove the cache migration from the Move completion path. Update the result list, active comic, page, and bulk selection directly after the successful archive move. The next inspection at the new path rebuilds page names using the existing inspection flow. This keeps the lock until the authoritative archive response and parent result-state updates have been applied, without waiting on unrelated browser cache I/O.

**Verification:** Awaiting fresh Application CI for this correction. No passing result is claimed yet.


### CR-027: Move lock regression fixture inspected only one comic

**Severity:** Medium, PR CI blocker  
**Area:** `frontend/e2e/workflows.spec.mjs`

Application CI run #1662 again failed only the Move navigation-lock test. The prior fixture configured a second comic in the file picker, but `openComic(page)` inspected only the first comic. Moving that only inspected result correctly left no active comic, so the Edit navigation control remained disabled after the operation lock was released. The test was asserting comic availability, not just lock release.

**Correction:** Update the Move regression setup to select and inspect both comics before starting the move. After the first comic is moved, the second inspected comic remains available, allowing the test to distinguish an operation lock that failed to release from the expected no-active-comic state.

**Verification:** Application CI run #1664 (commit `964a6f9ec68e4ff95b33b7a49efa6d4d59233f66`) passed all seven jobs, including the browser workflow regression suite and repository integrity. The corrected two-comic fixture passed.


### CR-028: PR #354 regression assertions did not match the existing XML contract and scoped UI

**Severity:** Medium, Application CI blocker  
**Area:** `backend/tests/test_comicinfo_xml.py`, `frontend/e2e/workflows.spec.mjs`

Application CI run #1706 for PR #354 reported 505 backend tests passing and two failing, plus 32 browser tests passing and one failing. The metadata contract test assumed every editable field must appear in a standard metadata group, but the new ComicForge-owned `OfficialSeries` field is intentionally editable while remaining outside standard groups and Bulk Edit. A second assertion incorrectly expected the save-normalization path to reject unknown legacy XML, although the established contract deliberately discards unsupported elements during save; direct pinned-XSD validation remains responsible for rejecting unsupported XML. The browser regression used an unscoped `.metadata-field-name` locator, so the newly added Series edit button was counted alongside the Issue title search control.

**Correction:** Keep `OfficialSeries` editable and outside standard groups, explicitly exclude ComicForge extensions from the standard-group equality assertion, and assert that save normalization discards unrelated legacy elements. Scope the browser assertion to the Issue title label itself. No production behavior is changed by these test corrections.

**Verification:** Application CI run [#52044227499](https://github.com/jerrykid480/comicforge/actions/runs/52044227499), on head `bd25c94e42c86897d16b78ca11d479436fed2916`, passed all seven jobs. Backend pytest: 507 passed, 1 warning. Frontend matching tests: 6 passed. Playwright browser workflows: 33 passed. TypeScript/Vite production build passed, transforming 1,592 modules. Repository integrity, Compose validation, branding validation, Docker build, and Docker smoke test passed. PR #354 subsequently merged as `4e6bc4f385465a58cb35e66c814b7e7e2d6c220a`.


### CR-029: Follow-up CI exposed a regex dependency and a non-unique label locator

**Severity:** Medium, Application CI blocker  
**Area:** `services/identification_history.py`, `frontend/e2e/workflows.spec.mjs`

Application CI run `52043971814` reported three backend failures because `update_series_start_year` still uses `re.fullmatch` to validate canonical four-digit years. Removing the TMNT-specific regular-expression alias had also removed the module import, although the year validator remains required. The frontend browser suite failed because the Issue title geometry assertion selected two labels within the scoped field container.

**Correction:** Restore the `re` import for year validation only. `normalize_series` remains a direct call to the shared `match_key`, so no franchise-specific alias is reintroduced. Narrow the browser assertion to the first label in the Issue title field. These are targeted corrections, with no intended behavior change to series matching or metadata editing.

**Verification:** The corrected PR #354 head passed Application CI run [#52044227499](https://github.com/jerrykid480/comicforge/actions/runs/52044227499), after which PR #354 merged as `4e6bc4f385465a58cb35e66c814b7e7e2d6c220a`.


**PR #354 final verification:** The successful Application CI run was associated with the exact PR head. The diff contained only the approved OfficialSeries feature, its targeted TMNT alias removal, regression coverage, and corresponding project documentation. PR #354 merged as `4e6bc4f385465a58cb35e66c814b7e7e2d6c220a`.

## Documentation-only CI gating

The Application CI workflow always runs repository integrity checks and its change-classification job. When every changed path is a Markdown file or is under `docs/`, backend tests, frontend tests and production build, branding validation, Compose validation, and Docker build/publish are skipped. Any non-documentation path, including `.github/workflows/**`, application code, dependencies, configuration, or Docker/build inputs, enables the full validation path. Manual `workflow_dispatch` runs always enable full validation. The classifier includes executable assertions for representative documentation and non-documentation paths.

### CR-030: ComicVine cover uncertainty incorrectly rejected saved IDs and expanded filename searches

**Severity:** High  
**Area:** `backend/archive_manager/services/cover_hash.py`, `services/cover_matching.py`, `api/providers.py`

**Finding:** The saved-ID verifier treated every cover result other than `match` as a negative identity signal. Consequently, `inconclusive` and `unavailable` comparisons rejected otherwise consistent saved ComicVine IDs and triggered broad searches. The same branch treated every non-match as a cover failure, which enabled deep-search behavior. Separately, filename parser alternatives were added whenever `use_filename_parser` was enabled, even when the request query represented valid XML metadata.

**Correction implemented in PR #357:** Add contrast-normalized local and provider hash representations while preserving the existing strong/probable thresholds and strong-mismatch classification. Bump the matching algorithm/cache version so old provider hash records cannot be mistaken for the expanded cache format. Only an explicit strong `mismatch` is negative cover evidence and triggers cover-driven deep search. An inconclusive or unavailable cover is neutral when the saved issue exists and the request has a local comic path; a missing saved issue or missing local path remains unverified. Keep valid XML query identity authoritative, use filename-derived series interpretations only when the request query is recognizably the filename fallback, and use filename data to fill missing issue/year/format/title/publisher fields.

**Regression coverage added:** Contrast-normalized hash representation and brightness-washout similarity; preserved different-cover rejection; neutral inconclusive/unavailable saved-cover outcomes; official-series query precedence over unrelated filename readings; filename completion without series replacement.

**Verification:** Application CI run #52050946480 on PR head passed all seven jobs: 516 backend tests, six frontend identification tests, 33 browser tests, production build, repository integrity, Compose/branding validation, and Docker build/smoke test. Post-merge Application CI run #52051213934 on merge commit `7e0e08fd882fa6665f3bff35dce9717cd014a2b9` also passed all seven jobs. Existing match thresholds were retained. No runtime performance benchmark has been run, so no latency claim is made.


### CR-031: Official Series copy action was moved into the input

**Severity:** Low, metadata editor usability regression  
**Area:** `frontend/src/MetadataEditor.tsx`, `frontend/src/styles.css`, `frontend/e2e/workflows.spec.mjs`

The Copy Series action was changed from its original button beside the Official series name label to an icon embedded inside the input. The owner requested restoration of the original placement.

**Correction:** Restore the icon-only Copy Series control beside the Official series name label, above the input. Keep its existing behavior: copy the current Series draft into Official series without saving. Remove the input-overlay wrapper and its styling.

**Regression coverage:** The browser workflow verifies the icon-only button appears beside the Official series name label, has an accessible name, and that the input-overlay wrapper is absent. The existing copy-and-save assertions continue to verify that only `official_series` is saved.

**Verification:** The copy-control correction was completed in merged PR #370. The later approved placement beside the Series edit pencil, with visibility limited to the expanded Official Series editor, was implemented with browser regression coverage in merged PR #402.


## Phase 2, shared archive-entry rules (complete, PR #371 merged)

**Observed duplication:** Archive member path normalization, `ComicInfo.xml` basename matching, image extension checks, root-level `__MACOSX/` exclusion, and natural-sort key construction were repeated across archive inspection, CBZ writing and conversion, cover replacement, legacy metadata migration, and post-save metadata verification. The copies were not all expressed identically, increasing the risk that one workflow would interpret a member differently from another.

**Root-cause review:** The differences are mostly representation duplication rather than evidence of a desired behavior distinction. Existing contracts include both ZIP and RAR entry protocols, explicit regular-file predicates when available, case-insensitive ComicInfo basename matching, mixed slash handling, root-only case-sensitive macOS metadata exclusion, and the established case-folded natural sort. The shared file classifier preserves the previous inspector's explicit `is_file` check and falls back to the existing directory protocol when the archive library does not expose one. These contracts are now captured by focused helper tests before the consumers are fully migrated.

**Chosen approach:** Add a small dependency-free `services/archive_entries.py` module. Keep archive safety validation separate, since it rejects unsafe names and declared resource costs rather than classifying valid entries. Keep archive reading/writing and transactions in their existing owning services. The shared helpers operate on archive directory records and do not extract members or perform writes.

**Rejected alternatives:** Do not merge archive safety validation into the new module, introduce a general archive abstraction, or alter the accepted path/case rules. Those changes would broaden the phase and risk changing security or compatibility behavior without necessity.

**Regression coverage:** Tests exercise slash normalization, ZIP and RAR-style directory protocols, ComicInfo basename matching, image extensions and macOS filtering, natural ordering, an inspection integration case, and a source-level guard against duplicating the relevant literals in consumers. Existing archive inspector, CBZ writer, legacy migration, and archive safety suites remain required.

**Verification:** PR #371 merged as `112601ceb6f0ed83dc78a516e0e70ddc15ea0927`. PR Application CI run #1770 and post-merge Application CI run #1771 passed all seven jobs. The phase is complete.


## Database ownership redesign review (approved, implementation in PR #373)

**Observed ownership mismatch at the PR #372 baseline:** `comicvine_series` and `series_move_destinations` were durable application-owned records, but their services created and accessed these tables in `/config/cache/application.sqlite3`, beside expiring provider cache entries. The cache implementation reset only `cache_entries` and cleared only cache-entry rows, so history was not deleted by those operations. However, durable history still shared the cache file and was initialized from ordinary service connection functions. The ownership boundary was implicit rather than structural.

**Current implementation reviewed:** `storage_paths.py`, `app_settings.py`, `cache_store.py`, `identification_history.py`, `move_history.py`, `discovery_store.py`, `job_store.py`, `main.py`, the cache and jobs APIs, and frontend `inspectionStore.ts`. Current behavior includes a 365-day inactivity TTL for ComicVine series history, no current expiry for Move destination history, a 10-minute discovery snapshot TTL with bounded sessions, and durable Auto Run job recovery/retention.

**Chosen proposal:** Retain four backend database files and browser IndexedDB. Reuse the existing `/config/settings.sqlite3` as the application-owned database for `app_settings`, `comicvine_series`, and `series_move_destinations`. Keep `/config/cache/application.sqlite3` for `cache_meta` and `cache_entries` only. Keep Discovery and Jobs isolated. Keep current paths to avoid cosmetic renaming and operational churn. Full table definitions, initialization expectations, connection settings, frontend state boundaries, and acceptance tests are recorded in `docs/DATA_MODEL.md`.

**Fresh-install constraint:** The owner has confirmed that the next Docker rollout will use a fresh `/config` and does not need existing user data. Therefore, the proposed rollout does not need a data-copy migration from the old cache database. This is not permission to discard data from an already deployed volume without the owner's chosen reset. The fresh-install assumption applies to the owner's planned test rollout.

**Rejected alternatives:** Do not combine all stores into one database; do not merge Jobs with application settings; do not merge Discovery with provider cache; do not add a fifth database; do not rename database paths as part of this work; do not introduce an ORM or universal migration framework without evidence. Do not homogenize SQLite pragmas, transaction scopes, connection lifetimes, or locks.

**Implementation risks and required tests:** At the PR #372 baseline, identification and Move history connections ran table DDL on each open. PR #373 moves that DDL into explicit application database initialization and keeps ordinary history connections DDL-free. Tests cover empty application schema bootstrap, idempotent initialization, table ownership, cache clear isolation, exact history normalization and expiry, and Move batch-conflict behavior. Existing Discovery TTL/session, Jobs recovery/retention, integrity, and API regression suites remain required in CI.

**Implementation and verification in merged PR #373:** Added `services/application_database.py` to own the three application tables and common application connection options. `AppSettingsStore` initializes the application schema. `identification_history` and `move_history` connect to the settings database without table DDL in their connection functions. Regression tests cover bootstrap, idempotency, cache isolation, identification history, and Move normalization/conflict behavior. No old-data migration was included. PR Application CI run #1789 passed all seven jobs. Backend pytest reported 537 passed with one existing duplicate-ZIP-name warning; frontend identification/browser regressions and build, repository integrity, branding, Compose validation, Docker build, and Docker smoke test passed. PR #373 merged as `c44d26d4d4d32a381ba26e4e161b777ce80ec4c8`.

## Phase 3, shared SQLite connection setup (approved, implementation in PR #375)

**Observed duplication:** Application, provider cache, Discovery, and Jobs connection methods independently opened SQLite connections with the same 30-second timeout, `sqlite3.Row` row factory, and 30,000-millisecond busy timeout. The application settings, ComicVine history, and Move history services already share the application database connection function.

**Root-cause and boundary review at the Phase 3 baseline:** The duplicated setup is limited to those three common options. At that time, provider-cache initialization enabled WAL before requesting incremental auto-vacuum, leaving fresh databases at `NONE`. That behavior was subsequently corrected in PR #378, which configures auto-vacuum before WAL and verifies fresh and existing WAL databases. The current initialization order is documented in `ARCHITECTURE.md` and `docs/DATA_MODEL.md`. Discovery enables WAL and foreign keys; Jobs enables WAL, foreign keys, and `synchronous=FULL`; the application database enables WAL during explicit schema initialization. Each store owns its path, schema lifecycle, locks, connection scope, and transaction behavior. Discovery and Jobs use explicit transaction boundaries, including `BEGIN IMMEDIATE`, that must not move into a generic helper.

**Chosen approach:** Add `services/database.py` with one `connect_database(path)` function that opens the supplied path using the common timeout, sets `sqlite3.Row`, and applies the common busy timeout. Application, cache, Discovery, and Jobs connection functions delegate to it, then apply their existing store-specific PRAGMAs unchanged. The application settings, identification-history, and Move-history services continue to use `connect_application_database()`, which delegates to the shared helper while retaining application path selection and initialization ownership.

**Rejected alternatives:** Do not add a universal configurable connection framework, connection pool, ORM, unified migration runner, or shared transaction abstraction. Do not move schema initialization, paths, locks, commit/rollback behavior, or connection closing into the helper. Do not alter database files, schemas, cache policy, Jobs retention/recovery, or API behavior.

**Regression coverage:** Add focused tests for common connection defaults and verify that the helper does not enable WAL, foreign keys, or change synchronous mode on its own. Verify effective store-specific settings for application, cache, Discovery, and Jobs. Existing cache, Discovery API, Jobs lifecycle/recovery/retention, application settings, identification-history, and Move-history suites remain required.

**Verification:** PR #375 merged as `48075daa1bec0d557bf66ebabd9c67cc83662691`. Backend pytest reported 543 passed with one existing duplicate-ZIP-name warning. PR Application CI run #1808 and post-merge run #1809 passed all seven jobs, including frontend identification tests, 33 browser workflows, frontend production build, repository integrity, Compose and branding validation, Docker build, and Docker runtime smoke test. The post-merge `main` head was verified to equal the merge commit.


## Configurable ComicVine match destination (2026-12-27)

**Root cause:** The initial correction made the matched volume name authoritative for Series, but the preferred destination can differ by collection and user workflow.

**Correction:** Added the persistent Inspection preference `comicvine_match_to_official_series`, default OFF. OFF proposes the matched volume name in Series. ON removes Series from the proposal, preserving its existing value, and proposes the matched name in OfficialSeries. Manual Identify and Auto Run both apply the same setting through the shared metadata builder and the existing SQLite settings store. Auto Run now always uses the shared builder even when creator enrichment supplies Notes, while retaining the enriched Notes value. Search precedence remains OfficialSeries first, then Series.

**Regression found by CI:** Auto Run previously bypassed the shared builder when enrichment included Notes, which also bypassed the destination preference. The builder is now always applied, and the enriched Notes value is retained separately. Updated the older default-mode regression assertion to match the approved behavior of proposing the matched volume name in Series even when OfficialSeries is already populated.

**Compatibility:** The setting is seeded with OFF for existing and new installations through the existing settings default mechanism. No database migration is required. The setting is exposed under Settings → Inspection and saved through the existing `/api/settings` endpoint.

**Regression coverage:** Backend tests cover both shared-builder modes, Auto Run in ON mode (including the complete save payload retaining the pre-existing Series value), default OFF on settings initialization, and settings API persistence. The Metadata Editor exposes the OfficialSeries proposal through its existing Use match selection mechanism. Implemented in merged PR #401 (`1c68eaa1c0f4d8a2f64d1e1762deb1f7cd51a57c`).


## Approved implementation follow-up, 2026-12-27

The owner approved findings 1, 2, and 6 for focused implementation.

- **Finding 1, runtime coverage (historical PR #409 configuration, narrowed by PRs #512 and #523):** the backend suite initially ran on Python 3.11, 3.12, and 3.15. Current backend CI runs only on Python 3.15, matching the Docker runtime. Frontend production build, unit tests, mocked Playwright workflows, and full-stack browser integration now run together on Node 26.
- **Finding 2, pHash calculation:** The 32 by 32 DCT cosine basis is precomputed once. Multiplication and accumulation order are retained. The existing ComicTagger-compatible golden hash remains, and new deterministic image cases compare the optimized hash bit-for-bit with the former implementation. No hash thresholds, image inputs, transformations, or identity-selection rules change.
- **Finding 6, browser integration:** A dedicated Playwright configuration starts the real FastAPI backend and production Vite preview, using a copied synthetic CBZ fixture and isolated temporary config/comics directories. The browser opens the comic through the real mapped-folder API, edits Series, saves ComicInfo.xml, then re-inspects the archive through the real API to verify persisted XML and returned inspection data. Existing API-mocked Playwright tests remain unchanged and continue to cover the broader UI.

**Historical validation:** PR #409 originally passed its 10-job matrix, including backend tests on Python 3.11, 3.12, and 3.15. The later CI decision in PR #512 narrowed backend execution to Python 3.15 only, matching the Docker runtime; Node 26 frontend coverage and the Python 3.15/Node 26 full-stack integration remain. The earlier isolated DCT benchmark is not an end-to-end speed claim. No measured full ComicForge identification speedup is claimed until representative archive-level benchmarks are run.


**Branch-protection compatibility:** The single Node 26 frontend job is wrapped by the existing aggregate check, `Frontend identification tests and build`, preserving the required check context. The aggregate fails unless the frontend job succeeds. The backend aggregate remains unchanged.


## Legacy ComicInfo XML save reconstruction

A reported metadata-save failure showed that legacy lower-case elements such as `<writer>` were accepted by the case-insensitive reader but retained verbatim by the serializer. PR #410 corrected canonical casing and structure. The 2026-12-29 correction further separates inspection from saving: inspection and enabled legacy migration normalize source values into editor fields, while normal saves accept only complete metadata values and never parse or merge the old XML. Canonical page attributes are rebuilt from normalized page values, including case-insensitive legacy attribute names and validated boolean values. The pinned v2.0 XSD remains mandatory.


## Bulk Edit completion control

The completed Bulk Edit view previously replaced its footer actions with a Done button even though the header X already provided the same close action. Removed the duplicate button and retained the X as the sole close control after completion. The X remains disabled during archive writes, preserving the existing protection against closing while saves are in progress. A Playwright regression test exercises a successful save, confirms Done is absent, and closes through the X.


## Move destination apply-to-series option

The Move destination picker now offers **Apply to all selected comics in this series** when more than one selected comic shares the chosen comic's saved Series value. The option is enabled by default. Choosing a folder applies the same per-path destination override to those matching selected comics; unchecking it limits the override to the comic whose picker was opened. Comics without a saved Series value are never grouped together. Existing automatic preview refresh runs after the overrides change, so no separate preview refresh is required. The preview displays the saved ComicInfo.xml Series value and the remembered destination path loaded from the application SQLite database as a compact `Series → destination` pair, without repeated field labels. A temporary folder override still drives preview validation and the move request, but does not replace the persisted destination shown in that pair until a successful move records the new destination. The per-row destination picker action is an icon-only folder button with an accessible name and title of `Choose destination folder`.

**Regression coverage:** Added a browser workflow that selects two Batman comics, chooses a folder for one, and verifies both destination overrides are sent in the refreshed preview. The existing single-comic override and deselection cleanup tests remain in place. The folder-picker fixture also exposes the second selected comic at the comics root, ensuring the multi-select setup exercises the same file listing while folder browsing is enabled.

**Test setup correction:** Opening the file picker loads both comics into the file list, but does not add them to the bulk-action selection. The regression test explicitly selects both rows after opening Move, then verifies the two-row preview and that choosing one destination sends overrides for both selected comics.


## Compact Move destination rows

The Move preview keeps the saved `Series → destination` pair and the folder icon action, while removing per-row inline validation text and status labels that duplicate the footer's ready/unchanged/attention counts. A row's validation detail remains available as the folder button's hover title, so it does not consume vertical space. The folder action uses a compact 30px transparent control with a subtle hover border instead of the prominent filled secondary-button treatment. Narrow layouts keep the folder icon beside the row content rather than stretching it to full width.

**Regression coverage:** The Move preview browser workflow verifies that inline conflict text and per-row status labels are absent while the folder picker remains accessible by its existing button name. Existing Move destination, apply-to-series, preview-refresh, and completion workflows remain unchanged.


## Debounced Rename preview updates

Manual filename edits in the Rename workspace now refresh the selected-comic preview automatically after 400 ms without further typing. Rapid successive edits cancel the pending timer, so only the final filename state is sent to the rename-preview endpoint. The existing request sequence guard continues to prevent an older response from replacing a newer preview. Selection-triggered preview refresh and the explicit Refresh Preview action remain unchanged.

**Regression coverage:** The Rename browser workflow enters two successive filename values and verifies that only one automatic preview request is sent for the final value before applying the rename.


## Identify Stage 3 desktop layout

Stage 3 of the Identify workspace keeps the existing review content and actions, but uses a more compact vertical layout on the desktop view. The local and ComicVine covers remain side by side, with reduced cover height and tighter spacing around the comparison, match facts, and footer so the **Use this match** action can remain visible without scrolling at the 1536 × 1024 desktop viewport. Stages 1 and 2, the identification workflow, and narrow-screen behavior are unchanged.

**Regression coverage:** The multi-comic Identify workflow checks that both comparison cards and the primary review action fit within the 1024px viewport before accepting the match.


## Identify activity in the shared Activity Center

Identify no longer renders its own activity button, expandable log, or local-comic context strip. The existing Identify workflow stages, stage navigation, candidate selection, review content, and header progress indicators remain in place. Identify search and metadata-proposal messages are streamed into a session-only Activity Center operation titled **Identify**. The compact Activity Center header uses the operation's current two- or three-word action label when Identify is the single active operation, while other operation labels and the existing active-count/progress display remain unchanged. Opening Activity Center shows the full timestamped Identify log under Active operations; successful proposals move to Recent results, and closing or restarting Identify records a neutral cancelled result rather than leaving a stale active operation.

Action labels reflect the actual workflow: **Finding series**, **Choose series**, **Finding issues**, **Choose issue**, **Reviewing match**, **Preparing metadata**, **Metadata ready**, and concise failure states. Identify only prepares a metadata proposal here, it does not save ComicInfo.xml, so no save action is reported.

**Regression coverage:** The multi-comic Identify browser workflow verifies the context strip and workspace Activity button are absent, all three existing workflow stages remain visible, the compact header reports the current Identify action, and Activity Center displays the original detailed search log. Existing Stage 3 viewport and multi-comic proposal assertions remain unchanged.


## Compact workspace eyebrow headings

The six primary workspace headers now use a single uppercase eyebrow label instead of a larger secondary workspace title. The labels are **INDIVIDUAL EDITING** (Edit), **COMICVINE IDENTIFICATION** (Identify), **BATCH IDENTIFY** (Auto Run), **BATCH METADATA EDITING** (Bulk Edit), **BATCH COMIC RENAMER** (Rename), and **FILE MANAGEMENT** (Move). Existing descriptive subtitles, close controls, workspace content, navigation, progress indicators, and behavior remain unchanged. The eyebrow labels retain the existing orange styling and provide the accessible name for the corresponding workspace regions where applicable.

**Regression coverage:** Updated the workspace browser workflow assertions to expect the new labels and verify that the Edit workspace no longer renders the larger secondary title. Existing workflow actions and progress assertions remain in place.


The Bulk Edit footer no longer duplicates the header X with a Cancel button. The X remains the sole workspace close control and stays disabled during archive writes. The Cancel action inside the destructive clear-fields confirmation dialog remains, because it dismisses that confirmation rather than closing the workspace. Browser regression coverage verifies the footer Cancel button is absent and closes the completed editor through the X.


**Full-stack integration coverage:** Updated the live-API metadata-save browser test to expect the approved **INDIVIDUAL EDITING** eyebrow and verify the removed secondary workspace title is absent. This keeps the full-stack test aligned with the compact Edit header while preserving its metadata-save and archive verification.

## Identify stage labels in the workspace eyebrow

The orange Identify workspace eyebrow now reflects the active stage for the first and final steps: **STEP 1 - Choose the correct series** and **STEP 3 - Review candidate match**. The redundant stage-number eyebrow and heading are removed from those stage panels, while their explanatory text, candidate controls, comparison content, workflow navigation, and behavior remain unchanged. The middle Issues stage retains the general **COMICVINE IDENTIFICATION** eyebrow.

**Regression coverage:** The Identify browser workflow asserts the initial Stage 1 eyebrow and the Stage 3 eyebrow after entering review.


**Stage 2 action placement:** Removed both bottom navigation/action buttons from the Issues stage. The **Review match** action now sits in the workspace header immediately beside the close (X) control and remains disabled until an issue is selected. Selecting an issue only selects it; the user advances to Stage 3 with the header action. The footer retains its candidate count only. The browser workflow verifies the bottom buttons are absent and uses the header action to enter review.


## Identify review action in the workspace header

The Identify workspace keeps the Stage 2 **Review match** action in the header, grouped directly beside the close (X) control. In Stage 3, the same header position contains **Accept**, which applies the selected ComicVine match using the existing metadata proposal flow. The Stage 3 footer no longer contains **Back to issues** or a duplicate acceptance action. The footer retains its status text. Stage 2 and Stage 3 action prerequisites remain enforced, and the three-stage selection and review workflow is otherwise unchanged.

**Regression coverage:** The multi-comic Identify browser workflow verifies that Stage 2 and Stage 3 each render exactly two header actions in the shared action group, that the Stage 3 back action and footer buttons are absent, that the review comparison and Accept action fit within the desktop viewport, and that Accept applies the proposed match through the existing flow.


## Rename filename formatter modal

The Rename workspace no longer displays the filename pattern or formatter controls inline above the preview. Its header places a hamburger icon button immediately beside the existing close (X) control. The hamburger opens a modal dialog containing the existing format pattern input, issue and volume number padding, insertable metadata tokens, settings save status, and live filename example. The formatter retains the existing automatic settings persistence and preview invalidation behavior. The modal closes through Done, its own X, backdrop click, or Escape; Escape closes the formatter first without closing the Rename workspace. The Rename preview and apply workflow remain unchanged.

**Regression coverage:** Desktop browser coverage verifies the header action group, hidden inline formatter, modal contents, automatic modal dismissal on Escape without closing Rename, and Done dismissal. Mobile browser coverage verifies the same modal opens from the header and remains usable at a narrow viewport.

## Ready-state highlight for workspace Start actions

The shared **Start** action in the workspace navigation receives a distinct orange highlight only while its existing availability checks allow it to be clicked. This applies consistently to Auto Run, Bulk Edit, Rename, and Move, including the responsive overflow menu and mobile navigation. The highlight is removed automatically when Start becomes disabled or busy. No operation prerequisites, availability rules, or execution behavior change.

**Regression coverage:** Browser workflows assert that Start is enabled and carries the ready-state class when Auto Run, Bulk Edit, Rename, and Move each reach their existing valid start state. The shared component and responsive menu markup remain unchanged beyond the ready-state class.

## Official Series in Bulk Edit

The ComicForge-owned Official Series field is available in Bulk Edit under a dedicated **Series identity** tab. It remains separate from the standard ComicInfo v2.0 metadata groups and retains the existing OfficialSeries XML tag and save contract. Selecting the field applies the entered value to every selected comic through the existing metadata save endpoint. The individual Metadata Editor field grouping and all other bulk-editable fields remain unchanged.

**Regression coverage:** Backend contract tests verify Official Series is included only in the Bulk Edit field groups. Browser coverage verifies the tab and field render, then checks that the selected value is included in the batch metadata save request.

## Mobile file drawer handle follows the panel

On mobile layouts, the file-selection drawer handle travels horizontally with the drawer edge. Opening the drawer moves the handle to the drawer's right edge; closing it returns the handle to its original position at the workspace's left edge. The existing handle appearance, arrow direction, drawer width, swipe gestures, backdrop, and file-selection behavior remain unchanged.

**Regression coverage:** The mobile Move workflow verifies that the handle center aligns with the drawer's right edge while open and returns to the workspace's left edge after closing. The closed-position assertion is relative to the workspace container, so it remains valid when the mobile workspace layout shifts during the action flow.


## Phase 4, archive lifecycle and filesystem hygiene, approved scope (2026-12-29)

The owner approved expanding Phase 4 beyond a shared archive-install transaction to an end-to-end filesystem lifecycle audit. The audit must cover Metadata Editor save/delete, Bulk Edit, Auto Run, Rename, Move, cover replacement, legacy metadata migration, and duplicate ComicInfo repair.

Initial source inspection confirms that Bulk Edit and Auto Run call the shared metadata-save service, so they should be verified through that common path rather than given duplicate transaction code. Cover replacement also enters the metadata-save path. Rename uses filesystem renames with reverse-operation rollback; Move uses a separate multi-file hard-link transaction with a completed-operation rollback list. Those path operations do not stage complete archive copies and must remain separate unless a reproducible defect is found. Legacy migration already installs a validated staged archive while retaining the original by rename. Duplicate ComicInfo repair stages and validates a replacement but its final install path currently uses direct `os.replace`, which is the principal single-archive rollback gap identified in the initial review.

The current metadata save/delete code has its own rollback preservation and cleanup paths. CBZ writer staging helpers create sibling temporary files and generally unlink them on failure; the full audit must verify all success, exception, and rollback-failure exits. The existing `safe_files.replace_file_atomically` helper has tests but no production call site in the reviewed tree; it copies the full staged archive again before replacement. Do not reuse it as the transaction abstraction. Remove it only after the final call-site and test review confirms it is obsolete.

### Required lifecycle map and acceptance checks

- Record each artifact's creation, owner, handoff, success cleanup, failure cleanup, and recovery-retention rule.
- Trace Auto Run and Bulk Edit through the shared save service, and cover replacement through the same path.
- Use same-directory rename or hard-link preservation where safe and supported; avoid an unnecessary second full archive copy.
- Keep operation-specific staging and validation in their existing services. Reuse the archive write lock without moving lock ownership or database transactions.
- Keep Move's batch rollback and Rename's path rollback independent from the single-archive transaction.
- Verify cleanup for every CBZ/CBR conversion and staging backend, including exceptions.
- On ordinary failure, leave the original archive byte-for-byte intact and remove operation-owned temporary artifacts. On rollback failure, retain recovery data and report its exact path.
- Never automatically delete ambiguous hidden files or possible recovery artifacts. Existing-folder cleanup requires a separate safe-identification rule.
- Add failure-injection coverage for staging, installation, final validation, restore, rollback failure, cleanup, and concurrent operations.
- Confirm the unused `safe_files.replace_file_atomically` call graph and tests before deciding whether to remove it.

No application code has changed in this approval/documentation update. Implementation remains pending review of the complete call graph and existing tests.


## Phase 4 implementation review, archive lifecycle and filesystem hygiene

Initial implementation merged in PR #508. The shared installer is deliberately limited to single-archive replacement, and callers retain their current staging, validation, locking, API and database responsibilities.

### Lifecycle map

| Workflow | Artifact lifecycle | Transaction and cleanup rule |
|---|---|---|
| Metadata Editor save | .archive-manager-update-* staged CBZ; cover replacement may additionally create .archive-manager-cover-* | Staging helpers own intermediate files. For existing CBZs, shared installer retains original by hard link or same-directory rename, installs and validates, then removes rollback data. On validation failure it restores the original. |
| Metadata Editor delete tags | .archive-manager-delete-tags-* staged CBZ | Existing CBZ uses shared installer and final-path validation. CBR conversion keeps the source until converted CBZ validation succeeds, then deletes the CBR. |
| Bulk Edit and Auto Run | No independent archive transaction; both reach the metadata-save service | Inherit the metadata-save lifecycle. No duplicate transaction implementation added. |
| Cover replacement | Uses metadata-save staging; CBR cover conversion may create a second cover-stage file | Intermediate cover stage is removed in a finally block. Existing CBZ install uses shared transaction; CBR source is retained until converted destination validation succeeds. |
| Legacy metadata migration | .archive-manager-legacy-migration-* staged CBZ | Streamed rebuild, validation, shared install, final-path validation, rollback cleanup. The outer finally removes the staged path on all exits. |
| Duplicate ComicInfo repair | .archive-manager-repair-comicinfo-* staged CBZ | Shared install now retains original, validates installed path, restores on validation failure, and cleans stage. |
| Move | No staged archive copy; destination hard link is created, then source link is removed | Existing multi-file completed-operation rollback remains separate. Source/destination must share a filesystem. |
| Rename | No staged archive copy; filesystem path rename only | Existing reverse-rename rollback remains separate. |
| CBZ/CBR staging backends | Sibling temporary conversion/patch files, including .archive-manager-stage-*, .archive-manager-cbr-convert-*, and delete-tag temporaries | Existing staging helpers clean temporary outputs on exception and transfer the completed file to the caller-owned stage path on success. Existing backend cleanup regressions remain. |

### Shared installer behavior and regression coverage

services/archive_transaction.py retains the original archive by same-directory hard link, avoiding a full archive copy. If hard links are unavailable, it uses a same-directory rename fallback. It installs the staged file and runs the caller's validator against the final path. If validation fails, it restores the original. If restoration fails, it leaves the only recoverable original at the reported path and raises ArchiveInstallError. The helper owns and cleans the staged path.

The current PR integrates this mechanism into CBZ metadata save, CBZ metadata deletion, legacy migration, and duplicate ComicInfo repair. CBR-to-CBZ conversion is intentionally separate because its source and destination paths differ; the original CBR remains until the new CBZ has passed validation.

New tests cover successful stage/rollback cleanup, final validation rollback, unsupported-hard-link fallback, installation failure, restoration failure with retained recovery data, metadata-save final-path validation failure, and duplicate-repair final-path validation failure. The legacy migration regression now verifies hard-link preservation rather than requiring an unconditional rename.

### Remaining audit and verification

- Application CI run #2518 passed all jobs. The backend suite reported 567 passed on Python 3.11; Python 3.12 and 3.15 backend jobs also passed. Frontend/browser tests on Node 22 and 26, repository integrity, Compose, branding, Docker build and smoke test passed. Post-merge run #2519 is being verified separately.
- Completed: scanned all 49 backend production Python modules for safe_files, replace_file_atomically, and sha256_file. No production references existed; references were limited to safe_files.py and its isolated test file. Removed both in PR #508. The utility copied the staged archive into another full-size temporary file before replacement, so retaining it would preserve an unused source of avoidable disk I/O.
- Cleanup failure from the OS is logged with the remaining artifact path. It is not safe to claim that a file can always be removed when the filesystem refuses unlink.
- No mapped library folders are scanned or cleaned. No ambiguous hidden or recovery files are automatically deleted.
- The shared installer includes a same-directory rename fallback when hard-link preservation is unavailable. Move retains its documented hard-link requirement. An exhaustive network/mounted filesystem matrix is outside Phase 4 scope.

No Move, Rename, archive format, API contract, metadata semantics, database boundary, or frontend behavior was intentionally changed.


### Post-merge verification

PR #508 merged as 22580b128300ddee8207a6b1d0360bd957ab790e. Its Application CI run #2518 completed successfully across repository integrity, backend, frontend/browser, Compose, branding, Docker build and Docker smoke-test jobs. The Python 3.11 backend run reported 567 passed. Python 3.12 and 3.15 also passed. The branch was based on main with no commits behind, and the merge commit is now main.

At this point the implementation and standard CI/Docker validation were complete. PR #510 finishes the source-level stale-artifact audit and documents the practical filesystem scope. No blanket cleanup was run, and no ambiguous hidden/recovery file is eligible for automatic deletion.



## Phase 4 completion review, 2026-12-29

**Status: Complete.**

PR #508 implemented the shared staged archive installer and integrated it into CBZ metadata save/delete, legacy metadata migration, and duplicate ComicInfo repair. Bulk Edit, Auto Run, and cover replacement continue through the existing metadata-save service. Move's multi-file hard-link transaction and Rename's path-only rollback remain unchanged.

The stale-artifact audit inventoried the app-owned hidden staging and rollback prefixes and traced their cleanup and recovery behavior. Normal operation paths clean up their temporary files. The shared installer removes rollback data after successful validation or ordinary restoration. If restoration fails, it retains and reports the recovery path. OS-level cleanup failures are logged with the remaining path. No startup sweeper or age-based deletion was added because filename and age cannot prove an artifact is safe to delete.

No mapped comic folders were scanned or modified. Hidden-file filtering is not treated as cleanup.

Validation passed:
- PR #508 Application CI #2518: 567 Python 3.11 backend tests; Python 3.12 and 3.15 backend jobs; Node 22 and 26 frontend/browser jobs; repository integrity, Compose, branding, Docker build, and Docker smoke test.
- Post-merge Application CI #2519 and #2521 passed.
- PR #510 documentation CI #2522 passed repository integrity and documentation-required checks.

The standard CI/Docker path and failure handling are the required Phase 4 validation. An exhaustive host/network filesystem matrix is not required for ComicForge. The installer stages beside the archive and falls back to same-directory rename if hard-link preservation is unavailable. Move retains its documented same-filesystem hard-link requirement. No compatibility guarantee is made for unusual network or mounted filesystems beyond their own operation guarantees.

No archive format, Move behavior, Rename behavior, API contract, metadata semantics, database boundary, or frontend behavior was changed by the Phase 4 follow-up.


## Auto Run missed-completion popup removal, 2026-12-29

Removed the startup check and modal that announced an Auto Run completed while the browser was closed. The dedicated `/api/jobs/latest-finished` endpoint and its single-use job-store snapshot query were removed with their tests because no other client consumed them. Persistent Auto Run records and item details remain available through the existing jobs history API and Activity Center. Active-job reconnection and the in-session Auto Run completion UI are unchanged.

Regression coverage verifies startup does not request the missed-completion endpoint or render the modal. Existing Activity Center history and active-job recovery tests remain in place.


## Python CI runtime alignment, 2026-12-29

The backend test suite now runs once on Python 3.15, matching the Docker runtime (`python:3.15-slim-trixie`). Python 3.11 and 3.12 backend matrix legs were removed. The branding JSON validation job also uses Python 3.15. Node 22 and 26 frontend jobs, the full-stack integration test, and all other CI validation remain unchanged. The package metadata declaration `requires-python = ">=3.11"` was intentionally left unchanged; CI coverage is now explicitly focused on the deployed application runtime rather than claiming tested compatibility across that broader install range.


## Phase 5 service/API layering, 2026-12-29

**Status: Complete in merged PR #514.** The current source audit confirmed that Auto Run imported request models and orchestration functions from `api/providers.py`, and mapped-comic inspection from `api/files.py`. Rename and Move preview/execution logic also lived in `api/files.py`. Service modules `mapped_paths.py` and `metadata_save.py` raised FastAPI `HTTPException` directly.

The approved correction is a focused service-boundary extraction, not a general backend rewrite:

- `services/identification_engine.py` owns ComicVine identification orchestration. `api/providers.py` retains request models, routes, and HTTP error mapping. Auto Run calls the engine directly.
- `services/comic_inspection.py` owns mapped archive inspection and its existing legacy/duplicate metadata repair behavior. The API endpoint adapts its validated request; Auto Run calls the service directly.
- `services/rename.py` and `services/move.py` own their respective previews, validation, filesystem operations, and operation-specific rollback. `api/files.py` remains the route and request-validation module.
- `services/application_errors.py` provides framework-independent application errors. The FastAPI application maps those errors to the existing `{"detail": ...}` response shape and status code.
- The shared cache instance is owned by the cache service module and imported by both API and service code.

**Non-negotiable preservation:** Keep existing API paths, request validation, response bodies/statuses, ComicVine ranking and thresholds, saved-ID and cover verification, history writes, rate limiting and cache semantics, Auto Run job lifecycle/retry/persistence, archive-write locking, Rename rollback, Move's no-overwrite same-filesystem hard-link transaction, and Phase 4's separate single-archive transaction. Do not add a generic filesystem abstraction or change database schemas.

Regression coverage includes service-level identification tests, API error translation, a guard against Auto Run/API coupling, existing mapped inspection tests, and existing Rename/Move rollback tests. **Validation:** Application CI run #2540 passed all 10 jobs. The backend suite reported 567 passed on Python 3.15. Frontend identification/unit and Playwright browser tests passed on Node 22 and 26, and the full-stack browser integration passed on Node 26. Repository integrity, Compose configuration, branding validation, Docker image build, and Docker smoke test passed. The PR had no unresolved review threads and no merge conflicts.


## Phase 6, shared application contract

The Phase 6 implementation consolidates the backend-owned application values that were duplicated between API validation, services, and frontend behavior.

- Added `services/app_contract.py` and `GET /api/app-contract` for the 500-item limit, rename defaults/padding values, and Auto Run lifecycle states.
- Added `services/job_contract.py` as the canonical backend job/item status registry, used by SQLite status constraints and worker result validation.
- Added a typed frontend contract loader with an offline fallback. The Activity Center now classifies Auto Run jobs from contract-provided active/error states, and Auto Run item status is a TypeScript union.
- Centralized rename padding validation across Settings, rename request models, and the rename service. Value 1 is now rejected consistently instead of passing API validation and failing later in the service. Defaults remain issue 3 and volume 2.
- Reused `services/file_fingerprint.py` in cover-preview ETag generation and local cover-hash cache keys. No archive-content hashing or extra file reads were introduced. The local cover-cache version was advanced to avoid reusing entries from the prior key representation.
- Workspace action IDs remain in the frontend menu library. They are navigation behavior, not backend application contract data.
- No OpenAPI generation, dependencies, database schema changes, or existing response-shape changes were introduced.

Regression coverage verifies the contract payload, allowed and rejected padding values across all request boundaries, preserved defaults, cover-cache fingerprint reuse, and the service/API dependency boundary.

**Status and verification:** Complete in merged PR #515. Application CI #2551 passed all 10 jobs, including 579 backend tests on Python 3.15, Node 22/26 frontend and browser suites, full-stack integration, repository integrity, Compose, branding, Docker build, and Docker smoke test. Post-merge Application CI #2552 passed; Docker publish succeeded and the post-merge smoke-test step was skipped by workflow design. The latest repository baseline is recorded at the top of this document.


## Auto Run Dry Run proposals available in Edit (#524)

**Root cause:** The Auto Run processor already returned and durably stored `proposed_updates` and `series_year` for Dry Run items whose outcome was Changes. The Auto Run frontend item type and polling callbacks did not forward those fields into the App's existing path-keyed `identifiedMatches` state, so Edit never received a review proposal.

**Implementation:** Auto Run now defaults to Dry Run whenever its workspace is opened, while Normal Run remains an explicit choice. Forward each completed Dry Run Changes result once into the existing Identify proposal map. Edit reuses the existing Metadata Editor proposal toggles and per-comic selected-field state. The editor now applies a restored proposal on mount over an existing unsaved draft rather than skipping it because the proposal was already present at initial render. No backend behavior, API response, database schema, archive write, or separate persistence store was added.

**Regression coverage:** A Playwright workflow verifies Dry Run is the default, verifies Normal Run requires explicit selection in the separate normal-run test, runs a Dry Run, and returns to Edit to review proposed issue and Story & Content fields through their per-field Use match controls. It changes a field selection, switches to another comic, and returns to confirm the proposal and selection remain. The test starts with an existing unsaved Edit draft to verify proposal application does not discard unrelated draft state. Application CI run [#52650842120](https://github.com/jerrykid480/comicforge/actions/runs/52650842120) passed all nine jobs, including Node 26 browser workflows, Python 3.15 backend tests, repository integrity, Compose, branding, and Docker build.


## Changes label scope correction

The shared Selected Files Changes label is not derived from the retained Dry Run proposal state. It remains a transient Auto Run workspace status and clears when the user leaves Auto Run. The Dry Run proposal itself remains available in Edit through the existing per-comic Identify state, with its normal per-field Use match controls. Regression coverage continues to verify proposal review and retention in Edit, without requiring the Auto Run status label to persist across workspaces.

## Pending Edit highlight on workspace return

Pending metadata changes are held in the parent app state keyed by comic path. The Selected Files row applies its green pending-save highlight from that shared state, independent of the active comic. The Auto Run `Changes` label is separate, transient, and shown only while Auto Run is active.

## Rename workspace formatting scope

**Behavior clarification:** The filename formatter opened from the Rename workspace edits only the current rename job. Its format and padding are kept in job-local frontend state and are sent only with that job's preview and apply requests. They do not update permanent application preferences. The default values are loaded from Settings when a new rename workspace session opens. Permanent defaults are changed only in Settings, under File renaming.

**UI clarification:** The Rename formatter explicitly states that its choices apply only to the current job and directs users to Settings, then File renaming, to change defaults for future jobs. Its live example uses the temporary job values.

**Regression coverage:** A Playwright workflow edits the Rename workspace format, verifies no settings PUT changes the saved default, and confirms the Settings screen still displays the original default. The existing Settings persistence test continues to verify that edits made inside Settings are saved and restored after reload.


## Pending Edit highlight scope correction

**Root cause:** The pending-draft state was already retained in the App by comic path, and the row already had a green pending-save class. The row renderer incorrectly reused that pending-draft state to render the Auto Run `Changes` label in every workspace. The existing regression covered only one comic and checked the class, not the computed green background or multi-selection behavior.

**Correction:** Keep the existing path-keyed pending-draft map and green row class. Render Auto Run status labels only while the Auto Run workspace is active, using only the transient Auto Run status map. Edit displays no Auto Run `Changes` label. No new state, file scan, or storage layer is added.

**Regression coverage:** The Playwright workflow edits the second comic in a two-comic selection, enters Auto Run and returns to Edit, verifies the second comic still has the actual green background while the clean first comic does not, verifies no Auto Run status label appears in Edit, and reopens the second comic to confirm its draft value remains. Save/discard behavior and Auto Run status rendering remain on their existing paths.


## Unified pending metadata changes across Edit and Auto Run

**Root cause:** Auto Run Dry Run restored proposed values only into the Identify proposal map. The Selected Files row and pending-save lifecycle read only `pendingMetadataChanges`, so a proposal existed but was not considered pending until the Metadata Editor was opened and its draft callback ran. The previous regression opened the editor before checking the row, so it missed the actual failure.

**Correction:** Register selected Dry Run proposal values immediately in the same path-keyed pending metadata map used by manual Edit drafts. Merge with any existing draft and preserve page/cover state. The Metadata Editor merges partial pending drafts over the inspected baseline, so the existing field comparison continues to mark newly populated fields green and replacements amber. Identify state remains for match context and per-field Use match controls, not as a second pending-status source. The Auto Run `Changes` label remains scoped to Auto Run.

**Regression coverage:** The Dry Run browser workflow now checks the comic row's pending highlight immediately after returning to Edit and without requiring another click on the comic, verifies the Auto Run label is absent, and checks amber replacement and green new-value field classes. The regression also rejects the Dry Run proposal, switches comics, and returns to verify the proposal stays cleared while the unrelated manual draft remains. Existing per-field toggle retention assertions remain in place. CI also exposed a race in the existing Settings persistence test: it checked the mock settings object immediately after reload instead of waiting for the application to finish loading. The regression now waits for the post-reload settings request and the UI's Saved state before asserting the restored values.


## Official Series collapsed-field status indicator

**Root cause:** The Series row's pencil control opened the separate `official_series` field but had a fixed neutral color. The field input already used `valueClass("official_series")`, so a pending change could be correctly marked green or amber only after expanding the field.

**Correction:** Apply that same field classification to the pencil button and add matching green/amber icon and hover styles. No new state or comparison logic is introduced.

**Regression coverage:** Browser coverage checks the pencil's neutral appearance when Official Series is unchanged and green appearance after filling an originally empty field. The existing Official Series save workflow checks amber appearance after replacing an existing value.

## Settings preference hydration and autosave ordering, 2026-12-30

**First failure mechanism:** The earlier readiness flag allowed the initial settings hydration to schedule a PUT containing default filename preferences. The first Playwright trace showed the stale default write overwriting the persisted custom values. PR #531 added a first-autosave skip, and its pull-request CI passed.

**Follow-up failure mechanism:** The post-merge trace for run #52691622277 showed that the reload GET returned the persisted custom format and padding, but the Settings input still rendered the contract defaults. The frontend also had a separate effect copying application-contract defaults into the same preference state while the settings request was loading. That duplicated initialization path could overwrite the values returned by the settings endpoint.

**Correction:** Remove the competing application-contract-to-preference state effect. The settings endpoint is the single source for persisted Settings values; the application contract remains the source for validation limits, allowed padding choices, and fallback defaults before settings load. Keep the first-autosave skip so hydration cannot write preferences back.

**Regression coverage:** The Settings persistence browser workflow now waits for the completed reload GET, asserts its returned values, verifies the rendered Settings inputs, waits beyond the autosave debounce interval, and confirms reload hydration issues no additional settings PUT. The original failing expectation remains unchanged.

## ComicInfo save source-of-truth review, 2026-12-29

**Root cause:** The clean XML serializer did not guarantee that the complete website field state was the only save input. `metadata_save.py` re-inspected the source archive and merged embedded metadata into the submitted updates. The CBZ writer and both CBR conversion methods also read old ComicInfo.xml bytes before rebuilding the document. Cover replacement repeated the same pattern. As a result, a cleared editor field could be repopulated from old XML, and duplicate legacy elements could block a save even though the editor already held the normalized field value.

**Approved behavior:** Inspection and enabled legacy conversion may read source XML and legacy metadata to populate the website fields. Once inspection has produced that state, normal saves use only the complete current editor values, including fields hidden by default and fields in inactive tabs. Empty and cleared values remain empty. The serializer does not accept source XML bytes.

**Implementation review:** The value-only serializer writes canonical fields and page records, retains the supported ComicForge `OfficialSeries` extension, and validates against the pinned v2.0 XSD. The metadata-save service checks only archive directory records to determine whether ComicInfo.xml existed, not its contents. CBZ saves remove old XML entries without reading them. CBR conversion paths skip or replace source XML without using its values. Cover replacement receives the selected cover entry from inspection and the complete editor metadata state. Auto Run, Bulk Edit, Save All, and individual Edit all provide complete values from their existing inspection/editor state. Post-write verification reads only the newly generated XML.

**Regression coverage:** Synthetic tests cover duplicate legacy Writer elements, explicit clearing without restoring the old value, complete field serialization, page metadata, legacy case normalization during inspection, and the inspection-time legacy migration path. No test uses a user's real comic archive or path.

**Status:** The complete editor-state serializer and no-source-XML save contract were merged and CI-verified in PR #530. Edit's consolidation with the normal JSON save path was merged in PR #531. Its PR CI passed; the post-merge Settings regression is tracked in the Settings preference hydration section above.



## Unified comic record architecture audit, 2026-12-30

**Status: Resolved by merged PRs #535, #536, and #537.** The initial audit documented the overlapping frontend metadata owners and established the replacement architecture. PRs #535 and #536 completed canonical Pages and scalar normalization. PR #537 replaced the path-keyed pending-draft model with one stable-ID ComicRecord, one shared edit operation, one complete-payload adapter, and one frontend save orchestrator.

The backend save service, archive transaction, serializer, and verifier from PRs #530 and #531 were retained. No backend session store, database table, or second save service was introduced. The complete implementation review and final verification are recorded below and in `docs/UNIFIED_COMIC_RECORD_MIGRATION_PLAN.md`.

**Pages behavior updated by the approved ComicTagger-compatible workspace scope:** Inspection now generates default Page records from naturally sorted archive image entries, preserving existing records in archive-image order while appending defaults for missing archive images. The first displayed page becomes FrontCover only when no existing FrontCover is present. A default record whose initial display index conflicts with an existing Page receives the next unused display index so canonical Image indexes remain unique. This is metadata-list construction from archive directory entries only, not page image extraction. The canonical ComicRecord initializes its current and original Pages from the same inspected list, so the generated defaults do not create pending changes. User edits still replace the complete Pages list, and explicit clearing remains empty.

**Removal requirement satisfied:** `pendingMetadataChanges`, `PendingMetadataDraft`, MetadataEditor draft synchronization, duplicate complete-payload builders, and duplicate frontend Pages normalization were removed. Identify match context and archive page-name storage remain only for their separate non-metadata responsibilities.

**Path lookup audit:** Remaining archive-path lookups are location identifiers for selection, filesystem/API calls, and view-only lookup. Auto Run callbacks resolve a path to a record ID before applying an edit. All metadata mutation and save actions operate on stable record IDs. No path-keyed metadata state remains.

## Unified comic record migration, Phase 1 Pages review

**Implementation status:** Complete in merged PR #535. PR CI and post-merge Application CI passed.

**Root causes addressed:**
- `MetadataEditor.normalizePages()` treated archive image names as ComicInfo page metadata and synthesized Story page records when inspection had no Pages.
- Frontend and backend page handling differed. The frontend dropped empty Key/Bookmark values and retained uncanonicalized Type whitespace, while the serializer omitted blank Type attributes and the post-write verifier compared against the unnormalized request. That mismatch caused false save-verification failures.

**Correction:**
- One backend `normalize_comicinfo_pages()` function validates and canonicalizes the complete page list. XML inspection, serialization, and expected post-write verification use the same representation.
- Type whitespace is collapsed before validation and serialization. The canonical record applies the XSD defaults (Story, false, 0, and -1 dimensions), while the serializer omits default-valued attributes. Empty/whitespace-only Key and Bookmark values are omitted. False and zero remain semantically preserved.
- The frontend retains the inspected complete Page list without a second semantic normalizer. Page element order retains archive-image identity; the Image attribute represents display order. The Pages workspace sorts rows by Image and updates those values on reorder, while editing Type, DoublePage, and Bookmark through the shared ComicRecord.
- Archive image names remain available for archive UI behavior.

**Original regression coverage:** backend unit tests for canonical page normalization and reading, an API save test for empty Type and canonical Type/optional attributes, and a browser workflow proving absent Pages were not fabricated under the earlier decision. That absent-Pages expectation is superseded by the approved ComicTagger-compatible default Page-list behavior. The current Pages workspace PR adds inspection-default, display-order, cover-index, and save-pipeline regression coverage.

**Final verification:** Application CI run #52899012790 passed. This includes repository integrity, backend tests, frontend build and unit tests, browser workflow regression tests, the full-stack browser integration test, branding and Compose validation, Docker build, and Docker smoke test.


## Phase 1 Pages CI failure review

The first Application CI run for the Pages slice exposed one stale archive-inspector assertion that expected the pre-canonical partial page shape. The implementation now intentionally returns the pinned ComicInfo v2.0 semantic defaults for omitted page attributes, so the test asserts the complete canonical record. Reviewing that path also found that explicit null `double_page` must normalize to the XSD default `false`. The normalizer and regression were corrected, and the final PR #535 post-merge Application CI run #52712207059 passed.


## ComicInfo canonical scalar normalization review

**Implementation review:** The previous serializer validated scalar values while inspection returned trimmed raw strings and post-write verification compared the submitted representation with parsed output. This allowed semantically equivalent values such as a zero-padded year to be represented differently at the editor, serializer, and verifier boundaries. The follow-up introduces `normalize_comicinfo_metadata()` and uses it from XML inspection, fresh serialization, and save verification. Pages continue through the existing canonical page normalizer. The normalizer is idempotent, keeps Issue Number as text, and preserves meaningful false and zero values.

**Regression coverage:** Added focused tests for canonical scalar values, XML inspection, serializer output, save verification against a synthetic CBZ, idempotence, and invalid integer/enum/decimal values (including non-finite decimals). No user archive is used as a test fixture.

**Review limitation:** PR #536 is awaiting Application CI. This completes the backend canonicalization boundary, not the frontend record migration. Frontend state still has separate inspection and pending-draft ownership until the subsequent record/edit phases.


**CI root-cause follow-up:** The first scalar-normalization run exposed an important inspection contract: invalid embedded enum values must remain readable so the inspector can return metadata with `metadata_schema_valid=False`. Strictly rejecting them in the read path changed that established behavior. The normalizer now has one canonicalization implementation with a non-blocking inspection mode and strict validation mode for serialization and save verification. A regression preserves invalid AgeRating values for inspection diagnostics while confirming writes still reject them.


## Unified comic record implementation review, PR #537

**Implementation scope:** The frontend record migration replaces the old path-keyed draft model rather than adding another store. A successful inspection creates a stable-ID record containing metadata-free inspection context, immutable original metadata, current metadata, series year, and optional cover replacement. The record's original baseline is the only comparison source; the inspected metadata object is not retained as a second editable source.

**State transitions reviewed:** Reinspection creates new records after the existing unsaved-change confirmation. Removing or moving a comic removes its record. Rename updates the mutable path without changing identity. A successful CBR-to-CBZ save rebases the existing record at the new path, retaining identity. Successful save and inspection-time repair rebase baseline/current values from the returned inspection. Failed save does not update the record, so edits and baseline remain available.

**Shared actions:** MetadataEditor is controlled by record metadata and routes scalar edits, clears, and complete Pages replacements through `applyComicEdit()`. Auto Run Dry Run accepted proposals and Bulk Edit use the same edit operation. Individual Save, Save All, save-before-select, and Bulk Edit call `saveComicRecordById()`, which resolves the current record and uses `buildComicSavePayload()`. The backend still receives a complete payload and continues through the already shared backend save service. Auto Run normal jobs remain on the same backend service.

**Regression coverage:** Unit tests cover stable identity, immutable baseline/current separation, filename-derived new fields, Pages list replacement, field status, product-note normalization, series-year dirty state, false/zero, explicit clear, complete payload construction, and successful rebase. A new Playwright Save All test covers two independent records. Existing Playwright tests cover manual Edit persistence across workspace switches, Auto Run Dry Run proposal registration and rejection, Bulk Edit payloads, cover replacement, save-before-select, and workspace locking.

**Diff review:** The path-keyed `pendingMetadataChanges`, `PendingMetadataDraft`, local editor draft synchronization, and duplicate Edit/Save All/Bulk payload builders are removed. Identify match context and archive page-name storage remain separate for their existing non-metadata responsibilities. No backend service, archive transaction, or persistence schema was added.

**Verification:** PR #537 merged as `6e4c829573c551bddb22f85d8c49f9769d6f2cc8`. PR Application CI run #2671 passed on the reviewed PR head. Post-merge Application CI run [#2674](https://github.com/jerrykid480/comicforge/actions/runs/52728443644) passed all nine jobs on the exact merge commit, including backend, frontend build/unit/browser/full-stack integration, repository integrity, branding, Compose, and Docker build/publish. The changed-file list and complete diff were reviewed before merge; no unexpected files or deletions, unresolved review threads, or merge conflicts remained.


**PR #537 CI failure root cause and correction:** The first Application CI run failed in the frontend unit and build jobs. The branch had removed `dependencies` and `devDependencies` from `frontend/package.json` while leaving `frontend/package-lock.json` unchanged. CI uses `npm ci`, so React, React DOM, Lucide, Vite, TypeScript, and their types were not installed. The dependency declarations have been restored from the current main baseline while retaining the added comic-record unit test command. The same TypeScript output identified that the default `crypto.randomUUID()` parameter inferred a UUID template-literal type, which rejected the record's general string ID during rebase. The parameter is now explicitly typed as `string`. The corrected branch requires a fresh full Application CI run.


**PR #537 second frontend build correction:** After restoring the package dependencies, the next build exposed two remaining type errors. The Auto Run snapshot inferred an unknown value for `startingSeriesYear`, so the metadata fallback is now converted explicitly to a string. MetadataEditor also constructed a partial object typed as a full ComicRecord despite not owning inspection context. The shared comparison helpers now accept a narrow `ComicRecordComparison` view containing only baseline/current metadata, series year, and staged cover state; the editor no longer fabricates a full record or receives an unused record ID. Fresh CI is required.


**PR #537 third frontend build correction:** The comparison-view refactor removed the `recordId` prop from MetadataEditor's Props and call site but initially left it in the component parameter destructuring. The latest CI build identified that stale destructured property. It has now been removed. The preceding build errors are corrected in the same branch; the next full CI run must verify the complete set.


**Shared save side-effect correction:** Cover-preview cache invalidation is now part of `saveComicRecordById()`, immediately after a successful response confirms `cover_replaced`. This covers individual Save, Save All, and save-before-select uniformly. The individual Save caller no longer duplicates that side effect. A Playwright regression stages a cover replacement and saves through Save All, verifying the active preview revision changes and pending state clears.


**Record source-of-truth review:** The shared save action no longer falls back to `identifiedMatches.volume.start_year` when the record's series year is null. Accepted Identify/Auto Run proposals already update `record.seriesYear` through the shared edit action. Reading match context again at save time would make it a second metadata source and could restore a value after it had been cleared. Both JSON and cover-save requests now use only `record.seriesYear`.


**Record-ID edit routing:** The shared App edit operation now accepts a record ID and a complete edit change (scalar/page updates, optional series year, or cover replacement). MetadataEditor binds edits to the active record ID. Auto Run resolves its path-based job callback to the current record once, then applies the change by ID. Bulk Edit already supplies record IDs. The duplicate path-based edit wrapper has been removed.


**PR #537 Save All cover regression correction:** The first new test attempted to invoke Save All with one pending comic. The UI intentionally exposes Save All only when at least two comics have pending changes, so the test timed out before exercising the save action. The fixture now opens two comics, stages a normal metadata edit on the first and a metadata plus cover edit on the active second, then invokes Save All (2). This reproduces the actual multi-comic action contract and tests active-cover refresh.


## Unified comic record migration, Phase 6 completion

All migration phases are complete and merged. The final post-merge Application CI run #2674 passed all nine jobs on `main` at `6e4c829573c551bddb22f85d8c49f9769d6f2cc8`. The record architecture audit and remaining archive-path locator review are resolved. No further implementation is outstanding within this migration scope.

## Auto Run uses the inspected ComicRecord snapshot, 2026-12-30

**Approved behavior:** Archive metadata inspection occurs when a comic is opened or added to the file list. After that, Edit, Auto Run, and Bulk Edit use the same ComicRecord current metadata. Auto Run must not inspect the archive again to establish a metadata baseline, including at job submission, worker execution, or retry.

**Implementation:** Initial inspection captures a lightweight archive fingerprint alongside its metadata and inspection context. Auto Run submission persists the current record metadata, series year, metadata source, filename-derived field list, and inspection-time fingerprint. The API checks the fingerprint under the archive write lock and rejects a stale record instead of replacing its snapshot. The worker uses that persisted snapshot for identification, comparisons, and the complete save payload. It checks the fingerprint before processing and again before writing, but never reads archive metadata to rebuild the record. Retry reuses the original snapshot and fingerprint. If the archive changed, retry is rejected and the comic must be reopened or re-added to establish a new record.

**Post-save behavior remains intentional:** The shared save service verifies the newly written XML and archive, then returns the updated inspection and fingerprint. The frontend rebases the existing ComicRecord from that verified saved result while preserving its stable ID. This is output verification and rebase, not a second inspection of the old metadata source.

**Regression coverage:** Auto Run processor tests reject any archive inspection and verify record metadata is used. Job API tests verify submission and retry preserve the same snapshot, validate fingerprints under the archive write lock, and reject changed archives without reinspection. The initial inspection fingerprint and post-save fingerprint keep subsequent Auto Run operations tied to the current verified archive.


## Browser compatibility: ComicRecord ID generation, 2026-12-30

**Root cause:** Opening files or directories creates a ComicRecord. Its default ID argument called `globalThis.crypto.randomUUID()` directly. That method is unavailable in some browser contexts, notably contexts that do not meet the Secure Context requirements, so the call threw before the inspection results could be added to the workspace.

**Correction:** Prefer `crypto.randomUUID()` when available, otherwise generate a UUID-shaped ID with `crypto.getRandomValues()`. Retain a timestamp/counter/random fallback for environments without the Web Crypto API. Record identity remains frontend-only and does not change the metadata or save contracts.

**Regression coverage:** Exercise record creation with `randomUUID` absent but `getRandomValues` available, and with the Web Crypto API unavailable. Verify IDs are valid and distinct. The fix does not alter file or directory browsing behavior.


## Pages workspace on-demand previews, 2026-12-31

**Approved follow-up scope:** Generate bounded page thumbnails only when the Pages workspace is opened, and request the larger preview only when a thumbnail is clicked. Reuse the existing safe image-decoding path and cover-style lightbox presentation.

**Resource and retention boundaries:** Small previews are bounded to 160×220 and enlarged previews to 900×1200, preserving aspect ratio. Each request reads only the selected archive image, validates archive entries and image size/pixel limits, decodes it, and returns a JPEG with `Cache-Control: no-store`. Page previews do not use the persistent application cache. No page-thumbnail files, database records, expiry policy, or cleanup task are added. The larger preview is not generated until requested by the user. This feature does not implement double-page detection or invoke it during workspace opening.

**Review focus:** Verify CBZ and CBR archive-index selection, natural ordering, out-of-range handling, mapped-path safety, source-byte and decoded-pixel limits, no-store response headers, frontend lazy loading, placeholder fallback on decode failure, and that closing the lightbox removes the larger preview element. CI is authoritative for final verification.


**CI correction, Application CI #52903817772:** Backend tests exposed two incorrect exact-width expectations for a 1200×1800 source resized to a 160×220 maximum. Pillow rounds the proportional width to 147 pixels (not 146) while preserving the 220-pixel height. The preview implementation respects the configured maximum bounds; both regression assertions now reflect the actual proportional resize result. No production behavior was changed for this test-only correction.


## Pages workspace automatic double-page detection, 2026-12-31

**Implementation review focus:** Verify natural archive order maps to ComicInfo Page element order for CBZ and CBR; the ComicTagger width >= height rule includes square images; valid pages populate ImageSize, ImageWidth, and ImageHeight; existing true DoublePage values are preserved; invalid, password-protected, oversized, and unsafe-dimension images are skipped and counted; archives with unsafe entries are rejected by archive validation; processing is sequential with no disk extraction or persistent cache; mapped-path validation protects the POST endpoint; frontend applies results by archive index and disables conflicting edits while scanning; and save remains on the shared ComicRecord metadata pipeline. The action must not run during inspection or workspace opening. Application CI #2772 passed all nine jobs on implementation commit `8b7ad4f806203e20f0316bf40f90d7f207041d61`, including repository integrity, backend tests, frontend build and browser workflows, full-stack integration, Compose, branding, and Docker build and smoke test.


## Page-list generation after legacy metadata selection, 2026-12-31

**Root cause:** The archive inspector previously generated default Page records before mapped inspection applied a legacy metadata preview. When legacy metadata needed repair and automatic repair was disabled, the preview replaced result metadata after Page generation and could discard the generated list.

**Correction:** Mapped inspection now requests deferred Page-list generation from the CBZ/CBR inspector. After migration or preview metadata selection, it runs the existing Page-list helper once against the finalized metadata and the archive's naturally ordered image count. Direct inspector callers retain the existing default behavior. This preserves XML or converted Page records, appends only missing archive-image records, and avoids a second Page-list source or image-payload reads.

**Regression coverage:** API-level tests cover legacy preview metadata with no ComicInfo Page records and a partial XML Page list with legacy preview replacement. They verify generated defaults, FrontCover assignment, preservation of existing Bookmark and Type values, and appending only the missing archive-image record. Application CI is required before treating the change as verified.


## Pages workspace double-page count feedback, 2026-12-30

**Root cause:** Auto Detect's status counted every scanned image that met the spread rule, including pages whose ComicRecord already had `double_page: true`. The wording therefore looked like newly discovered changes even when some flags were already present.

**Correction:** The Pages header derives the existing marked count from the current ComicRecord Page list. Detection increments a local result count only when a scanned true result corresponds to a Page that was not already true, and reports that newly detected count in the header. The scan still preserves existing true flags and applies all computed Page updates through the existing `onEdit` path.

**Scope boundary:** No comparison logic, ComicRecord ownership, save behavior, API contract, or detection algorithm was changed.

**Regression coverage:** The Pages browser workflow starts with one already-marked page and returns a positive detection for that same page plus a second newly detected page. It asserts the initial marked count is one and the detection result reports exactly one newly detected spread.


## Pages workspace header summary, 2026-12-31

The Pages header shows only the ComicRecord page count and current DoublePage count, for example `221 pages · 4 double-page spreads`. Do not show archive-image count because it duplicates the page count. After Auto Detect, show a concise separate result such as `Auto Detect: 2 new`; during scanning show `Auto Detect: scanning...`. Preserve skipped-image feedback when applicable. This is presentation-only and does not change detection, ComicRecord ownership, comparison, or saving.


## Auto Run Dry Run preserves Page records, 2026-12-31

Auto Run returns a complete proposed writer payload, which includes the structured `pages` list from the ComicRecord. The frontend excludes `pages` from editable Dry Run proposals because Page records are not scalar ComicVine metadata fields. Applying a Dry Run proposal preserves `ComicRecord.metadata.pages` as an array. Normal Auto Run explicitly copies the baseline Page list into its complete save payload. Regression coverage verifies the Dry Run Pages workspace remains enabled and that a normal Auto Run save payload preserves existing Page records and their `DoublePage` flags.


## OfficialSeries filename token review, 2026-12-31

The rename formatter now accepts `{officialseries}` and reads the existing `official_series` value from inspected ComicInfo metadata. The token is exposed in both frontend insertion lists, while actual rendering and filename safety remain in the shared backend formatter. The Settings example uses representative OfficialSeries sample metadata. Regression coverage exercises the archive preview path with an embedded OfficialSeries element. No schema, metadata-save, default-format, or archive transaction behavior changes. CI verification is pending.


## Mobile Rename formatter CI failure investigation, 2026-12-31

The mobile Playwright trace showed the formatter dialog opened and its Format input, token controls, and Done button existed. The click timed out because the Done button's hit point was intercepted by the mobile navigation. The mobile navigation has z-index 55, while the generic modal backdrop has z-index 20. The extra `{officialseries}` token wraps the token row on a narrow screen, moving the footer action into the navigation's hit area. The first flex-layout adjustment did not address this stacking-order cause and was removed. The focused correction raises only `.rename-format-backdrop` to z-index 60, above the mobile navigation, preserving the existing shared navigation behavior. The browser regression asserts the new token is present and closes the dialog through Done. Application CI must pass before merge.
