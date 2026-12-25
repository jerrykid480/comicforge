# ComicForge Roadmap

**Status:** Refreshed 2026-12-25 after PR #287. CR-010 browser regression coverage is complete and merged. Automatic metadata migration is reported in the Activity Center, the inspection completion notice says “Metadata migration completed”, and the migration popup uses three equal-width icon-over-label actions matching mobile navigation. The redundant Settings modal footer Close button was removed in PR #278. CR-005 migration controls, the CBZ archive-write optimization, the universal 500-comic operation limit, CR-004 incremental Auto Run polling, Activity Center save/deletion consistency, Activity Center redesign, and single-most-recent-finished Auto Run history are complete. Automatic metadata migration is now reported in the Activity Center. The inspection completion notice now uses “Metadata migration completed”. The metadata migration popup now uses three equal-width icon-over-label actions matching mobile navigation. The redundant Settings modal footer Close button was removed in PR #278. CR-005 explicit inspection metadata migration controls are complete. The approved CBZ archive-write optimization is complete. The universal 500-comic operation limit was completed in merged PR #266. CR-004 incremental Auto Run polling was completed in PR #268. The XML save activity display was aligned with deletion in PR #270, the Activity Center redesign was completed in PR #271, and PR #273 reduced Auto Run history to the single most recent finished run.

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

There are no currently approved implementation items in progress. The follow-up validation opportunities in CODE_REVIEW.md are observations, not approved implementation commitments.

## Completed work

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
