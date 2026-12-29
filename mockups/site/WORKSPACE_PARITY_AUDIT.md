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
| Edit | `EditWorkspaceDisplay`, `EditMetadataFields`, App-owned draft/save/proposal state | Five metadata tabs, sample values, Official Series Edit/Copy, and a read-only technical summary | **Partial.** Missing the production comic identity/cover/archive summary, metadata source/schema status and value legend, page editor, cover replacement workflow, field-level proposal selection, pending-draft lifecycle, and production validation/save states. |
| Identify | App-owned ComicVine session plus `IdentifyCurrentComicDisplay`, `IdentifyActivityDisplay`, `IdentifyThreeStageReview` | Fixed sample series/issues, text-only cover placeholders, three stages, local proposal return | **Partial.** Missing live search/session behavior, candidate cover images and match evidence, previously-tagged failed candidate, grid/list and filter controls, issue cover browser/preview, local-vs-provider cover comparison, activity/error/rate-limit states, and real proposal-field selection. |
| Auto Run | `AutoRunModal`, `CurrentComicDisplay`, `IdentificationStagesDisplay`, `ActivityDisplay` | Static current-comic and activity cards; Start only displays a toast | **Not at parity.** Missing Normal/Dry Run configuration, remove-completed option, 500-item limit, job lifecycle states, current comic/stage updates, per-comic activity, completion counts, failed-item retry, and narrow-screen two-panel navigation. |
| Bulk Edit | `BulkMetadataEditor` and backend `metadata_field_contract().bulk_groups` | 38 editable metadata fields with enable checkboxes and a local preview/confirmation | **Partial, field groups now aligned.** The demo now uses the production bulk group order and titles (Issue, Credits, Story & Content, Notes & Sources, Technical) and only exposes the 38 editable bulk fields. It no longer presents read-only fields as bulk-editable. It still lacks selected-blank clear confirmation, batch progress, per-file results/errors, and Activity write-method reporting. |
| Rename | App-owned settings/example/preview/apply workflow plus `RenamePreviewDisplay` | Production-like header, collapsible format editor, token insertion, example, manual filenames, local validation and refresh | **Partial.** Presentation is closer, but the demo does not load or persist settings, use the production example/preview endpoints, apply server conflict validation, confirm against a current backend preview, update selected paths/page-name state, or report real operation results. |
| Move | `MoveWorkspace` and `MoveDestinationsDisplay` | Per-comic local destination rows, root-level sample folder picker, same-series apply option | **Partial.** Missing saved-Series/remembered-destination suggestions, nested mapped-folder browsing and pagination, pending-draft protection, server preview/validation, stale destination handling, confirmation, rollback/error outcomes, completed move rows, selection/path synchronization, and Activity details. |
| Activity Center | `ActivityCenter` and Activity context | Three fixed sample events | **Not at parity.** Missing active operations, status/history grouping, timestamps/durations, expandable Auto Run results, status filters/counts, failed-item retry, expandable Move results, and refresh/dismiss/clear behavior. |

## Shared file selection and navigation

Production's Selected Files area supports Open files and Open dir, inspected-result status, single active-comic selection in Edit, multi-selection for batch workspaces, Select All/Clear Selection, selection limits, pending-draft safeguards, paging through inspected results, keyboard navigation, and a narrow-screen drawer.

The current demo now has production-labeled Open files/Open dir actions, a mapped-directory sample picker, an inspected-results list, Select All/Clear Selection for batch workspaces, single-selection in Edit, multi-selection in batch workspaces, and a 500-item selection cap. The list remains persistent on wide screens and uses a slide-out drawer on narrow screens. The picker and inspection are simulated over fixed sample data. It still does not implement real filesystem discovery/inspection, API-backed status/error rows, nested folder traversal, pagination, keyboard arrow navigation, pending-draft safeguards, or asynchronous inspection progress.

Production workspace composition is defined by `frontend/src/workspaces/workspaceDefinitions.ts`. Auto Run and Identify use two panels with narrow-screen panel navigation; Edit, Bulk Edit, Rename, and Move use one panel. The demo must preserve those compositions and distinguish the two panel contexts where applicable.

## Required parity work

1. Rebuild Edit's visible identity and metadata information around the production editor contract, including page and cover controls, proposal and pending-draft states.
2. Rebuild Identify's candidate and issue review displays with cover-bearing sample data, evidence, filtering/layout controls, and activity states.
3. Rebuild Auto Run as the production two-panel configuration/running/completed flow, including simulated lifecycle and retry states.
4. Bulk Edit's group order, tab labels, and 38 editable fields now match the production `bulk_groups` contract. Add selected-blank clear confirmation, batch progress, per-file outcomes, and accurate demo-only completion.
5. Keep Rename's production presentation but make all format, preview, conflict, and confirmation transitions internally consistent and explicitly simulated.
6. Rebuild Move's nested folder browsing, preview validation states, pending-change guard, confirmation, and completed-result presentation with sample data.
7. Expand Activity Center. Shared file selection now has Open files/Open dir, Select All/Clear Selection, 500-item selection limits, and the correct single/multi-selection distinction; remaining gaps are listed above.
8. Keep the README truthful: this single-file demo cannot inspect or modify real files, call ComicForge APIs, or run background jobs.

## Verification boundary

Static source checks and JavaScript parsing can verify the standalone demo's markup and script structure. They do not prove real browser interaction, visual fidelity at all viewport sizes, backend equivalence, or archive-operation behavior. Any claim of browser verification must identify the browser test actually run. Production behavior remains governed by the React implementation and existing API/service contracts, not by the HTML prototype.
