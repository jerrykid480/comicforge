# ComicForge Roadmap

**Status:** Fresh baseline established 2026-12-24. The approved CBZ archive-write optimization is complete. The universal 500-comic operation limit was completed in merged PR #266. CR-004 incremental Auto Run polling was completed in PR #268, and the XML save activity display was aligned with deletion in PR #270.

This roadmap intentionally does not carry forward the old six-phase audit plan or architecture experiments. Their current scope and relevance have not been verified.

## Current baseline

ComicForge already includes archive browsing and inspection, ComicVine-assisted identification, ComicInfo editing, bulk editing, archive-safe saves, caching, background Auto Run processing, an Activity Center, Docker packaging.

See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the verified repository snapshot and recent merged work. See [README.md](README.md) for user-facing scope and limitations.

## Approved upcoming work

- Activity Center: Separate live operations, recent notifications, and durable Auto Run history; expose per-outcome counts and expandable comic-level results. Implementation is underway on `feat/activity-center-redesign`.

The CBZ copy-and-patch optimization was completed in PR #259.

Items should be added only after:
- The current behavior and code have been checked.
- The desired outcome and boundaries have been agreed with the project owner.
- Previously rejected decisions have been checked in [DECISIONS.md](DECISIONS.md).
- Dependencies and acceptance criteria are clear.

## Work in progress

- Activity Center redesign is underway on `feat/activity-center-redesign`, based on `main` commit `f735a4bd14f9498607660c4d0dadcd83438db7cc`.

## Completed work

- PR #270: consistent ComicInfo save and deletion activity display.\n- PR #269: outside-image click closes the cover lightbox.\n- PR #268: incremental Auto Run polling and bounded event responses.\n- PR #266: universal 500-comic limit across inspection, Bulk Edit selection, rename, and Auto Run, with explicit folder truncation reporting and shared frontend/backend validation.
- PR #263: one-pass `bsdtar` CBR-to-CBZ conversion with temporary-CBZ metadata patching, validation, and the existing 7-Zip fallback. CI Docker build and smoke test passed. Real-world performance benchmarks and RAR3/RAR4 coverage remain follow-up validation.
- PR #259: CBZ ComicInfo updates, duplicate repair, and deletion use bounded copy-and-patch ZIP record compaction, preserving page payloads without decompression or recompression.

Other completed work is recorded in [CHANGELOG.md](CHANGELOG.md) and verified against merged pull requests.

## Roadmap maintenance

Update this file in the same PR that changes roadmap status or completes a tracked item. Do not silently convert suggestions, bugs noticed during unrelated work, or historical proposals into approved roadmap commitments.
