# ComicForge Changelog

This file records user-visible changes verified from merged pull requests. It is not intended to duplicate every internal commit.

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
