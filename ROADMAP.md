# ComicForge Roadmap

**Status:** Refreshed 2026-12-25 against `main` at `0c637abd648ce44ae21b11e3baa2f8b9aa41ecaa`, after PR #313. PR #314 replaces the unreliable focus-dependent Replace Cover paste target with a document-level clipboard listener active only while the modal is open. The regression pastes immediately after opening without focusing or clicking a control. Browse Image and drag-and-drop remain independent. Browser regression and CI are pending. PR #313's focus-only target did not solve the paste workflow and is superseded. Open Files explicit open, Refresh, and Comics root navigation now create fresh directory snapshots, while pagination retains its current snapshot. The root-directory reopen and refresh Playwright regression passed in PR Application CI run #1446. Post-merge Application CI run #1447 is still in progress. The optional cover replacement archive transaction, dedicated Replace Cover modal, green pending row state, and successful-save cover preview refresh are merged. PR #307 post-merge Application CI run #1429 passed. The current follow-up adds a green selected-state treatment to the Front cover row and refreshes the workspace cover preview after a successful replacement save, with browser regression coverage for selection, removal, and thumbnail refresh. The thumbnail test waits for the selected-image preview and enabled save control before exercising the save. It uses the desktop detail-header Save action because the desktop layout intentionally hides the editor footer. PR #301's Activity Center priority display fix is merged as `fbd92ff0fc9c55bc2bf3bf8dd564a2a81cae5b26`. PR CI run #1389 and post-merge Application CI run #1390 passed all seven jobs. The PR Docker smoke test passed; the post-merge push workflow built and published the Docker image, with its push-event smoke test skipped by design. PR #297's folder-open correction was field-tested and confirmed for `comix/Y The Last Man`. PR #293's archive method identifier and priority separation is merged, and post-merge Application CI run #1369 passed all seven jobs. PR #294 adds the repository engineering standards and records the implementation review process. Previously tagged saved ComicVine series now appear first in manual choices after failed verification, with cover and reason, and remain excluded from automatic selection. Activity Center XML write and conversion method reporting is complete and merged. CR-010 browser regression coverage and all previously listed migration, archive-write, bulk-limit, Auto Run, and Activity Center work are complete. Automatic metadata migration is reported in the Activity Center, the inspection completion notice says “Metadata migration completed”, and the migration popup uses three equal-width icon-over-label actions matching mobile navigation. The redundant Settings modal footer Close button was removed in PR #278. CR-005 migration controls, the CBZ archive-write optimization, the universal 500-comic operation limit, CR-004 incremental Auto Run polling, Activity Center save/deletion consistency, Activity Center redesign, and single-most-recent-finished Auto Run history are complete.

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

## Work in progress

**Series-based Move** is complete in merged PR #308. It adds a separate Move work area to the existing selection workflow. Each selected comic displays the saved ComicInfo.xml Series value and its remembered destination, with a per-row folder override. Filename-derived Series values are never used. Missing XML Series requires a manual destination. Pending metadata changes use the existing save-before-selection confirmation. The backend validates all destinations under the mapped library, refuses overwrite conflicts, rolls back a partially completed batch where possible, using same-filesystem no-overwrite moves, and updates persistent destination history only after successful moves. Browser page-name metadata follows the moved archive. The feature does not modify ComicInfo.xml. PR Application CI run #1438 passed all seven jobs.

The cover replacement feature is complete, including its dedicated modal, selected-state styling, and preview refresh after a successful save. PR #313 addresses a usability defect where clicking the paste target also opened the file picker. The stale pending-metadata warning after a successful XML + cover save was fixed in merged PR #309, with a browser regression that opens a second comic after saving. The three previously failing `Y: The Last Man` volumes remain a separate undiagnosed field issue.

## Completed work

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
