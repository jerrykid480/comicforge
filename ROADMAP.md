# ComicForge Roadmap

**Status:** Fresh baseline established 2026-12-24. The approved CBZ archive-write optimization is complete.

This roadmap intentionally does not carry forward the old six-phase audit plan or architecture experiments. Their current scope and relevance have not been verified.

## Current baseline

ComicForge already includes archive browsing and inspection, ComicVine-assisted identification, ComicInfo editing, bulk editing, archive-safe saves, caching, background Auto Run processing, an Activity Center, Docker packaging.

See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the verified repository snapshot and recent merged work. See [README.md](README.md) for user-facing scope and limitations.

## Approved upcoming work

- Improve CBR-to-CBZ conversion with a one-pass `bsdtar` fast path, temporary-CBZ ComicInfo patching, full validation, and the existing 7-Zip-backed fallback. Keep 7-Zip installed. This work is in progress on `performance/cbr-bsdtar-conversion`.

The CBZ copy-and-patch optimization was completed in PR #259.

Items should be added only after:
- The current behavior and code have been checked.
- The desired outcome and boundaries have been agreed with the project owner.
- Previously rejected decisions have been checked in [DECISIONS.md](DECISIONS.md).
- Dependencies and acceptance criteria are clear.

## Work in progress

No approved work is currently in progress.

## Completed work

- PR #263: one-pass `bsdtar` CBR-to-CBZ conversion with temporary-CBZ metadata patching, validation, and the existing 7-Zip fallback. CI Docker build and smoke test passed. Real-world performance benchmarks and RAR3/RAR4 coverage remain follow-up validation.
- PR #259: CBZ ComicInfo updates, duplicate repair, and deletion use bounded copy-and-patch ZIP record compaction, preserving page payloads without decompression or recompression.

Other completed work is recorded in [CHANGELOG.md](CHANGELOG.md) and verified against merged pull requests.

## Roadmap maintenance

Update this file in the same PR that changes roadmap status or completes a tracked item. Do not silently convert suggestions, bugs noticed during unrelated work, or historical proposals into approved roadmap commitments.
