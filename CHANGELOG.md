# ComicForge Changelog

This file records user-visible changes verified from merged pull requests. It is not intended to duplicate every internal commit.

## 2026-12-31

- **PR #571, Lock backend dependencies reproducibly:** Declared Python 3.15 as the backend minimum, committed a universal uv lock, migrated Docker and CI to pinned uv 0.10.0 locked installs, and removed the duplicate requirements file.
- **PR #569, Add OfficialSeries to rename filename fields:** Added `{officialseries}` to Settings and per-file rename formatters. The mobile formatter dialog now correctly overlays the workspace navigation, and the browser regression verifies the token and Done action.
- **PR #568, Preserve Pages workspace after Auto Run Dry Run:** Applying scalar Dry Run proposals no longer replaces the structured Page list in the shared ComicRecord.
- **PR #567, Simplify Pages workspace header summary:** Shows the ComicRecord page count and existing double-page count without repeating archive-image totals.
- **PR #566, Clarify Pages double-page detection counts:** Reports newly detected spreads separately from the existing total.
- **PR #565, Finalize automatic Page list after legacy metadata:** Completes default Page-list generation after legacy metadata migration or preview selection.
- **PR #564, Add Pages workspace double-page detection:** Adds explicit archive scanning for double-page spreads and computed ComicInfo Page image attributes.
- **PR #563, Add on-demand Pages thumbnails and lightbox:** Adds page preview thumbnails and an on-demand lightbox.
- **PR #562, Add ComicTagger-compatible Pages workspace:** Adds inline Page record editing and reordering using the ComicRecord Page list.

## 2026-12-29

- **PR #511, Remove the browser-closed Auto Run completion popup:** Auto Run continues in the backend when the browser is closed, but no startup popup or missed-completion request is shown when the user returns. Persistent job history and per-comic results remain available in Activity Center.

## 2026-12-25

- **PR #291, Show previously tagged series in manual identification:** When a saved ComicVine series resolves but fails verification, it appears first in manual choices with its cover and failure reason. It is excluded from automatic selection and ordinary ranked results, but remains manually selectable.
- **PR #289, Report ComicInfo XML write methods in Activity Center:** Completed results identify ComicInfo.xml creation, update, or deletion, the affected comic, and the archive write/conversion method when known. Automatic/manual migration methods and Bulk Edit method counts are included.
- **PR #287, Add browser regression coverage for critical React workflows:** Added deterministic Playwright tests for Auto Migration settings persistence, unsaved metadata selection protection, Bulk Edit clear-field confirmation, rename preview/confirmation, and latest-finished Auto Run startup recovery. Browser tests run in frontend CI with mocked API responses.
- **PR #285, Report automatic metadata migrations in Activity Center:** Successful automatic metadata migrations during selected-file and folder inspection now create Activity Center results with affected comic names and migration types. No-op and failed inspections are omitted.
- **PR #283, Harden Auto Run file fingerprints:** Auto Run now checks device, inode, size, modification time, and change time at queue/retry capture, processing start, and before saving, preventing same-size replacement with preserved modification time from silently passing the baseline check.
- **PR #281, Use migration terminology in completion notice:** Changed the inspection success heading to “Metadata migration completed”.
- **PR #279, Align metadata migration popup actions with mobile navigation:** Replaced uneven popup actions with three equal-width icon-over-label actions.
- **PR #278, Remove redundant Close button from Settings modal:** Removed the footer Close button while retaining the top-right X and existing dismissal behavior.
- **PR #277, Add explicit metadata migration controls:** Added the Off-by-default Auto Migration setting, read-only inspection previews when Off, and explicit migration actions.
- **PR #275, Recover the latest finished Auto Run:** Startup recovery now requests the single retained finished run directly, independent of newer active jobs.
- **PR #273, Keep only the latest finished Auto Run:** Activity Center retains/displays one most recent finished run while keeping active and queued jobs visible, and restores live progress in Active operations.
- **PR #271, Redesign Activity Center:** Improved the expanded Activity Center presentation and activity information layout.
- **PR #270, Align ComicInfo save and deletion activity:** Made XML save activity display consistent with deletion activity.
- **PR #269, Fix lightbox outside-click dismissal:** Clicking outside the enlarged cover closes the lightbox.
- **PR #268, Make Auto Run polling incremental:** Replaced repeated full-item polling with incremental updates and bounded event responses.
- **PR #266, Unify the 500-comic bulk-operation limit:** Applied the same selection limit across inspection, Bulk Edit, rename, and Auto Run, with frontend/backend enforcement and folder truncation reporting.
- **PR #263, Improve CBR-to-CBZ conversion:** Added one-pass `bsdtar` conversion with temporary-CBZ metadata patching and validation, retaining the existing 7-Zip fallback.

## 2026-12-24

- **PR #259, Optimize CBZ ComicInfo writes with copy-and-patch:** CBZ metadata updates, duplicate repair, and ComicInfo deletion now compact ZIP records without decompressing or recompressing comic page payloads. Replacement ComicInfo is appended last, metadata-only patches avoid full CRC scans, and rollback avoids full-size copies.

- **PR #258, Stream legacy metadata migration and remove rollback copy:** Retained archive members are copied in bounded chunks, and rollback retains the original by rename instead of creating a full-size copy.
- **PR #257, Separate Docker Hub description from README:** Moved the Docker Hub description to its dedicated source file.
- **PR #256, Limit Auto Run jobs to 500 comics:** Enforced a 500-comic maximum per Auto Run job.

- **PR #254, Remove Unraid template generation:** Removed Unraid-specific CI generation, scripts, tests, and setup documentation. Docker build and publishing remain the supported deployment path.

- **PR #250, Reduce Auto Run history retention:** Finished Auto Run job history is retained for up to 30 days and capped at the 20 most recent finished jobs. Active jobs are not candidates for cleanup.
- **PR #249, Polish missed Auto Run completion notice layout:** Improved the completion notice shown when an Auto Run finishes while the user is away.
- **PR #248, Keep Auto Run screen focused on current run:** Removed history-oriented content and controls from the Auto Run screen, leaving historical activity to the Activity Center.
- **PR #247, Improve cache validation and disk usage reporting:** Improved cache revalidation and reporting of actual SQLite disk usage.
- **PR #246, Normalize Windows-style archive member paths:** Normalized archive member paths across Windows and Unix separators.
- **PR #245, Add repository integrity and CI release gates:** Added repository structure and deletion safeguards to CI and made Docker build/publish depend on key validation jobs.

## Changelog maintenance

Add entries after changes have merged and been verified on `main`. Include the PR number and describe the user-visible result. Do not list unmerged work as released.
