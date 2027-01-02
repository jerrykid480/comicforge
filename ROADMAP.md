# ComicForge Roadmap

**Verified baseline:** `main` at `bd15ca8ededbc72a1f1490bbf5229ca64a597efb`, 2027-01-02.
**Current approved implementation queue:** Promote the completed redesigned workspace to the root application, remove obsolete legacy presentation and navigation code, and preserve the existing workflows and backend boundaries.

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

- **PR #578:** Canonicalized decimal and fractional issue matching, including filename parsing and local ComicVine matching for decimal/fraction values. Negative integer and compound issue behavior remain unchanged.
- **PR #576:** Replaced the green pending-save row highlight with a `Changes` label in Selected Files, retaining Auto Run status precedence.
- **PR #571:** Added universal backend dependency locking with uv 0.10.0, aligned the Python minimum to the existing 3.15 runtime, and migrated Docker and CI to locked installs.
- **PR #569:** Added `{officialseries}` to rename format tokens and fixed the mobile formatter stacking order. The modal backdrop now overlays mobile navigation. Regression coverage checks token visibility and closing the dialog.
- **PR #568:** Preserved Page records when applying Auto Run Dry Run scalar proposals.
- **PRs #562–#567:** Delivered the Pages workspace, on-demand page previews/lightbox, automatic double-page detection, post-legacy-migration Page-list finalization, and concise header/count feedback.
- **PR #537 and follow-ups:** Completed the unified ComicRecord metadata lifecycle and shared comparison.
- **PR #515 and related redesign work:** Completed the production workspace/navigation redesign.

All listed work is merged. PR #579 delivered the isolated redesign; PR #580 completed the redesigned navigation drawer and Settings placement; PR #581 added short-landscape behavior; PR #586 and PR #588 completed the redesigned Move workspace; PR #589 removed the legacy Home destination from the redesigned hamburger. PR #592 implements the redesigned header alignment and icon-only menu; post-merge Application CI run #53241675597 passed. PR #593 aligned Auto Run, Bulk Edit, and Rename with Move as direct workspace surfaces; post-merge Application CI run #53243713353 passed. PR #595 fixed redesigned desktop Auto Run scrolling; post-merge Application CI run #53250644923 passed. PR #596 aligned mobile Auto Run scrolling with Edit; post-merge Application CI run #53263209587 passed. PR #597 added ComicVine usage and the Auto Run rate-limit countdown to the Activity Center; post-merge Application CI run #53265218838 passed. PR #598 refreshed the project records; post-merge Application CI run #53265769435 passed. PR #584 restored the project records to the `ee9a77f` baseline. Application CI runs #53210232449, #53213686366, and #53231104012 passed.

## Current approved implementation

- **Promote redesign to the root site:** Replace the legacy `/` presentation with the completed redesigned workspace, retain `/redesigned/` as a compatibility redirect, and remove legacy navigation and layout code that is no longer used. Preserve all shared workflows and data boundaries. Implementation is in progress on `feature/promote-redesign-to-main`.

- **Primary batch workspace surfaces:** Render Auto Run, Bulk Edit, Rename, and Move directly in the active workspace without an outer modal card or workspace close X. Keep their content scrollable within the workspace and retain task-specific formatter, folder-picker, and confirmation dialogs.
- **Auto Run scroll usability:** Merged PR #595 makes the redesigned desktop Auto Run content region the full-width scroll container. Follow-up PR #596 aligns Auto Run's mobile scrolling with Edit: the metadata panel owns vertical scrolling, and the configuration and activity columns stack naturally without nested scroll regions.


- **Primary interface promotion:** Use the completed redesigned workspace as the sole application presentation at `/`. Preserve the existing shared React state, handlers, APIs, mapped-directory file opening, file selection, and Pages as an Edit sub-workspace. The hamburger contains top-level workspaces and Settings. Short landscape viewports use the narrow file-drawer layout. Redirect legacy `/redesigned/` bookmarks to `/`.

## Optional engineering research

These items are not authorized implementation tasks. Investigate and present evidence before proposing changes.

1. **CBR compatibility and performance:** Add small real RAR3/RAR4/RAR5 fixtures containing image pages and ComicInfo metadata. Exercise actual conversion tools and fallback behavior in container CI, then benchmark representative archives against the single-validation-pass implementation.
2. **Cover transformation memory:** Measure peak RSS for typical and near-limit covers under concurrent identification. Consider sequential transformation only if measurements justify it, preserving hash outputs.
3. **Provider-cache SQLite cost:** Benchmark cache hits, inserts, cleanup, and LRU timestamp writes at representative entry counts and concurrency. Preserve TTL, category behavior, and size limits.

These are research recommendations from [CODE_REVIEW.md](CODE_REVIEW.md), not commitments or blockers.

## Planning rules

- Do not re-open completed phases as active work unless a reproducible defect or approved requirement exists.
- Do not turn historical recommendations into implementation commitments.
- Preserve accepted and explicitly rejected behavior in [DECISIONS.md](DECISIONS.md).
- Update this roadmap only when scope or status changes. Keep detailed implementation facts in [ARCHITECTURE.md](ARCHITECTURE.md).
