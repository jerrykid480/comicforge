# ComicForge Roadmap

**Status:** Refreshed 2026-12-26 against `main` at `a8ff400ccfdc79d13c3bf2c28f0409e0aee2255f`, after merged PR #349. PRs #347, #348, and #349 are complete. PR #349 post-merge Application CI run #52019974908 passed all seven jobs.

**Workspace write-operation navigation lock:** Merged in PR #349. Post-merge Application CI run #52019974908 passed all seven jobs. The Move completion path does not wait for an unnecessary IndexedDB page-name cache migration; destination inspection rebuilds that cache. Workspace tabs, mobile navigation, and file selection are locked during archive-writing operations in Metadata Editor, Bulk Edit, Rename, and Move. Pending-draft saves and deletes are included, previews/setup remain unlocked, and the lock releases only after parent path/inspection updates. Successful saves clear only the matching comic's Identify proposal.

**Identify proposals across unsaved comics:** Implemented in PR #350. CI run #1671 exposed a test-only file-picker selector mismatch before the two-comic workflow began; the locator now follows the established helper's partial accessible-name matching. Corrected CI rerun is pending. Keep each proposal and its individual checked/unchecked Use match field choices keyed by comic path so switching between unsaved comics does not remove or reset them. Re-identification and cancellation are scoped to the active comic; rename remaps proposal keys, Move clears proposals for removed comics, and a new inspection resets the collection. Keep each proposal and its individual checked/unchecked Use match field choices keyed by comic path so switching between unsaved comics does not remove or reset them. Re-identification and cancellation are scoped to the active comic; rename remaps proposal keys, Move clears proposals for removed comics, and a new inspection resets the collection.

This roadmap intentionally does not carry forward the old six-phase audit plan or architecture experiments. Their current scope and relevance have not been verified.

## Current baseline

ComicForge already includes archive browsing and inspection, ComicVine-assisted identification, ComicInfo editing, bulk editing, archive-safe saves, caching, background Auto Run processing, an Activity Center, Docker packaging.

See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the verified repository snapshot and recent merged work. See [README.md](README.md) for user-facing scope and limitations.

## Approved upcoming work

CR-005 explicit inspection metadata migration controls were completed in merged PR #277.

The CBZ copy-and-patch optimization was completed in PR #259.

Items should be added only after:
- The current behavior and code have been checked.
- The desired outcome and boundaries have been agreed with the project owner.
- Previously rejected decisions have been checked in [DECISIONS.md](DECISIONS.md).
- Dependencies and acceptance criteria are clear.

## Recently completed

**Mobile Activity Center full-screen overlay** completed in merged PR #346 (`5d777406f0707b2e06c0594680c99022ddd0dc3d`). The modal is portaled outside the sticky header and fills the mobile viewport. All seven PR checks passed; post-merge Application CI run #52001549914 is queued.

**Mobile Edit Home navigation** completed in merged PR #347 (`b0fd05caf0365c118e1d2a5adf7d62a0dfe9c0e5`). The bottom navigation now retains Home beside the editor actions, but not in the Tags submenu, which has its own Back action, so users can return to file selection without using browser Back or losing the active edit draft.

**Replace Cover modal Done action removal** completed in merged PR #347 (`b0fd05caf0365c118e1d2a5adf7d62a0dfe9c0e5`). The redundant Done button is removed while the footer status remains; users close with the existing header X, Escape, or backdrop click. Closing continues to preserve the staged replacement image until saved or explicitly removed.

**Mobile Activity Center full-screen overlay** is in progress. The sticky mobile header applies `backdrop-filter`, which traps the Activity Center fixed overlay because it is rendered inside the header. The correction portals the modal to `document.body`, gives it a full-viewport mobile layout, and adds a Playwright regression for the overlay bounds and portal placement.

**Mobile Home file-picker visibility correction** completed in merged PR #345 (`1e02866129c616717a5761b302def1c632b2666d`). The fix removes the contradictory mobile CSS hide rule and adds a Playwright regression at 390x844 verifying both controls are visible and open the correct picker. All seven PR checks and post-merge Application CI run #52000327639 passed.


**Rename Settings example parity** completed in merged PR #338 (`29780548a272e2a342f83144eb82bd4a330a225a`). Both desktop and mobile Settings examples call the backend formatter used by rename preview and apply, removing duplicate frontend formatting logic. The actual rename operation and filename rules are unchanged. Regression coverage verifies sample output, issue and volume padding, filename cleanup, unsupported tokens, and parity with an archive rename preview. PR CI run [#51986324187](https://github.com/jerrykid480/comicforge/actions/runs/51986324187) and post-merge run [#51986619190](https://github.com/jerrykid480/comicforge/actions/runs/51986619190), run #1607 and #1608, passed all seven jobs. The post-merge workflow built and published the Docker image; its push-event smoke test was skipped by design.

**Backend metadata comparison and cross-volume orchestration** completed in merged PR #336 (`3d2841974d43915b2adaf4b9fcb2dd489ffb1ba4`). Auto Run and the Metadata Editor now use one backend metadata comparison service, with the Editor retaining local immediate feedback and confirming the final write set at save time. Manual identification and Auto Run use the same backend cross-volume qualification, batch search, and selection orchestration while retaining their separate review and job lifecycles. PR Application CI run [#51984192269](https://github.com/jerrykid480/comicforge/actions/runs/51984192269) and post-merge run [#51984484611](https://github.com/jerrykid480/comicforge/actions/runs/51984484611), run #1601 and #1602, passed all seven jobs. The post-merge workflow built and published the Docker image; its push-event smoke test was skipped by design.

**Shared ComicVine identification and metadata proposal** completed in merged PR #334. Manual identification and Auto Run use one backend source of truth for series/issue selection, cross-volume qualification, metadata proposal construction, and provenance generation. The duplicate frontend TypeScript selection implementation was removed. Both workflows save through the shared archive metadata-save service while retaining separate manual-review and durable-job execution models. Successful identification saves replace the complete Notes value with exactly one new ComicForge provenance record; unmatched results and Dry Run do not write. All seven PR and post-merge Application CI jobs passed in runs [#1586](https://github.com/jerrykid480/comicforge/actions/runs/51927433671) and [#1588](https://github.com/jerrykid480/comicforge/actions/runs/51928009934).

## Work in progress


**ComicVine initial Title search preference** is complete in merged PR #330 and follow-up PR #331. Manual initial identification now sends the selected Series/Title composition as `query` and displays it in Stage 1, while retaining Title as separate matching metadata and preserving provider-query Year handling. The popover opens on hover or keyboard-visible focus and closes after the pointer leaves. The Year toggle remains removed, and Auto Run continues to use its queued preference snapshot. PR Application CI run #1560 passed all seven jobs, and post-merge run #1561 passed all seven jobs including Docker image build and publish.

**Stage 1 ComicVine result filtering** is implemented in merged PR #323, with its dedicated left-aligned filter row completed in merged PR #324. The local funnel and expanding filter input remain separate from the ComicVine provider search form. The existing Re-search action continues to contact ComicVine; the funnel control opens a separate local filter popover that filters loaded suggestions live without changing their score order or contacting the provider. The previously tagged failed-verification result remains separate and visible.

**Series-based Move** is complete in merged PR #308. It adds a separate Move work area to the existing selection workflow. Each selected comic displays the saved ComicInfo.xml Series value and its remembered destination, with a per-row folder override. Filename-derived Series values are never used. Missing XML Series requires a manual destination. Pending metadata changes use the existing save-before-selection confirmation. The backend validates all destinations under the mapped library, refuses overwrite conflicts, rolls back a partially completed batch where possible, using same-filesystem no-overwrite moves, and updates persistent destination history only after successful moves. Browser page-name metadata follows the moved archive. The feature does not modify ComicInfo.xml. PR Application CI run #1438 passed all seven jobs. Merged PR #315 clears a comic's manual folder override when it is deselected, so reselecting it restores the destination derived from saved Series and remembered history. The separate Clear override / Use saved destination row action is removed. The regression and pre-merge/post-merge Application CI runs #1460 and #1461 passed. The successful-move follow-up removes moved comics from both the active selection and the underlying Selected Files list, while retaining completed rows labeled Moved with their final paths in the Move workspace. The old source-path row is not rewritten to the destination, preventing a later click from reintroducing a stale path. The manual Choose folder fallback remains available only on active rows.

The cover replacement feature is complete, including its dedicated modal, selected-state styling, and preview refresh after a successful save. Merged PR #314 addresses the follow-up usability defect where paste required focus on the drop area, using a modal-scoped document-level listener. The stale pending-metadata warning after a successful XML + cover save was fixed in merged PR #309, with a browser regression that opens a second comic after saving. The three previously failing `Y: The Last Man` volumes remain a separate undiagnosed field issue.

## Completed work

- PR #326: expanded Auto Run history now uses the active workspace's status labels, and outcome count cards filter the selected run. Dry-run Changes are distinguished from Unchanged. Added Playwright coverage for filtering, clearing filters, and dry-run labels. All seven PR CI jobs and all seven post-merge Application CI jobs passed; the push-event Docker smoke test was skipped by workflow design.

- PR #325: added double-click inspection for one comic in Open Files while preserving checkbox-based multi-file inspection. The Playwright regression and all seven post-merge Application CI jobs passed in run #1499; the push-event Docker smoke test was skipped by workflow design.

- PR #320: clears transient Auto Run status labels from Selected Files when leaving the Auto Run workspace, preserving selection and Activity Center history. The Playwright regression and all seven pre-merge and post-merge CI jobs passed.
- PR #319: moved application preferences to the dedicated SQLite settings database, preserving the API contract and leaving the former runtime JSON file untouched. Pre-merge Application CI passed all seven jobs.

- PR #311: fixed stale Open Files directory listings by requesting a fresh browse snapshot on picker reopen, Refresh, and Comics root navigation, while retaining the existing snapshot for pagination. Added a Playwright regression for changing root-directory contents. PR Application CI run #1446 passed all seven jobs; post-merge run #1447 was still running at this documentation update.


- PR #298 initially exposed per-comic inspection errors through a popover. PR #300 removes that popup at the owner's direction. Failed comic rows remain unselectable and display only the red X.

- PR #295: fixed mapped-folder browsing and discovery for directory names containing spaces by emitting `%20` query encoding, improved non-JSON response diagnostics, surfaced discovery errors inside the picker, and added backend API regression coverage. All seven PR Application CI jobs passed, including the Docker smoke test. The subsequent PR #297 Docker field test confirmed that a directory containing spaces opens.

- PR #291: show a resolved saved ComicVine series as the first manual choice when its saved ID fails verification. The card is labeled Previously tagged and Failed verification, includes its cover and reason, is excluded from automatic selection and ordinary ranked candidates, and remains manually selectable. PR and post-merge Application CI runs #1349 and #1350 passed all seven jobs.

- PR #289: completed Activity Center XML create/update/delete reporting, affected comic identification, archive write/conversion method details, automatic/manual migration method reporting, and Bulk Edit method summaries. Post-merge Application CI run #1342 passed all seven jobs.
- PR #293: separated stable archive method identifiers from priority metadata, with display labels composed in Activity Center and Bulk Edit. Merged as `986db9b23c0f553c454d3e412bbc9af458170cdc`; post-merge Application CI run #1369 passed all seven jobs.

- PR #287: completed CR-010 with pinned Playwright browser regression tests for Auto Migration settings persistence, unsaved metadata selection protection, Bulk Edit clear-field confirmation, rename preview/confirmation, and latest-finished Auto Run startup recovery. Browser API responses are mocked. The browser suite runs in frontend CI. Post-merge Application CI run #1322 passed all seven jobs.

- PR #285: report successful automatic metadata migrations in the Activity Center for selected-file and folder inspection, including affected comic counts, filenames, and migration types. Failed and no-op inspections do not create entries. Added frontend regression tests for single/multiple migrations, duplicate normalization, and no-op/failed results. All seven PR Application CI jobs passed.

- PR #283: strengthened Auto Run file fingerprints with device, inode, size, modification time, and change time at queue/retry capture, processing start, and pre-save validation. Added regression coverage for same-size replacement with preserved modification time. No archive-content hashing is performed. All seven PR Application CI jobs passed.

- PR #281: updated the inspection completion notice to say “Metadata migration completed” instead of “Metadata repair completed”.

- PR #279: three equal-width icon-over-label actions in the metadata migration popup, matching mobile bottom navigation.

- PR #278: removed the redundant Settings modal footer Close button while retaining the top-right X and existing dismissal behavior.

- PR #277: explicit inspection metadata migration controls, Off-by-default Auto Migration setting, read-only inspection previews, explicit migration actions, and migration reporting.

- PR #273: retain/display only the most recent finished Auto Run, keep active/queued jobs visible, and restore the prior Active operations progress display for running Auto Run jobs. Removed the aggregate Running/Completed/Needs attention counters.
- PR #270: consistent ComicInfo save and deletion activity display.
- PR #269: outside-image click closes the cover lightbox.
- PR #268: incremental Auto Run polling and bounded event responses.
- PR #266: universal 500-comic limit across inspection, Bulk Edit selection, rename, and Auto Run, with explicit folder truncation reporting and shared frontend/backend validation.
- PR #263: one-pass `bsdtar` CBR-to-CBZ conversion with temporary-CBZ metadata patching, validation, and the existing 7-Zip fallback. CI Docker build and smoke test passed. Real-world performance benchmarks and RAR3/RAR4 coverage remain follow-up validation.
- PR #259: CBZ ComicInfo updates, duplicate repair, and deletion use bounded copy-and-patch ZIP record compaction, preserving page payloads without decompression or recompression.

Other completed work is recorded in [CHANGELOG.md](CHANGELOG.md) and verified against merged pull requests.

## Roadmap maintenance

Update this file in the same PR that changes roadmap status or completes a tracked item. Do not silently convert suggestions, bugs noticed during unrelated work, or historical proposals into approved roadmap commitments.


The Move workflow's Activity Center result now follows Auto Run's expandable disclosure pattern: a compact Move row expands to show each moved comic and its final destination. Details remain session-only and reuse the existing activity notification lifecycle.

## CI execution efficiency

The CI optimization retains full test and integrity coverage. It caches Chromium browser binaries while keeping the existing pinned Playwright runner installation and continuing to install system dependencies on every fresh runner. PR and post-merge validation remain enabled. Further changes to eliminate duplicate PR/push validation are not approved without proving that branch protection, direct pushes, and Docker publishing remain equally protected.


The workspace-operation navigation lock was merged in PR #349. The corrected two-comic Move regression passed in Application CI run #1665, and post-merge Application CI run #52019974908 passed all seven jobs.
