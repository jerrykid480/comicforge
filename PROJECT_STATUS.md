# ComicForge Project Status

**Last verified:** 2026-12-24 (America/Phoenix)  
**Repository:** `jerrykid480/comicforge`  
**Default branch:** `main`  
**Verified main commit:** `8ec7a50b4c006cf9251f832c95397ee43bf5867b`  
**Latest merged PR:** [#255, Reconcile project records with current implementation](https://github.com/jerrykid480/comicforge/pull/255)

This document is the current operational snapshot. Refresh it from GitHub and the code whenever project work is resumed or a material change is merged.

## Repository state

- PR #254 is merged. `main` points to merge commit `d348184639ae5b58ade7524ede4349f3951b5e36`.
- The repository no longer contains Unraid-specific template generation, scripts, tests, or setup documentation. ComicForge is delivered as a Docker application.
- PR #256 is open to reduce the Auto Run per-job limit to 500 comics. Its CI and merge status must be checked before treating the change as released.
- Post-merge Application CI run [#51719688855](https://github.com/jerrykid480/comicforge/actions/runs/51719688855) completed successfully with all six jobs passing.
- The Docker build/publish job successfully published the `develop` image and updated the Docker Hub description. The Docker runtime smoke-test step is PR-only and was skipped on this push event by design.
- The active `Protect Main` ruleset (ID `30473577`) requires all six Application CI checks, requires pull requests, and prevents non-fast-forward updates. It currently requires zero approving reviews and does not require review-thread resolution.

## Application overview

ComicForge is a self-hosted web application for browsing and inspecting comic archives, reviewing comic identification, and editing embedded ComicInfo metadata.

Verified implementation areas include:

- Python backend built with FastAPI, with a React and TypeScript frontend.
- Mapped-folder browsing and recursive folder discovery for comic files.
- CBZ and CBR archive inspection and cover previews.
- Separate high-resolution cover retrieval for the lightbox.
- Grouping likely related comics using filename, folder, and metadata evidence.
- ComicVine series and issue search, candidate review, issue metadata retrieval, and local/provider cover comparison.
- Individual and bulk ComicInfo metadata editing.
- ComicInfo deletion, archive renaming with preview, and legacy metadata migration/repair operations.
- Validated CBZ metadata saves and CBR-to-CBZ conversion.
- Persistent provider and cover caching, cache statistics, cleanup, and category-level cache management. Cache payload bytes and actual SQLite disk usage are reported separately.
- Archive-aware HTTP revalidation for thumbnail and high-resolution cover images.
- Background Auto Run jobs, interrupted-job recovery, per-item retry, event polling, and bounded finished-job history.
- Activity Center reporting for active operations and completed Auto Run history.
- Persistent application settings and SQLite-backed cache and job storage.
- Docker packaging with CI build, runtime smoke testing on pull requests, and image publishing.

Supported archive scope remains CBZ and CBR. CB7 and other archive formats are not currently supported. ComicVine identification is user-directed and review-based, not unattended whole-library automatic tagging.

See [README.md](README.md) for installation and user-facing instructions. See [ARCHITECTURE.md](ARCHITECTURE.md) for the current technical map and [CODE_REVIEW.md](CODE_REVIEW.md) for findings and risks. These project records are intentionally not linked from README.

## Recent verified development

- PR #255 reconciled the project records with the verified repository state.
- PR #254 removed Unraid-specific template generation, tests, scripts, and setup documentation while retaining Docker build and publishing.
- PR #253 added the architecture and code-review records.
- PR #252 verified project status and audit baseline.
- PR #251 replaced outdated project documentation with the current baseline records.
- PR #250 reduced finished Auto Run history retention to 30 days and a maximum of 20 finished jobs.
- PR #249 polished the missed Auto Run completion notice.
- PR #248 kept the Auto Run screen focused on the current run.
- PR #247 added separate cache payload and database disk-size reporting, plus archive-aware cover ETags and revalidation.
- PR #246 normalized Windows-style archive member paths.
- PR #245 added repository-integrity checks and CI release gates.

## Outstanding review findings

The following items are recorded in [CODE_REVIEW.md](CODE_REVIEW.md). They are review findings, not approved implementation commitments:

- CR-001: Stream retained archive members during legacy metadata migration to avoid large memory allocations.
- CR-002: Preserve existing user Notes when accepting generated ComicForge provenance.
- CR-003: Handle rename selections above the backend's 100-file limit safely.
- CR-004: Reduce Auto Run polling and response costs for large jobs, and bound event retrieval/pruning. PR #256 also reduces the maximum items per job to 500, but polling and event-response improvements remain open.
- CR-005: Make inspection-triggered archive migration and duplicate repair visible and establish an explicit product policy.
- CR-007: Consider stronger Auto Run archive fingerprints than size and modification time alone.
- CR-009: Account for all missed Auto Run completions in startup recovery notifications.
- CR-010: Add browser-level regression coverage for key React workflows.

Resolved findings are also recorded in CODE_REVIEW.md: CR-006 (required main-branch CI checks), CR-008 (cache disk-size reporting), and CR-011 (stale browser cover images).

No item above is automatically approved for implementation. Confirm scope and priority before turning a finding into development work.

## Verification required when resuming work

Before development:

1. Fetch the current `main` commit.
2. Review open pull requests, open issues, and their CI status.
3. Review recent merged PRs and relevant changed files.
4. Check this document and [DECISIONS.md](DECISIONS.md) against current repository state and user-approved direction.
5. Confirm prerequisites are merged before starting dependent work.

Update this file in the same PR whenever the verified project status materially changes.
