# ComicForge Roadmap

**Status:** Fresh baseline established 2026-12-24. No future feature roadmap has been approved in this document yet.

This roadmap intentionally does not carry forward the old six-phase audit plan or architecture experiments. Their current scope and relevance have not been verified.

## Current baseline

ComicForge already includes archive browsing and inspection, ComicVine-assisted identification, ComicInfo editing, bulk editing, archive-safe saves, caching, background Auto Run processing, an Activity Center, Docker packaging.

See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the verified repository snapshot and recent merged work. See [README.md](README.md) for user-facing scope and limitations.

## Approved upcoming work

The Auto Run per-job selection limit is being reduced to 500 comics, as approved by the project owner. The implementation and documentation are in progress in the current pull request.

Items should be added only after:
- The current behavior and code have been checked.
- The desired outcome and boundaries have been agreed with the project owner.
- Previously rejected decisions have been checked in [DECISIONS.md](DECISIONS.md).
- Dependencies and acceptance criteria are clear.

## Work in progress

Reduce the maximum Auto Run job size to 500 comics. In progress in the current pull request.

## Completed work

Completed work is recorded in [CHANGELOG.md](CHANGELOG.md) and verified against merged pull requests.

## Roadmap maintenance

Update this file in the same PR that changes roadmap status or completes a tracked item. Do not silently convert suggestions, bugs noticed during unrelated work, or historical proposals into approved roadmap commitments.
