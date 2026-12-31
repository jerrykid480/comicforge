# ComicForge Roadmap

**Verified main baseline:** `cc88f05c9eb918fcbcce9e672dbf081bfdad98ec`, 2026-12-31.
**Current approved implementation queue:** PR #571, backend dependency locking, pending final CI verification.

This file tracks current direction and genuinely outstanding work. Completed phase-by-phase implementation diaries belong in Git history and merged PRs, not in the active roadmap.

## Current product baseline

- ComicForge remains a self-hosted, mapped-library application for CBZ/CBR inspection, ComicInfo metadata editing, ComicVine identification, bulk operations, and archive management.
- The unified ComicRecord and shared metadata comparison/save lifecycle are implemented.
- Responsive navigation and the six primary workspaces are implemented.
- Pages management is available with ComicTagger-compatible metadata behavior, generated page records, on-demand previews, and explicit double-page detection.
- Auto Run Dry Run proposals preserve structured Page records.
- Rename supports `{officialseries}` in Settings and per-file filename formatting.
- ComicVine request scheduling uses persistent local request history and separate resource budgets.

## Recently completed

- **PR #569:** Added `{officialseries}` to rename format tokens and fixed the mobile formatter stacking order. The modal backdrop now overlays mobile navigation. Regression coverage checks token visibility and closing the dialog.
- **PR #568:** Preserved Page records when applying Auto Run Dry Run scalar proposals.
- **PRs #562–#567:** Delivered the Pages workspace, on-demand page previews/lightbox, automatic double-page detection, post-legacy-migration Page-list finalization, and concise header/count feedback.
- **PR #537 and follow-ups:** Completed the unified ComicRecord metadata lifecycle and shared comparison.
- **PR #515 and related redesign work:** Completed the production workspace/navigation redesign.

All listed work is merged. Application CI run [#53040749407](https://github.com/jerrykid480/comicforge/actions/runs/53040749407) passed on the current main baseline.

## In progress

- **PR #571, reproducible backend dependencies:** Aligns the declared Python minimum with the existing Python 3.15 runtime, commits a universal uv lock, and uses the same pinned resolver for Docker and CI. Do not merge until all final checks pass.

## Optional engineering research

These items are not authorized implementation tasks. Investigate and present evidence before proposing changes.

1. **CBR compatibility and performance:** Add small real RAR3/RAR4/RAR5 fixtures containing image pages and ComicInfo metadata. Exercise actual conversion tools and fallback behavior in container CI, then benchmark representative archives.
2. **Cover transformation memory:** Measure peak RSS for typical and near-limit covers under concurrent identification. Consider sequential transformation only if measurements justify it, preserving hash outputs.
3. **Provider-cache SQLite cost:** Benchmark cache hits, inserts, cleanup, and LRU timestamp writes at representative entry counts and concurrency. Preserve TTL, category behavior, and size limits.

These are research recommendations from [CODE_REVIEW.md](CODE_REVIEW.md), not commitments or blockers.

## Planning rules

- Do not re-open completed phases as active work unless a reproducible defect or approved requirement exists.
- Do not turn historical recommendations into implementation commitments.
- Preserve accepted and explicitly rejected behavior in [DECISIONS.md](DECISIONS.md).
- Update this roadmap only when scope or status changes. Keep detailed implementation facts in [ARCHITECTURE.md](ARCHITECTURE.md).
