# ComicForge Project Status

**Last verified:** 2026-12-24 (America/Phoenix)  
**Repository:** `jerrykid480/comicforge`  
**Default branch:** `main`  
**Application code audit baseline:** `7cebd37ebd7c82f2ac9c49d507a00398a2db483d`  
**Latest merged PR at audit start:** [#252, Verify project status against current main](https://github.com/jerrykid480/comicforge/pull/252)

This document is the current operational snapshot. Refresh it from GitHub and the code whenever project work is resumed or a material change is merged.

The current approved change removes Unraid-specific template generation and its supporting files. ComicForge remains a standard Docker application.

## Repository state

- At the start of the code audit, `main` pointed to the application baseline commit above. PR #252 is merged. This audit is being delivered in a documentation-only PR and does not change application code.
- PR #251 and PR #252 are merged. PR #252's seven PR checks passed, including its Docker runtime smoke test.
- No other open pull requests or open issues were found at the start of the audit.
- The post-merge Application CI run [#51717043899](https://github.com/jerrykid480/comicforge/actions/runs/51717043899) completed successfully.
- The seven-job baseline run completed successfully before the Unraid template job was removed. The current Application CI workflow has six jobs: repository integrity, branding validation, backend tests, frontend identification tests and build, Compose validation, and Docker build/publish.
- The Docker build/publish job published the `develop` image on the push to `main`. The workflow's Docker runtime smoke-test step is PR-only and was skipped for this push event by design.
- The active `Protect Main` ruleset currently has an empty required status-check list. CI results must therefore be inspected manually before merging, and GitHub native Auto-merge must not be relied on to wait for CI.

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
- Persistent provider and cover caching, cache statistics, cleanup, and category-level cache management.
- Background Auto Run jobs, interrupted-job recovery, per-item retry, event polling, and bounded finished-job history.
- Activity Center reporting for active operations and completed Auto Run history.
- Persistent application settings and SQLite-backed cache and job storage.
- Docker packaging with CI build, runtime smoke testing, and image publishing.

Supported archive scope remains CBZ and CBR. CB7 and other archive formats are not currently supported. ComicVine identification is user-directed and review-based, not unattended whole-library automatic tagging.

See [README.md](README.md) for installation and user-facing instructions. See [ARCHITECTURE.md](ARCHITECTURE.md) for the current technical map and [CODE_REVIEW.md](CODE_REVIEW.md) for findings and risks. These project records are intentionally not linked from README.

## Recent verified development

- PR #245 added repository-integrity checks and CI release gates.
- PR #246 normalized archive member paths across Windows and Unix separators.
- PR #247 improved cache validation and disk-usage reporting.
- PR #248 kept the Auto Run screen focused on the current run.
- PR #249 polished the missed Auto Run completion notice.
- PR #250 reduced finished Auto Run history retention to 30 days and a maximum of 20 finished jobs.
- PR #251 replaced outdated project documentation with the current baseline records.
- PR #252 verified the project status against current `main`.

## Outstanding work

No verified, user-approved feature backlog or active development item is recorded at this review. The code-review findings in [CODE_REVIEW.md](CODE_REVIEW.md) are not approved work items.

Do not infer that old proposals, audit findings, or ideas in historical documents are approved work. Add an item to [ROADMAP.md](ROADMAP.md) only after its current relevance and approval are established.

## Verification required when resuming work

Before development:

1. Fetch the current `main` commit.
2. Review open pull requests, open issues, and their CI status.
3. Review recent merged PRs and relevant changed files.
4. Check this document and [DECISIONS.md](DECISIONS.md) against current repository state and user-approved direction.
5. Confirm prerequisites are merged before starting dependent work.

Update this file in the same PR whenever the verified project status materially changes.
