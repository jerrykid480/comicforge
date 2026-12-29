# Production workspace architecture discovery

**Status:** Phase 6 integration audit and mockup-led workspace rebuild in progress  
**Baseline:** Phase 1 discovery at `573682dfe023ac96ce6ea73432f71c8142714869`  
**Scope:** Production React workspace composition, reusable display components, responsive panel shell, state ownership, migration sequence, and regression strategy.  
**Implementation status:** Phases 1 through 5 are complete. Auto Run, Identify, Edit, Bulk Edit, Rename, and Move are migrated to the shared shell. PR #479 began Phase 6 and merged as `e381a8594b5353a69348171faf54caacc5c97bed`; post-merge Application CI #2322 passed all 12 jobs.

## Executive finding

ComicForge has working workspace-specific UI and domain workflows. The typed production component registry and shared one/two-panel workspace shell are in place. All six workspaces, Auto Run, Identify, Edit, Bulk Edit, Rename, and Move, are migrated and post-merge verified. Phase 6 is auditing integration boundaries and rebuilding workspace presentations from the approved mockups.

The current implementation is a hybrid:
- `App.tsx` owns the main application layout, workspace navigation, selected-comic context, most Identify workflow state and rendering, Rename settings state and preview/apply orchestration, and integration callbacks; the registered `RenamePreviewDisplay` owns the Rename workspace presentation.
- Auto Run, Bulk Edit, Move, Metadata Editor, and Activity Center have separate React component files, but each has different prop contracts and lifecycle responsibilities.
- `.workspace-panel`, `.workspace-panel-heading`, and `.workspace-panel-content` are styling/layout primitives only.
- The mockup has stable component and panel IDs and a composition editor, but its component definitions are static HTML demonstrations, not production React components.

The migration should therefore add a thin, typed composition layer around existing workflows, then extract real display boundaries incrementally. It must not replace the existing domain workflows or introduce a second implementation of their API, archive, persistence, or job behavior.

## Verified production baseline

### Main application and state ownership

`frontend/src/App.tsx` is 2,932 lines at the baseline commit. It currently:
- Owns the outer application and selected-file/workspace composition.
- Owns viewport-based desktop/mobile mode selection and contextual workspace menu selection.
- Measures workspace navigation option widths for the More overflow behavior. This is menu sizing, not a panel-width observer.
- Owns the selected comic list, inspected results, active comic, pending metadata drafts, and per-file status state.
- Owns the Identify session model, including Series, Issues, and Review stage, candidate selection, activity log, request cancellation/session identity, and ComicVine request orchestration.
- Owns Rename settings, preview rows, per-comic filename overrides, and the Rename workflow rendering.
- Mounts the existing Auto Run, Bulk Edit, and Move components and passes their callbacks and request signals.
- Owns cross-workspace operations that update the selected-file list and active comic after a save, rename, move, or Auto Run result.

This makes `App.tsx` the main integration boundary. It should be reduced gradually, not rewritten wholesale. Selection, pending drafts, active comic, and navigation state should remain application-level state unless a reviewed extraction establishes a better owner.

### Existing React component inventory

| Existing source | Current responsibility and state | Current integration boundary | Production migration assessment |
|---|---|---|---|
| `frontend/src/AutoRunModal.tsx` | Auto Run configuration, Normal/Dry Run mode, job creation/recovery, current item, identification stages, per-comic activity, results, retry, and completion state. Uses Activity context and job APIs. | Receives selected files and callbacks for restore, status, save, selection removal, running lock, job completion, and Start availability. Has an `embedded` presentation mode. | Keep the workflow controller and job lifecycle here. Extract registered display units from its JSX through typed child components or adapters. Do not split job ownership across display components. |
| `frontend/src/BulkMetadataEditor.tsx` | Backend-defined bulk field groups, selected fields, draft values, batch save, blank-field clearing confirmation, progress, and per-file results. | Receives selected paths/archive types, save callback, operation-busy callback, Start request, and Start availability. | Registered as `bulk-editor` through a typed adapter while remaining the workflow owner. Its five metadata groups remain internal navigation, not workspace panels. Keep batch processing, API calls, confirmation, progress, and result state in this existing component. |
| `frontend/src/MoveWorkspace.tsx` | Destination preview, per-comic destination overrides, mapped-folder browser, validation, confirmation, apply, completed results, and Activity notifications. | Receives selected paths, pending-change count, move callback, busy callbacks, Start/Refresh request signals, and availability callbacks. | Keep safe preview/apply and folder browsing behavior in the Move controller. The display is extracted into `MoveDestinationsDisplay` and registered as `move-destinations` in the shared single-panel shell. Folder selection updates the override and triggers preview refresh automatically. The folder picker can optionally apply the chosen destination to all selected rows whose saved ComicInfo.xml Series matches the current row using trimmed, case-insensitive comparison. The manual Refresh Preview action remains available through the shared workspace menu. The API, rollback, conflict, remembered-destination, and archive-path synchronization behavior remain unchanged. |
| `frontend/src/workspaces/edit/components/EditWorkspaceDisplay.tsx` | Registered `edit-metadata` display. Renders comic identity and cover beside the metadata editor in one workspace panel. | Receives active inspection, cover state, page names, formatting callback, and typed editor callbacks from App. | Presentation only. The shell header owns the persistent title. Container queries adapt the identity/editor composition to actual panel width. Preserve mobile swipe-to-next-comic navigation. |
| `frontend/src/workspaces/edit/components/EditMetadataFields.tsx` | Metadata field state, five internal tabs, draft and page state, selected ComicVine proposal fields, cover replacement staging, save, tag actions, and validation feedback. | Receives the active archive, metadata, pending draft, proposed metadata, save/tag request signals, and callbacks through `EditWorkspaceDisplay`. | Replaces the legacy top-level `MetadataEditor.tsx` while retaining its proven metadata contract and existing API/archive workflows. The five tabs remain internal navigation, not workspace panels. |
| `frontend/src/workspaces/edit/metadataTypes.ts` and `types.ts` | Typed contracts for field editor state, pending drafts, and the registered Edit display context. | App supplies cross-workspace requests/callbacks through `EditWorkspaceDisplay`. | Keep the stable `edit-metadata` registry ID; do not retain a second legacy editor wrapper or duplicate prop contracts. |
| `frontend/src/ActivityCenter.tsx` and `frontend/src/activity/ActivityContext.tsx` | Header summary, active operation display, durable Auto Run history, expanded per-comic outcomes, filtering, failed-item retry, and session operation notices. | Shared Activity provider and job APIs. | Activity Center remains a separate header-level surface and source of overall Auto Run progress/history. The Auto Run workspace Activity component is a per-comic event log and must not duplicate job-level progress. |
| `frontend/src/App.tsx` Identify JSX and state | Three-stage Series, Issues, Review flow and candidate selection are embedded in App. Current comic and activity context are also drawn from App state. | Uses existing ComicVine API helpers and backend provider endpoints, selected archive, pending draft, and explicit confirmation/save callbacks. | This is not yet a standalone component. Extract the Identification Review component only after defining its complete typed context contract and preserving cancellation, session identity, pending proposal, and explicit confirmation behavior. |
| `frontend/src/App.tsx` Rename JSX and state | Saved format settings, padding, backend example, preview, per-file overrides, validation, apply, and operation activity. | Existing settings, rename example, preview, and apply APIs, plus selected file list and pending-change state. | Extract as `rename-preview` with an adapter. Backend filename formatting and conflict validation remain authoritative. |
| `frontend/src/App.tsx` selected comic summary and Auto Run JSX | Selected archive identity, cover, filename, match/status context, current Auto Run item and stage state. | App selection state or Auto Run's active job state depending on workspace. | There are two distinct contexts. Do not create one component with hidden assumptions about which state owns the current comic. Use separate registered IDs and typed adapters as the mockup defines. |

### Existing styles and responsive behavior

The current shared panel styles are in `frontend/src/styles.css`:
- `.workspace-panel` supplies a flex column, minimum sizing, border, radius, and background.
- `.workspace-panel-heading` supplies a fixed heading row.
- `.workspace-panel-content` supplies a scrollable content region.

Auto Run currently uses `.auto-run-columns` as a two-column grid and a CSS container query. At a narrow container width, the grid changes to two stacked rows. That is not the approved narrow-screen interaction, which displays one complete panel at a time with panel navigation. This existing CSS must not be mistaken for the completed shared shell.

The application also has viewport-based desktop/mobile placement in `App.tsx` and a mobile file-selection drawer. The workspace panel shell must use its own measured workspace container width, not reuse the viewport breakpoint or the menu's width-measurement code.

## Approved workspace composition

Panel IDs identify placement slots. Component IDs identify display units. Neither is a display label or a screen-size identifier. A panel contains an ordered list of component IDs.

| Workspace | Panel 1, ordered components | Panel 2, ordered components | Internal navigation |
|---|---|---|---|
| Auto Run | `current-comic`, `identification-stages` | `activity` | Run configuration and result state remain workflow-specific. Activity Center owns overall job progress and percentage. |
| Identify | `identify-current-comic`, `identify-activity` | `identify-three-stage-review` | Series, Issues, and Final Review remain inside the Review component. Final Review shows both the local archive cover and ComicVine cover and requires explicit acceptance. |
| Edit | `edit-metadata` | None | Issue, Credits, Story & Content, Notes & Sources, Technical & Pages remain internal metadata tabs. |
| Bulk Edit | `bulk-editor` | None | Five metadata groups remain internal tabs. Only checked fields apply; a checked blank field clears that field. |
| Rename | `rename-preview` | None | Format editor and per-file filename preview remain in one panel. |
| Move | `move-destinations` | None | Per-comic destination preview and folder selection remain in one panel. The approved directory-selection refresh and apply-to-all-matching-series behavior must be retained or completed in its later focused implementation. |

The ten registered IDs are:
`current-comic`, `identification-stages`, `activity`, `identify-current-comic`, `identify-activity`, `identify-three-stage-review`, `edit-metadata`, `bulk-editor`, `rename-preview`, and `move-destinations`.

The two Current Comic components and two Activity components have distinct IDs because their state source and meaning differ by workflow. Do not merge them merely because their visible labels are similar.

## Production architecture

### 1. Workspace definitions

Use source-controlled TypeScript definitions as the initial production configuration. The initial release does not add a database table, API, browser storage, or user-facing persistence for arbitrary layouts. No end-user saved-layout requirement has been approved.

Definitions should contain:
- Stable workspace ID and header metadata.
- One or two stable panel IDs.
- Panel label and ordered component IDs.
- Optional layout constraints only when required by a verified content need, not per-device variants.

Validate definitions at startup or in unit tests:
- Workspace IDs, panel IDs, and component IDs are unique in their respective scopes.
- Each workspace has one or two panels.
- Every referenced component exists in the registry.
- A component appears at most once within a workspace unless a later explicit requirement justifies multiple instances.
- Panel and component order is deterministic.
- One-panel workspaces do not render panel navigation.

A future user-editable composition feature can persist validated layout data separately from the component registry. That is a separate product decision and must not be smuggled into this migration.

### 2. Component registry

The production registry maps stable component IDs to actual React components and typed adapters. It must not use HTML strings, DOM templates, dynamic imports, or copied mockup markup.

Each entry should declare:
- Stable ID and human-readable label.
- A real React component.
- A typed props contract or a typed adapter that derives props from the owning workspace context.
- Optional capability metadata needed for validation or configuration UI.

Do not force every component to accept one untyped bag of props. The existing workflows have materially different contracts. Prefer typed workspace context plus per-entry adapters, so an Auto Run component cannot accidentally receive Identify-only state.

A display component owns its display-specific local state and interactions. Existing workflow controllers/services retain API calls and domain behavior. When a component is only a visual slice of a larger workflow, keep the workflow controller as the owner and pass explicit callbacks/data to the slice.

### 3. Shared shell

The shared shell owns only:
- Persistent workspace header placement.
- One-panel or two-panel composition.
- Wide and narrow panel layout.
- Panel navigation controls and swipe handling.
- Per-panel scroll containment.
- Focus and accessibility behavior for panel changes.
- Keeping inactive panel component trees mounted while switching panels.

It does not own:
- Comic selection or pending metadata drafts.
- ComicVine search/matching/acceptance.
- Metadata comparison or save rules.
- Auto Run job creation, execution, recovery, retries, or progress.
- Rename formatting, preview validation, or apply.
- Move path validation, preview, confirmation, or filesystem mutation.
- Activity Center job history.

### 4. Responsive behavior

- Measure the actual workspace content container with `ResizeObserver`.
- Wide mode shows both panels side by side.
- Narrow mode shows exactly one complete panel at a time and provides clear labeled panel navigation.
- Do not stack the two panels vertically as the narrow layout.
- Keep the workspace header outside the panel swipe region.
- Keep panel navigation keyboard-accessible with clear selected state and focus indication.
- Swipe recognition must not interfere with vertical scrolling, controls, text selection, or nested horizontal scrollers.
- Respect reduced-motion preferences.
- Each panel owns its scroll container.
- Do not unmount the inactive panel when changing the active panel. Use visibility/presentation changes that preserve component state, scroll position, and in-progress input.
- Do not duplicate component trees to create separate desktop and mobile views.

The exact minimum width, panel proportions, gesture thresholds, and visual treatment are implementation details to establish with measured production content during the shell PR. Do not copy the mockup's illustrative breakpoint as a production constant.

### 5. Component lifetime and state

Panel switching must not remount a panel's components. The initial implementation should keep both panel trees mounted and change only their visibility and interaction state. This is required for metadata drafts, Auto Run logs, candidate selections, scroll positions, and Move preview state.

Stable React keys should be derived from component IDs. Reordering siblings within a panel should not reset their state. Moving a component between panel parents during a live editing session can change its React parent and remount it; live composition editing is not part of this first production migration. If runtime component movement is later required, define an explicit state-preservation mechanism before implementing it.

Application-level state remains above the shell where it is shared across workspaces. Component-local state remains with its owning component. Do not lift all component state into App or the shell merely to make registration possible.

### 6. API and persistence boundaries

Reuse existing backend contracts and services. The existing documented routes remain authoritative for mapped file browsing, inspection, metadata fields/comparison/save, ComicVine identification, jobs, rename preview/apply, move preview/apply, and settings.

The shared shell must not make API requests. Registry adapters may connect existing application state and callbacks to components, but they must not duplicate backend validation.

Keep existing storage ownership unchanged:
- `/config/settings.sqlite3` for preferences and durable application history.
- `/config/jobs/jobs.sqlite3` for durable Auto Run jobs and results.
- `/config/cache/application.sqlite3` and discovery cache for disposable cache data.
- Existing browser IndexedDB use for page-name inspection state.

Do not add a database or API for workspace definitions in this phase.

## Phase 2 implementation: typed registry and shared shell (merged in PR #471)

The Phase 2 foundation was merged in `frontend/src/workspaces/` without replacing any existing workspace rendering or workflow behavior.

### Source modules

- `workspaceTypes.ts` defines the stable workspace, panel, and component ID unions and the typed panel/workspace definitions.
- `workspaceDefinitions.ts` records the six approved workspace compositions and validates unique IDs, one/two panel limits, component references, non-empty labels, and no duplicate component placement within a workspace.
- `workspaceComponentRegistry.ts` provides typed React component registration. Each entry supplies a props type guard, so the registry can erase heterogeneous prop types safely at the composition boundary. Duplicate registrations and missing workspace components are detected.
- `shell/WorkspaceShell.tsx` provides a generic one/two-panel shell. It measures its own container with ResizeObserver, keeps panel component trees mounted, owns the panel navigation, keyboard interaction, touch swipe recognition, and panel scroll containers.
- `shell/WorkspaceRenderer.tsx` resolves ordered component IDs through a registry and places the results in the configured panel slots.
- `shell/workspaceShell.css` contains shell presentation styles, separate from workflow-specific styles.

The initial wide-layout threshold is 760 CSS pixels. It is a shared starting point based on two panels with useful minimum content width, not a viewport breakpoint. It remains a tunable shell prop and must be validated against the actual Auto Run and Identify content during their pilot migrations.

### Shell behavior

- One-panel workspaces render one panel and no panel navigation.
- Two-panel workspaces show both panels side by side at or above the container threshold.
- Below the threshold, exactly one full panel is visible with labeled tab navigation.
- Inactive panel sections remain mounted and are hidden/inert, preserving local React state and each panel's scroll position.
- The header slot remains outside the panel viewport and swipe handling.
- Arrow keys, Home, and End navigate the narrow panel tabs with roving focus.
- Touch swipes require a predominantly horizontal gesture and ignore interactive controls and elements marked `data-workspace-no-swipe`. CSS uses `touch-action: pan-y` so vertical scrolling remains native.
- Reduced-motion preference is respected; the shell does not require animation to change panels.

The shell was intentionally introduced without replacing existing workspaces in Phase 2. Phase 3 now integrates it into Auto Run's started and completed states through `AutoRunModal`; the pre-run configuration remains unchanged. Identify, Edit, Bulk Edit, Rename, and Move continue using their existing production rendering until their own components are extracted and registered. This avoids placeholder components and keeps API/job/archive behavior out of the shell.

### Phase 2 verification

- Node tests cover approved workspace mappings, ID and panel validation, typed registration guards, duplicate registrations, and missing registry entries.
- A dedicated Vite/Playwright harness exercises wide and narrow layouts, parent-container resizing, mounted state and scroll preservation, keyboard navigation, touch-swipe filtering, and one-panel behavior.
- The harness is served only by the workspace-specific Playwright dev-server config. It is not imported by the production application entry point.
- CI runs the registry tests and shell browser tests in both supported Node matrix jobs.

## Phase 3 implementation: Auto Run pilot

The Auto Run pilot uses the Phase 2 shell for every started job state, including a completed job whose summary and failed-item retry controls remain available. The pre-run configuration screen remains unchanged so Normal/Dry Run and remove-completed-from-selection options are still presented before execution.

### Registered Auto Run display units

- `current-comic`: current filename, series match state, current stage, and active/completed state.
- `identification-stages`: Series, Issues, and Compare & Save stage statuses.
- `activity`: live per-comic event log, error, completion counts, and failed-item retry controls.

These are real React components under `frontend/src/workspaces/autoRun/components/`, registered with per-component runtime props guards in `autoRunComponentRegistry.ts`. The Auto Run layout is resolved from the shared `WORKSPACE_DEFINITIONS` and rendered through `WorkspaceRenderer`.

### Ownership retained

- `AutoRunModal` remains the workflow controller. It still owns job creation, active-job recovery, polling, event sequencing, sequential processing state, retry requests, save callbacks, and selection updates.
- App still owns the shared workspace navigation lock and selected-file state.
- Activity Center remains the source of overall job progress, percentage, durable history, and cross-workspace retry access.
- The Auto Run Activity panel displays only per-comic activity and completion outcomes. It does not add a duplicate job-level progress bar.
- The shell owns only panel placement, container-width mode, navigation, and mounted-panel presentation.

### Verification added

- Existing Auto Run lifecycle tests continue to cover configuration, job creation, current comic, stages, live activity, completion, result statuses, retries, and navigation locking.
- New narrow-screen coverage verifies the current-comic/stages panel and Activity panel switch through the shared navigation while the workspace header and navigation lock remain intact.
- A completed-job regression verifies failed-item retry is available from the Activity panel and re-enters the existing queued/running lifecycle.
- The shared shell's isolated Playwright tests cover state and scroll preservation independently of Auto Run.

## Migration sequence

### Phase 1: Discovery and architecture baseline
- [x] Refresh main, open PRs, and current CI before starting.
- [x] Inventory existing workspace components and state/API ownership.
- [x] Confirm approved panel/component IDs and workspace mapping.
- [x] Record shell, registry, responsive, lifetime, and persistence contracts.
- [x] Record migration order, risk areas, and regression strategy.
- [x] Merge this architecture record before runtime implementation (PR #470).

### Phase 2: Typed registry and shared shell (merged in PR #471)
- [x] Add workspace/component ID types and source-controlled workspace definitions.
- [x] Add the typed React component registry and adapters.
- [x] Add the shared header/panel shell with ResizeObserver container measurement.
- [x] Add persistent mounted panel trees, panel-local scroll, labeled panel controls, keyboard behavior, swipe handling, and reduced-motion support.
- [x] Add configuration validation and isolated shell tests.
- [x] Keep workflow controllers and domain behavior outside the shell; register real React display components incrementally.

### Phase 3: Auto Run pilot (implemented and merged in PR #472)
- [x] Extract `current-comic`, `identification-stages`, and `activity` as independently registered React display units.
- [x] Render active and completed Auto Run jobs through the shared two-panel shell. Keep the pre-run configuration view intact.
- [x] Keep Auto Run job controller, sequential processing, recovery, retry, and lifecycle ownership in `AutoRunModal`.
- [x] Preserve Activity Center as the sole owner of overall job progress and percentage.
- [x] Keep the existing App-level navigation lock and status callbacks unchanged.
- [x] Keep completion summaries and failed-item retry controls in the Activity panel.
- [x] Add desktop and narrow-screen Auto Run integration coverage.
- [x] Complete CI review and merge the Auto Run pilot.


### Phase 4: Identify (merged in PR #473; post-merge CI passed)
- [x] Register `identify-current-comic`, `identify-activity`, and `identify-three-stage-review` as independent React display units.
- [x] Render Identify through the shared responsive workspace shell using the agreed two-panel composition.
- [x] Keep the existing App-owned Identify session, request cancellation/session identity, provider polling, proposal state, and acceptance callbacks.
- [x] Keep Series, Issues, and Final Review inside the review component. Preserve series evidence, candidate covers, issue cover preview, and local-versus-ComicVine Final Review.
- [x] Start narrow layouts on the review panel and allow navigation to the Current Comic and Activity panel.
- [x] Prevent the legacy selected-comic swipe handler from competing with workspace panel swipes.
- [x] Complete regression review, repository integrity checks, required CI, and post-merge verification in Application CI run #52418764830.

### Phase 5: Single-panel workflows
Migrate one workspace at a time:
1. **Bulk Edit, merged and verified in PR #475:** The existing `BulkMetadataEditor` is registered as `bulk-editor` through a typed adapter and rendered with the shared one-panel shell. Its backend metadata field contract, five internal tabs, selected checkboxes, checked-blank clearing confirmation, batch save, progress, per-file results, Activity notifications, and App callbacks remain unchanged.
2. **Rename, merged in PR #476:** The `rename-preview` display unit is registered and rendered through the shared one-panel shell. Rename settings state, preview/apply API orchestration, filename overrides, conflict validation, confirmation, Activity updates, selected-path synchronization, and archive path metadata updates remain in the existing App workflow. Post-merge Application CI run #2300 passed.
3. **Move, merged and verified in PR #477:** The `move-destinations` display uses the shared one-panel shell. `MoveDestinationsDisplay` owns presentation while the existing Move controller retains preview/apply orchestration, directory browsing, confirmation, Activity updates, path synchronization, and rollback. Folder selection refreshes the preview automatically, and the picker offers opt-in apply-to-all for selected comics with the same saved Series. Post-merge Application CI run #2305 passed all 12 jobs, including repository integrity and Docker smoke tests. No backend API or archive-operation changes.
4. **Edit, merged and verified in PR #478:** Register the existing cover/archive summary and `MetadataEditor` as `edit-metadata` in the shared one-panel shell. Keep the title-only header in the persistent shell header slot. Keep App-owned save requests, Tags actions, pending drafts, ComicVine proposal state, selected paths, cover refresh, and callbacks in App. Keep the five metadata tabs, page metadata, Official Series editing, cover replacement, and save/confirmation behavior inside the existing `MetadataEditor`. Use the actual panel container width for cover/editor and field-grid responsiveness, including narrow desktop split panes. Preserve mobile swipe-to-next-comic navigation inside the one-panel shell. No metadata API or archive-operation changes. Post-merge Application CI #2319 passed all 12 jobs.

Each is a one-panel workspace and must not render panel navigation.

### Mockup-led workspace rebuild follow-up

The user approved `mockups/site` as the visual/layout source of truth and the current production implementation as the source of truth for working behavior. Rebuild workspaces one at a time as complete registered components, then remove the retired presentation code and library entries after reference and workflow checks. Keep shared shell infrastructure and shared behavior that remains in use.

**Edit implementation completed:** Edit is one workspace panel. The comic identity and cover sit beside the metadata editor on wide containers; narrow containers adapt the layout without adding a second panel. The five metadata groups remain internal tabs. The stable `edit-metadata` registry ID maps to `EditWorkspaceDisplay`, which renders `EditMetadataFields`. The old `EditMetadataDisplay.tsx` wrapper and top-level `MetadataEditor.tsx` were removed in PR #481. App retains cross-workspace orchestration; the field editor retains the existing metadata API and archive-save behavior. PR #481 merged as `91bce90f1b4e26e94406f75ed5f3486097b2f297`; post-merge Application CI #2334 passed.

### Phase 6: Integration and cleanup
**Status, in progress 2026-12-28:** Phases 1 through 5 are merged. PR #479 began Phase 6, and post-merge Application CI #2322 passed all 12 jobs. The source audit confirms that Auto Run's embedded pre-run configuration remains active, so its modal/configuration layout and the shared panel primitives must be retained. It also confirms that Bulk Edit, Rename, and Move are rendered beneath `WorkspaceShell` by `WorkspaceRenderer`, making the old direct-child wrapper selectors for those three components inert. PR #480 removes only those no-op selectors. The Move component's inner `.workspace-move-panel` and `.workspace-move-content` styles remain in use and are retained.
- Remove superseded workspace-specific layout duplication only after each migrated workspace passes regression coverage.
- Consolidate panel styles and remove obsolete Auto Run modal-only layout rules where no longer used.
- Verify desktop split view, resized desktop, narrow tablet, phone, and constrained parent containers.
- Verify workspace switching, selection changes, operation locks, Activity Center, and return navigation.
- Update project decisions, roadmap, architecture records, and review findings in the same PR as each implementation phase.

## Test strategy and acceptance criteria

### Registry/configuration unit tests
- Unique workspace, panel, and component IDs.
- Valid component references and one/two panel limits.
- Stable panel/component ordering.
- No duplicate component placement in one workspace.
- One-panel configuration produces no panel navigation.

### Phase 6 shell regression additions
The existing shell suite is extended to explicitly verify that horizontal gestures originating in editable inputs and nested regions marked `data-workspace-no-swipe` do not change panels. It also verifies selected tab keyboard focusability, hidden panel `aria-hidden` and `inert` states, and reduced-motion transition behavior. These tests supplement the existing container-resize, mounted-state/scroll, keyboard, vertical-scroll, button, header, and single-panel coverage.

### Shell tests
- Wide two-panel layout renders both panels side by side.
- Narrow two-panel layout renders one whole panel at a time, never a vertical stack.
- Narrow panel navigation works with keyboard and touch.
- Swipe does not intercept vertical scroll, buttons, inputs, text selection, or nested scrollers.
- ResizeObserver switches modes based on the workspace container, including a narrow workspace inside a wide desktop viewport.
- Header remains persistent and outside swipe handling.
- Inactive panel remains mounted; component state and scroll position survive panel changes.
- Reduced-motion behavior and accessible selected/focus states are covered.

### Workflow regression tests
- Auto Run: Normal/Dry Run, job creation/recovery, sequential processing, per-comic stages/activity, save callbacks, retries, completion, wide/narrow shell composition, panel navigation, and navigation lock. No duplicate overall progress display.
- Identify: Series and Issue candidate selection, evidence, cover comparison, Final Review, explicit acceptance, cancellation, request races, and no archive write before acceptance/save.
- Bulk Edit: backend field eligibility, checked/unchecked behavior, checked blank clearing, confirmation, save results, and progress.
- Rename: saved format, backend example/preview, manual filename overrides, extension preservation, unsafe name and conflict handling, and apply.
- Move: per-comic destination selection, automatic preview refresh after directory selection, matching-series apply-to-all, mapped-path safety, changed destination revalidation, no overwrite, confirmation, rollback, and result updates.
- Edit: all five internal tabs, field contract, draft preservation, proposal selection, cover replacement, pages, tag operations, and backend comparison/save behavior.
- Cross-workspace: selected-file list remains the single source of selection; saved/moved/renamed paths and active comic remain synchronized.

### Build and CI
Run the production frontend TypeScript/Vite build, focused frontend tests, relevant Playwright tests, backend tests when API/domain code is touched, repository integrity checks, and the full required PR CI. Verify actual workflow job conclusions before reporting.

## Risks and controls

| Risk | Why it matters | Control |
|---|---|---|
| App state extraction breaks behavior | Identify, Rename, selection, and pending drafts are tightly coupled in App. | Extract one boundary at a time with typed props and regression tests. |
| Existing child components are treated as pure displays | Auto Run, Bulk Edit, and Move own real workflow state and API calls. | Keep workflow controllers intact; register them through explicit typed adapters without moving domain behavior into the shell. |
| Panel switch remounts content | Can lose draft values, logs, candidate selection, or scroll position. | Keep both panel trees mounted and hide the inactive one without unmounting. |
| Viewport breakpoint is reused | A desktop split view can contain a narrow workspace. | Use ResizeObserver on the workspace container. |
| Auto Run progress is duplicated | Activity Center already owns job-level progress. | Keep Auto Run Activity as per-comic events only. |
| Prototype implementation is copied directly | HTML strings and simulated actions cannot safely represent production workflows. | Registry maps IDs to real React components and typed adapters. |
| Move apply-to-all affects unrelated comics | A destination override must not leak across different saved Series values or unselected archives. | Apply only to currently selected rows with the same trimmed, whitespace-collapsed, case-insensitive saved Series identity; cover casing and whitespace variants in browser regression tests. |
| Layout persistence is overbuilt | No user-saved custom-layout requirement has been approved. | Use source-controlled definitions initially; treat persistent composition editing as a separate product decision. |

## Out of scope for this architecture phase

- Runtime UI changes.
- Backend API, database schema, or archive-operation changes.
- User-persisted custom layouts or a new workspace configuration database.
- Rewriting App.tsx in one pass.
- Changing existing menu ordering or menu action behavior.
- Changing identification, metadata, rename, move, or Auto Run domain rules.
- Merging unrelated work or modifying the mockup's simulated interactions beyond correcting its production guidance.

## Review checklist for implementation PRs

Every runtime PR must include:
1. Verified source trace and precise extraction boundary.
2. A focused implementation with no unrelated behavior changes.
3. Regression tests for the touched workflow and shell behavior.
4. Updated architecture/decision/roadmap records in the same PR.
5. Complete diff review for unintended deletions and duplicated state/API behavior.
6. Required CI and repository integrity checks.
7. Post-merge verification before dependent work begins.

**Edit state-lifetime regression correction, PR #478:** Pass the existing `pageNames` array reference directly from the Edit display adapter into `MetadataEditor`. Do not clone it during render: the editor uses the page-name input as an initialization dependency, and a fresh array on every parent render re-runs its initialization effect, clearing staged cover replacements during the paste workflow. The existing Replace Cover browser regression covers paste, browse, drag-and-drop, and cleanup; rerun it with the full browser suite before merge.


## Central production component catalog

The production workspace system uses one catalog at `frontend/src/workspaces/workspaceComponentCatalog.ts`. It registers the stable component IDs for Auto Run, Identify, Edit, Bulk Edit, Rename, and Move through the existing typed registration helper. The helper retains runtime context validation and duplicate-ID rejection. Workspace definitions choose component IDs and order them within stable panel IDs. The shell remains responsible for responsive presentation, panel navigation, mounted inactive panels, and scroll containment. The workflow owner supplies component props and retains all API, job, selection, persistence, and archive responsibilities.

Auto Run's mockup-defined panel IDs are `autorun-panel-current-identification` and `autorun-panel-activity`. The first panel contains `current-comic` followed by `identification-stages`; the second contains `activity`. The same two-panel shell renders in the pre-run, running, and completed states. Pre-run configuration is owned by the Current Comic display component rather than a separate legacy column layout. Overall job progress and percentage remain exclusively in Activity Center.


## Identify mockup-led rebuild, PR #484

The mockup's exact Identify panel IDs are `identify-panel-current-activity` and `identify-panel-review`. Panel one contains `identify-current-comic` and `identify-activity`; panel two contains `identify-three-stage-review`. Series, Issue, and Final Review remain internal to the review component and do not create extra workspace panel destinations.

The production catalog already registers these three stable display IDs. The prior production panel definitions used `identify-primary` and `identify-review`, which did not match the mockup. PR #484 corrects the panel identity and rebuilds the component presentation: Current Comic shows the actual local cover and available filename/metadata hints; Activity displays the live Identify event log; Series candidates remain cover-led; Issue choices include cover thumbnails and a selected-issue preview; Final Review compares the local archive cover with the selected ComicVine cover and presents an explicit acceptance action.

The acceptance action retains the existing workflow contract: it builds a pending metadata proposal for the Edit workspace. It does not write ComicInfo.xml or modify the archive. App remains the owner of ComicVine requests, rate-limit polling, request cancellation/session identity, candidate state, and proposal state. The Edit save workflow remains the only archive-write boundary for this proposal. The reference audit also removed obsolete Identify context-strip, collapsible-activity, progress, legacy comparison, and legacy candidate-list CSS. No backend or API changes are part of this presentation rebuild.


### Rename mockup-led rebuild

Rename remains a one-panel workspace and uses the exact mockup component ID `rename-preview`. The approved presentation is a workspace header with close action, a full-width collapsed Filename format control, an expandable format editor, editable per-file filename rows with validation states, and a compact ready/unchanged footer. Start and Refresh Preview remain in the shared workspace navigation.

The display component is presentation-only. App retains settings loading and persistence, example generation, preview requests, stale-request identity, filename override state, preview validation, confirmation, apply requests, Activity reporting, navigation locking, and selected path/page-name synchronization. The backend rename-preview and rename APIs, conflict checks, and archive rename operation remain unchanged. Manual filename edits must remain invalid until a refreshed preview validates them again.

The mockup is the source of truth for layout. Production workflows and API contracts are the source of truth for behavior. Remove only Rename-exclusive modal wrappers and styles after repository-wide reference checks; keep shared controls and shell infrastructure that remain in use.
