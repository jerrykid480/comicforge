# ComicForge Project Status

**Last verified:** 2026-12-24 (America/Phoenix)  
**Repository:** `jerrykid480/comicforge`  
**Baseline branch:** `main`  
**Baseline commit:** `74fe275e0d74effa8cb4df68b2c517609d7970da`  
**Latest merged PR:** [#250, Reduce Auto Run history retention](https://github.com/jerrykid480/comicforge/pull/250)

This document is the current operational snapshot. It must be refreshed from GitHub and the code whenever project work is resumed or a code change is merged.

## Repository state at baseline

- `main` was the default branch at the baseline commit.
- No open pull requests were present when checked.
- PR #250 was merged into `main`.
- The push workflow for the baseline commit completed successfully.
- All seven jobs in that workflow completed successfully: branding validation, repository integrity, backend tests, frontend identification tests and build, Compose validation, Unraid template generation, and Docker build/publish.

## Application overview

The repository contains a self-hosted web application for inspecting comic archives, reviewing comic identification, and editing embedded ComicInfo metadata.

Verified implementation areas include:

- Python backend built with FastAPI.
- React and TypeScript frontend.
- CBZ and CBR archive inspection workflows.
- ComicVine series and issue search with user-reviewed matching.
- Individual and bulk ComicInfo editing.
- Archive validation during metadata saves and CBR-to-CBZ conversion.
- Persistent application data under the `/config` container mount and comic files under `/comics`.
- SQLite-backed cache and background-job storage.
- Background Auto Run processing, job recovery, activity events, and bounded history.
- Docker packaging and generated Unraid template.

See [README.md](README.md) for user-facing capabilities, installation, supported formats, and current limitations.

## Recent verified development

- PR #245 added repository-integrity checks and CI release gates.
- PR #246 normalized archive member paths across Windows and Unix separators.
- PR #247 improved cache validation and disk-usage reporting.
- PR #248 kept the Auto Run screen focused on the current run.
- PR #249 polished the missed Auto Run completion notice.
- PR #250 reduced finished Auto Run history retention to 30 days and a maximum of 20 finished jobs.

These entries describe merged work, not a complete list of all application features.

## Outstanding work

There is no verified, user-approved feature backlog recorded in this baseline yet.

Do not infer that old proposals, audit findings, or ideas in historical documents are approved work. Add an item here or to [ROADMAP.md](ROADMAP.md) only after its current relevance and approval are established.

## Verification required when resuming work

Before development:

1. Fetch the current `main` commit.
2. Review open pull requests and their CI status.
3. Review recent merged PRs and relevant changed files.
4. Check this document and [DECISIONS.md](DECISIONS.md) against current repository state and user-approved direction.
5. Confirm prerequisites are merged before starting dependent work.

Update this file in the same PR whenever the verified project status materially changes.
