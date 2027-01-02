# ComicForge Roadmap

**Verified baseline:** `main` at `5cd7ef064e4e649e91b3b01695ad84541368fc6f`, 2027-01-02.
**Current approved implementation queue:** Maintain the isolated `/redesigned/` interface over existing ComicForge workflows, with no change to the default interface.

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

All listed work is merged. PR #579 delivered the isolated redesign; PR #580 completed the redesigned navigation drawer and Settings placement; PR #581 added short-landscape behavior; PR #586 and PR #588 completed the redesigned Move workspace; PR #589 removed the legacy Home destination from the redesigned hamburger. PR #592 implements the redesigned header alignment and icon-only menu; post-merge Application CI run #53241675597 passed. PR #593 aligned Auto Run, Bulk Edit, and Rename with Move as direct workspace surfaces; post-merge Application CI run #53243713353 passed. PR #595 fixed redesigned desktop Auto Run scrolling; post-merge Application CI run #53250644923 passed. PR #584 restored the project records to the `ee9a77f` baseline. Application CI runs #53210232449, #53213686366, and #53231104012 passed.

## Current approved implementation

- **Redesigned batch workspace surfaces:** Render Auto Run, Bulk Edit, Rename, and Move directly in the active workspace without an outer modal card or workspace close X. Keep their content scrollable within the workspace and retain task-specific formatter, folder-picker, and confirmation dialogs. Preserve the normal `/` presentation for Auto Run, Bulk Edit, and Rename.
- **Auto Run scroll usability:** Merged PR #595 makes the redesigned desktop Auto Run content region the full-width scroll container. Follow-up PR #596 aligns Auto Run's mobile scrolling with Edit: the metadata panel owns vertical scrolling, and the configuration and activity columns stack naturally without nested scroll regions.
- **ComicVine usage in Activity Center:** Add separate rolling-hour Volume and Issue usage bars to the redesigned Activity Center, switching to a timer-only display during Auto Run rate-limit waits. The production Activity Center remains unchanged. Implementation is in open PR #597; verification is pending.

- **Isolated interface redesign:** Add `/redesigned/` as a separate presentation over the existing React workspace state and backend operations. Keep the default `/` interface unchanged. Preserve directory-based file opening and file-list selection behavior. Only actual top-level workspaces belong in the hamburger menu, with no Home destination or Home workspace; workflow actions belong in the active workspace. Pages remains accessible from Edit only. The hamburger uses a full-height side drawer with Settings pinned in its footer. Short landscape viewports stay in narrow mode on `/redesigned/`; the production `/` breakpoint remains unchanged.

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
