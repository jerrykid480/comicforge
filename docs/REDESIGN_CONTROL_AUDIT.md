# ComicForge redesign control audit

**Baseline:** `main` at `8f6c88f5f3a5594fd61429f896e7a2eda5a9befa`  
**Review date:** 2026-12-28  
**Scope:** Interactive controls in `mockups/site/index.html` compared with production frontend handlers, backend APIs and persistence. The prototype remains a visual reference, not an operational specification.

## Production control map

| Area | Prototype controls or interaction | Production implementation | Audit |
|---|---|---|---|
| Header | Brand, Activity Center summary, Settings | Product identity from application status; Activity Center component; canonical Settings menu option | Matched |
| Main navigation | Home, Edit, Auto Run, Bulk Edit, Rename, Move, More | `MENU_OPTION_LIBRARY`, `MAIN_WORKSPACE_MENU_OPTIONS`, width-measured renderer and App action registry | Matched. Desktop and mobile display the largest ordered set that fits; only remaining options appear in labeled More. |
| Edit navigation | Home, Identify, Tags, Save; Tags submenu Back, Reject Changes, Clear All Tags, Delete XML | Canonical option IDs dispatch through existing App handlers into MetadataEditor save/draft/tag operations; Back uses shared menu-context history | Matched. Back is reusable across contexts and currently appears in Edit Tags. |
| Home/file panel | Open files, open directory, browse/select comics, select all, clear selection, choose active comic | Existing mapped-folder picker, folder discovery, inspection APIs and one selected-comics list in App | Matched. No browser-local filesystem or mock file records are used in production. |
| Edit summary/editor | Cover and archive summary, read-only facts, five metadata groups, field controls, Official Series editor/copy, issue-title ComicVine preference | Existing inspection result, backend metadata contract and MetadataEditor. Save/reject, page metadata, cover replacement, Official Series and pending drafts retain their existing API flows. | Matched. Backend remains authoritative for field definitions, enumerations and validation. |
| Identify | Series candidates, search/filter, Issues, Review, cover comparison, Use this match, activity details | Existing three-stage ComicVine workflow and provider APIs, rate-limit handling, identification history and proposal confirmation | Matched. Candidate selection creates a proposal; archive writes still occur only through the metadata save flow. |
| Auto Run | Normal Run/Dry Run, cleanup preference, progress/stages, outcomes and retry | Existing Auto Run workspace and job API/worker; durable job history; Activity Center retry endpoint | Matched. Retry uses `POST /api/jobs/{job_id}/items/{item_id}/retry`, which re-inspects the current archive before retrying. |
| Bulk Edit | Five metadata tabs, fields/options, blank-value clearing confirmation, progress and per-file outcomes | Existing BulkMetadataEditor, backend-defined metadata groups and metadata save API | Matched. Selected values persist while changing tabs; no duplicate selected-comics list is added. |
| Rename | Format, padding, tokens, example, per-file filename edits, validation, refresh and apply | Existing persisted settings API, backend filename example/preview/validation/apply APIs and per-file overrides | Matched. Backend remains authoritative for filename safety and collision validation. |
| Move | Per-comic saved Series, suggested destination, proposed path, folder selection, refresh, status and confirmation | Existing Move workspace, mapped-folder browsing, preview/apply APIs and remembered destination history | Intentionally preserved. The owner explicitly asked to keep the existing Move interaction. |
| Activity Center | Active progress, Auto Run history, expandable per-comic results, filters, retry, recent-result dismissal and clear | Activity context, server-backed jobs/history, job detail and retry APIs; recent non-job notifications remain session-scoped | Matched. Auto Run history is durable; other recent operation notices are session-level by design. |
| Settings: Cache | Cache totals/category stats, per-category clear, cleanup, clear all and confirmation | Existing cache statistics and cache category/cleanup/delete endpoints | Matched. Cache data is not represented by local mock counters. |
| Settings: File renaming | Format, issue/volume padding, token insertion, live example and save status | `GET/PUT /api/settings`, persistent SQLite settings and backend filename example | Matched. Reload-persistence coverage added in PR #441. |
| Settings: Inspection | ComicVine Official Series destination and Auto Migration switches | `GET/PUT /api/settings`, existing settings store and inspection/identification handlers | Matched. Reload-persistence coverage for Auto Migration added in PR #441. |
| Workspace-specific navigation | Auto Run: Start, Edit, Bulk Edit, Rename, Move. Bulk Edit: Start, Edit, Auto Run, Rename, Move. Rename: Start, Refresh Preview, Edit, Auto Run, Bulk Edit, Move. Move: Start, Refresh Preview, Edit, Auto Run, Bulk Edit, Rename. | Dedicated ordered arrays in `menuOptionLibrary.ts`; stable action IDs dispatch through App to existing Auto Run, Bulk Edit, Rename and Move handlers | Matched. Start retains existing validation and confirmation behavior. Refresh Preview reuses the existing preview requests. Embedded duplicate footer actions are removed. |
| Workspace headers | Edit Workspace, Identify Workspace, Auto Run Workspace, Bulk Edit Workspace, Rename Workspace, Move Workspace | Workspace-specific React headers with the approved eyebrow labels | Matched. |
| Responsive behavior | Shared menu, mobile placement, More overflow, mobile detail-pane workspaces and Activity Center full-screen treatment | Shared option definitions and navigation renderer; same workspaces render on desktop/mobile; mobile Activity Center styling | Updated in this PR. The renderer measures the active workspace's actual option widths and available navigation size, recalculates on resize/layout changes, and generates More only for options that do not fit. |

## Demo-only prototype behavior, intentionally not migrated

- File/folder browser sample records and simulated operating-system selection.
- Fictional ComicVine candidates, scores, evidence and sample search activity.
- Fake Auto Run, Bulk Edit, Rename and Move operation results, progress and success/failure state.
- Simulated validation/apply outcomes and in-memory settings/cache values.
- Historical Actions context in the standalone prototype. It is not present in the approved production navigation.
- Any click path that only changes prototype state and does not call a real application API.

Production must continue to use mapped paths, backend validation, real job state, persisted settings, and explicit confirmation boundaries. Do not port demo data or mock success paths.

## Reusable Back navigation

PR #443 implements the approved prior-context contract with `frontend/src/navigation/menuContextHistory.ts`. The helper supports arbitrary string context IDs, pushes the current context on navigation, replaces a context without adding a history entry, and pops the previous context with a Main fallback. App uses the shared helper for Main, Edit and Edit Tags. The visible menu Back action, mobile browser Back from the Tags submenu, and the post-action return from Reject/Clear/Delete all use the same previous-context handler.

Unit tests cover arbitrary context identifiers, push/pop ordering, replacement and empty-history fallback. Playwright covers navigation through Home and Edit into Tags, then Back to the prior Edit context. No backend API, database, or archive behavior changes.

## Architecture and persistence review

Phases 1 through 5 reused existing backend APIs, job stores, settings SQLite storage, cache endpoints and archive-operation boundaries. No new API route, database, table, or schema migration was required for the redesign work reviewed here. Presentation and stable menu definitions belong in the frontend; backend services continue to own validation, persistence, filesystem/archive operations and job execution.

The CI workflow now preserves the documentation-only optimization while satisfying branch protection: repository integrity, change detection, lightweight branding and Compose checks run; backend/frontend test matrices and Docker image builds are skipped; the required aggregate and Docker gate jobs complete successfully rather than being skipped.

`ARCHITECTURE.md` and `docs/DATA_MODEL.md` therefore require no schema/ownership edits for this phase. Project status, roadmap, migration status, and menu-designer records are synchronized with the implementation in PR #443.
