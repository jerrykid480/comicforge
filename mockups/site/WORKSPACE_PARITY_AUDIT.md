# Demo workspace production-parity audit

**Audit date:** 2026-12-28  
**Compared against:** `main` production React components and workflow controllers, plus the current demo branch `mockups/persistent-file-list-bulk-metadata`.  
**Purpose:** Identify presentation and interaction gaps before describing the standalone HTML demo as production-parity.

## Audit conclusion

The demo is an interactive, fictional-data prototype, not a production-equivalent implementation. It has some matching layouts and local interactions, but it does not reproduce all production information, workflow states, validation, or operation outcomes. It must not be described as functionally equivalent to the production application.

The demo intentionally has no backend connection. Real archive inspection, ComicVine searches, metadata writes, background jobs, file renames, and file moves cannot be performed by this standalone HTML file. The parity target is therefore the visible information architecture and simulated interaction flow, while preserving clear demo-only labeling for operations that cannot be real.

## Workspace comparison

| Workspace | Production source of truth | Current demo behavior | Audit result |
|---|---|---|---|
| Edit | `EditWorkspaceDisplay`, `EditMetadataFields`, App-owned draft/save/proposal state | Five metadata tabs, comic identity/archive summary, source status and value legend, page-level fields, cover replacement staging, Official Series Edit/Copy, and field-level proposal toggles | **Partial, display coverage improved.** The demo now represents the identity panel, metadata source/value legend, page types/double-page/bookmarks, cover replacement staging, and Use match toggles. It still lacks real cover preview/upload validation, rich-text summary editing, filename-derived/new/replaced field styling, pending draft persistence, schema validation, backend save/comparison, and the full cover modal interaction. |
| Identify | App-owned ComicVine session plus `IdentifyCurrentComicDisplay`, `IdentifyActivityDisplay`, `IdentifyThreeStageReview` | Three stages with sample candidate covers, match evidence, previously-tagged failed candidate, grid/list and filters, issue cover choices, local/provider comparison, and proposal-field toggles in Edit | **Partial, review information improved.** The demo now has sample covers, evidence, filters, grid/list layout, previously-tagged candidate, issue browser, comparison, activity summary, and proposal selection. It still lacks live ComicVine search/session behavior, real provider covers, API errors/rate limits, cross-volume matching, and the production activity/session state. |
| Auto Run | `AutoRunModal`, `CurrentComicDisplay`, `IdentificationStagesDisplay`, `ActivityDisplay` | Normal/Dry Run configuration, remove-completed option, 500-item cap, sequential simulated job lifecycle, current-comic stages, activity, counts, outcomes, retry, and narrow-screen panel navigation | **Partial, interaction flow improved.** The demo now simulates configuration, sequential processing, stage/activity updates, outcome counts, removal of saved/unchanged items, failed-item retry, and narrow-screen panel switching. It still lacks actual background jobs, resumable job state, server polling/events, exact identification evidence, and production Activity Center integration. |
| Bulk Edit | `BulkMetadataEditor` and backend `metadata_field_contract().bulk_groups` | Exact production bulk group order and 38 editable fields, field enablement, blank-clear confirmation, sequential progress, per-comic results and errors | **Partial, core visible workflow represented.** The demo now mirrors the production bulk groups and fields, confirms selected blank clears, processes each sample comic sequentially, and reports saved/failed outcomes. It still lacks real backend save behavior, exact per-field value contracts and Activity write-method reporting. |
| Rename | App-owned settings/example/preview/apply workflow plus `RenamePreviewDisplay` | Production-like header, collapsible format editor, token insertion, example, manual filenames, local validation and refresh | **Partial.** Presentation is closer, but the demo does not load or persist settings, use the production example/preview endpoints, apply server conflict validation, confirm against a current backend preview, update selected paths/page-name state, or report real operation results. |
| Move | `MoveWorkspace` and `MoveDestinationsDisplay` | Saved-Series remembered destination suggestions, nested sample folder picker, same-series apply, pending-draft guard, local validation, confirmation, and completed move rows | **Partial, visible flow represented.** The demo now includes remembered destinations, nested sample folders, same-series apply, pending-draft protection, collision/stale-folder checks, confirmation, completed rows, and Activity details. It still lacks real mapped-directory browsing/pagination, backend preview, rollback on partial failure, archive path synchronization, and real operation status. |
| Activity Center | `ActivityCenter` and Activity context | Dynamic demo operation records, Active/Completed/Needs attention filters and counts, expandable Auto Run/Bulk Edit/Move details, retry, dismiss, refresh, and clear completed | **Partial, interactions represented.** The demo now reflects its simulated workspace operations and exposes status filters, counts, expandable results, retry, dismiss, refresh, and clear-completed actions. It still lacks production job history, server timestamps/durations, persistent activity, actual retry requests, and operation-level event streaming. |

## Shared file selection and navigation

Production's Selected Files area supports Open files and Open dir, inspected-result status, single active-comic selection in Edit, multi-selection for batch workspaces, Select All/Clear Selection, selection limits, pending-draft safeguards, paging through inspected results, keyboard navigation, and a narrow-screen drawer.

The current demo now has production-labeled Open files/Open dir actions, a mapped-directory sample picker, an inspected-results list, Select All/Clear Selection for batch workspaces, a separate active comic for Edit, multi-selection for batch workspaces, and a 500-item selection cap. The list remains persistent on wide screens and uses a slide-out drawer on narrow screens. The picker and inspection are simulated over fixed sample data. It still does not implement real filesystem discovery/inspection, API-backed status/error rows, nested source-folder traversal, pagination, keyboard arrow navigation, pending-draft confirmation matching the production dialog, or asynchronous inspection progress.

Production workspace composition is defined by `frontend/src/workspaces/workspaceDefinitions.ts`. Auto Run and Identify use two panels with narrow-screen panel navigation; Edit, Bulk Edit, Rename, and Move use one panel. The demo must preserve those compositions and distinguish the two panel contexts where applicable.

## Required parity work

1. Finish Edit's remaining parity: rich-text summary, value-state styling, actual cover preview/validation, pending-draft persistence, schema feedback, and save/comparison result states.
2. Finish Identify's remaining parity: real search/session states, cross-volume matching, detailed issue/cover evidence, and production activity/error states.
3. Finish Auto Run's remaining parity: job resume/polling/error states, detailed result activity, and integration with Activity Center.
4. Bulk Edit's group order, tab labels, and 38 editable fields now match the production `bulk_groups` contract. The demo also simulates blank-clear confirmation, progress, and per-file outcomes. Remaining work is backend value/write behavior and operation details.
5. Keep Rename's production presentation but make all format, preview, conflict, and confirmation transitions internally consistent and explicitly simulated.
6. Move now represents nested folder navigation, remembered destinations, pending-change guard, validation, confirmation, and completed results with sample data. Remaining work is backend browsing/preview and archive path behavior.
7. Expand Activity Center. Shared file selection now has Open files/Open dir, Select All/Clear Selection, 500-item selection limits, and the correct single/multi-selection distinction; remaining gaps are listed above.
8. Keep the README truthful: this single-file demo cannot inspect or modify real files, call ComicForge APIs, or run background jobs.

## Verification boundary

Static source checks and JavaScript parsing can verify the standalone demo's markup and script structure. They do not prove real browser interaction, visual fidelity at all viewport sizes, backend equivalence, or archive-operation behavior. Any claim of browser verification must identify the browser test actually run. Production behavior remains governed by the React implementation and existing API/service contracts, not by the HTML prototype.
