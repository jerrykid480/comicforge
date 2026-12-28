## Workspace-specific menus and unified headers

The shared menu library defines workspace-specific option sequences for Auto Run, Bulk Edit, Rename and Move. Start and Refresh Preview are stable library entries dispatched through the App action registry. Start invokes the existing workspace operation, including its validation and confirmation boundary. Refresh Preview calls the existing Rename or Move preview function. Embedded duplicate footer actions are removed where the contextual workspace menu now owns those actions. Auto Run, Bulk Edit and Rename panels open/update as file selection changes, so their workspace menus do not need redundant self-navigation entries. All six workspace headers use the agreed Workspace title and eyebrow labels. Backend APIs, persistence and archive operations are unchanged.

# Production Redesign Migration

**Current navigation correction:** The Edit workspace menu contains Identify, Tags, Save, Auto Run, Bulk Edit, Rename, and Move. Back is removed from Edit and retained in the nested Tags menu. Both main and Edit menus use measured responsive overflow.

**Status:** Owner-approved. Phases 1 through 6 are complete and merged. Phase 6 control audit and reusable Back navigation were completed in PR #443 (`53e36b23ec09005bd5280d33813d82cc559690c1`). Post-merge Application CI run #2119 passed all 12 jobs.  
**Design reference:** `mockups/site/index.html` and `mockups/menu-designer/`.  
**Production source of truth:** Current frontend, backend APIs/services, database ownership records, and verified tests.

## Purpose

Move the approved ComicForge visual redesign into the actual application while preserving the real capabilities, safety rules, data contracts, and operational behavior already implemented in production. The prototype is a visual and interaction reference only. Demo records, fake API responses, and simulated actions must never be copied into production.

This is a phased migration because the redesigned Home, Edit, Identify, action workspaces, Activity Center, and Settings all cross existing frontend and backend boundaries. Each phase must be independently testable and documented.

## Architecture ownership

### Frontend

Own presentation and interaction:
- Shared workspace execution control: `frontend/src/components/actions/StartButton.tsx` owns the consistent Start label, primary-button presentation, disabled/loading state, and protection against repeated clicks while its handler is pending. Auto Run, Bulk Edit, Rename, and Move provide their own handlers and validation. Rename and Move retain their operation-specific confirmation dialogs; Bulk Edit retains its blank-field clearing confirmation. The component does not own business logic, API calls, navigation, or persistence.
- Shared responsive navigation definitions, placement, More overflow, active/disabled states.
- Home/file-selection panel and responsive workspace layout.
- Metadata editor presentation, the five existing metadata groups, and local draft state.
- Identify stages, candidate presentation, review and explicit user confirmation.
- Auto Run, Bulk Edit, Rename, and Move workspaces.
- Activity Center and Settings presentation.
- API client calls, loading/error states, form validation feedback, and user confirmation dialogs.

Do not put archive parsing, metadata write rules, ComicVine matching, filename collision rules, filesystem mutation, or job scheduling in browser code.

### Backend

Continue to own domain operations and authoritative validation:
- Mapped-folder browsing, discovery, archive inspection and safe path resolution.
- ComicInfo metadata contract, comparison, serialization, save, cover replacement, tag clearing/deletion and repair.
- ComicVine provider requests, rate limiting, identification matching and metadata proposal generation.
- Auto Run job creation, execution, persistence, retry, progress and recovery.
- Rename preview/validation/apply and Move preview/apply/history.
- Settings validation/persistence and cache maintenance.

Reuse existing API routes and services. Add or change an API only when a specific redesigned interaction cannot be supported by the current contract.

### Persistence and database ownership

Use the existing storage boundaries:
- `/config/settings.sqlite3`: application preferences and durable application history, including confirmed ComicVine series and remembered Move destinations.
- `/config/jobs/jobs.sqlite3`: durable Auto Run jobs, items, results and events.
- `/config/cache/application.sqlite3`: disposable provider/cover cache only.
- `/config/cache/discovery.sqlite3`: short-lived browse and discovery snapshots.
- Browser IndexedDB: existing page-name inspection state.

Do not add a database or table merely to match a mockup screen. Persist new data only when the product requires it to survive reloads/restarts or be shared across clients. Activity Center's existing distinction remains: Auto Run history is durable; recent non-job operation notifications are session-level unless a separate persistence requirement is approved.

## Screen and integration map

| Redesigned area | Production integration | Migration rule |
|---|---|---|
| Header | Existing product identity, Activity Center and Settings controls | Keep the brand, centered Activity summary, and Settings header placement. Activity and Settings remain header controls, not workspace menu entries. |
| Home and file panel | `GET /api/files`, `GET /api/comics/discover-folder`, mapped inspection APIs | Replace demo file/folder browser data with existing mapped-folder APIs. Do not implement browser-local filesystem access or a fake OS picker. Preserve paging, recursive discovery, selection and inspection limits. On small screens, present the existing file-selection panel as a left-edge overlay drawer with a visible pull handle; desktop keeps the side-by-side layout. |
| Edit | `MetadataEditor`, metadata field contract, comparison and save APIs | Place the embedded cover preview beside a dedicated metadata-editor section on desktop, stacking them on mobile. Remove the duplicate six-field summary panel and keep series, issue, publisher, and year out of the Edit workspace header. Preserve Issue, Credits, Story & Content, Notes & Sources, and Technical & Pages, including existing fields and save semantics. |
| Identify | Existing three-stage ComicVine workflow and provider APIs | Preserve Series, Issues and Review stages. Candidate search is not an archive write. Only explicit confirmation creates a proposal; metadata is written through the existing save workflow. |
| Auto Run | Existing modal, jobs API, sequential worker and durable job store | Preserve Normal Run/Dry Run, confirmation, progress, outcomes, retry and recovery. Do not create a second job engine. |
| Bulk Edit | Existing bulk editor and metadata save API | Preserve production field eligibility, blank-clearing confirmation, per-file results and safety limits. |
| Rename | Existing settings, example, preview and apply APIs | Keep backend filename generation and collision validation authoritative. Preserve per-file overrides and saved settings. |
| Move | Existing preview/apply APIs, Move workspace and destination history | Keep safe mapped-path validation and per-file destination decisions in backend. Preserve the approved current Move interaction and design. |
| Activity Center | Existing jobs list/events/retry APIs and Activity context | Auto Run history remains server-backed. Other recent operation notices remain session-scoped unless explicitly approved otherwise. |
| Settings | Existing settings API, SQLite settings store and cache API | Every displayed setting/action must load from or save through the existing API. Cache actions use cache endpoints, not local demo counters. |

## Approved navigation contract

- One shared Main option order: Home, Edit, Auto Run, Bulk Edit, Rename, Move.
- Desktop shows up to five options; mobile shows up to three. Remaining options appear under More.
- More is a generated overflow control, not an application mode. It displays both the icon and the text **More**.
- More preserves original order and indicates when the active destination is in overflow.
- Desktop and mobile render the same active context menu (Main, Edit, or Edit Tags) from the same option definitions and action IDs; only placement and responsive capacity differ.
- Edit context: Home, Identify, Tags, Save.
- Edit Tags context: Back, Reject Changes, Clear All Tags, Delete XML.
- Activity Center and Settings remain header controls.
- There is no Actions menu mode, Actions button, file-toolbar Actions dropdown, or separate Start button.
- The file list remains the single source of selected comics. Direct multi-file tools use row highlighting; Select All and Clear are shown only while a multi-file tool is active.
- On mobile, selecting a multi-file tool enters selection mode. Tapping the active tool option again launches it once the selection is valid.
- Do not create a second selected-comics list inside action workspaces. Operation-specific Rename/Move preview rows are retained.

## Verified production API mapping

The following routes were verified in the current backend source. These are the existing integration points to reuse unless a later screen audit proves a contract gap.

| UI operation | Existing API contract |
|---|---|
| Browse mapped folders/files | `GET /api/files` |
| Discover comic files in a folder | `GET /api/comics/discover-folder` |
| Inspect selected mapped archives | `POST /api/comics/inspect-mapped` |
| Inspect a folder | `POST /api/comics/inspect-folder` |
| Load metadata field groups | `GET /api/comics/metadata-fields` |
| Compare proposed metadata | `POST /api/comics/metadata-comparison` |
| Save ComicInfo metadata | `POST /api/comics/save-metadata` |
| Save metadata with cover replacement | `POST /api/comics/save-metadata-with-cover` |
| Clear/delete ComicInfo tags | `POST /api/comics/delete-tags` |
| Repair legacy metadata | `POST /api/comics/repair-metadata` |
| ComicVine status and identification | `GET /api/providers/comicvine/status`, `POST /api/providers/comicvine/search`, `POST /api/providers/comicvine/issues`, `POST /api/providers/comicvine/cross-volume`, `POST /api/providers/comicvine/issue-metadata` |
| Create/list/recover Auto Run jobs | `POST /api/jobs`, `GET /api/jobs`, `GET /api/jobs/latest-finished`, `GET /api/jobs/{job_id}`, `GET /api/jobs/{job_id}/updates`, `GET /api/jobs/{job_id}/events` |
| Retry a failed Auto Run item | `POST /api/jobs/{job_id}/items/{item_id}/retry` |
| Rename example, preview and apply | `POST /api/comics/rename-example`, `POST /api/comics/rename-preview`, `POST /api/comics/rename` |
| Move preview and apply | `POST /api/comics/move-preview`, `POST /api/comics/move` |
| Read/write application settings | `GET /api/settings`, `PUT /api/settings` |
| Read/clean/clear provider cache | `GET /api/cache`, `POST /api/cache/cleanup`, `DELETE /api/cache`, `DELETE /api/cache/{category}` |

The UI may compose these operations, but it must not reproduce backend validation, filename collision checks, mapped-path safety, provider rate limiting, metadata comparison or job lifecycle logic in the browser.

## Current production presentation gaps identified

The production application already has the domain operations, but some redesigned workspace layouts are not yet reflected in the component presentation:
- Auto Run is currently hosted by `AutoRunModal.tsx`; the approved redesign presents it as a workspace with the existing run modes, options, sequential progress, stage/activity detail, completion counts and retry behavior.
- Bulk Edit is currently hosted by `BulkMetadataEditor.tsx`; the approved redesign presents the five metadata groups and production field controls as a workspace, retaining blank-clearing confirmation and per-file results.
- Rename is rendered from `App.tsx` and already has a workspace-style presentation, but it must be checked against the approved compact settings, editable per-file preview, validation and result layout.
- Move uses `MoveWorkspace.tsx`; preserve its existing safe preview/apply behavior while aligning its presentation to the approved design. The owner has explicitly said not to redesign the current Move interaction without a new request.
- Identify already has Series, Issues and Review stages in `App.tsx`; migration is visual parity and verified API binding, not a new identification engine.

These are frontend presentation changes. Existing backend services and persistence remain in place unless a verified integration gap requires a narrowly scoped backend change.

## Phased delivery

### Phase 1: Navigation and application shell, complete in merged PR #433
- [x] One production menu option library with stable IDs, labels, icons and action IDs.
- [x] Runtime action registry binds every visible option to an existing handler.
- [x] Shared desktop/mobile option order, active context menus and responsive More behavior.
- [x] Remove obsolete Actions mode and duplicate toolbar controls.
- [x] Preserve Home, Edit, Tags, file selection and workspace navigation locks.
- [x] E2E tests cover visible/overflow options, active state, mobile selection and desktop/mobile parity.

### Phase 2: Home, file panel and Edit, complete in merged PRs #434, #435 and #436

The Home selection rows, empty state, responsive selection panel, summary-first Edit workspace and five-tab metadata editor are now on `main`. Production uses the existing mapped-folder and inspection APIs, backend-defined metadata groups and fields, and existing save/draft/cover/page/Official Series workflows. No mockup file-selection data or simulated metadata operations were migrated.

- [x] Match the approved responsive shell, file panel, empty state, selection states and editor layout.
- [x] Connect every file/folder interaction to the existing mapped-folder APIs.
- [x] Match the five metadata groups and all production field controls.
- [x] Verify save, reject, cover replacement, page metadata, Official Series and pending-draft behavior.

### Phase 3: Identify
- [x] Keep the existing Series, Issues and Review stages and candidate layouts in the main Edit workspace.
- [x] Bind search, issue selection, review, comparison and Use this match to existing provider APIs.
- [x] Verify provider rate limits, history rules, error states and no-write-before-confirmation behavior.

### Phase 4: Multi-file workspaces

The shared mobile/desktop workspace migration is complete. Mobile opens the detail pane after the user selects files, and Home returns to the single file-selection list. Duplicate mobile-only tool overlays are removed. Embedded Auto Run and Bulk Edit expose workspace regions rather than modal dialogs. Existing backend APIs, job state, metadata save, rename validation, Move preview/apply and folder browsing remain unchanged.

The detailed parity follow-up aligns all four multi-file tools with the approved design while retaining production behavior:
- Bulk Edit uses five backend-defined tabs, displays one group at a time, and preserves selected fields and entered values across tabs. The backend metadata contract remains authoritative for tab titles, fields, controls and options; save payloads and blank-clearing confirmation are unchanged.
- Auto Run uses the mockup's Run configuration and Identification activity panels. The redundant pre-run selected-files list is removed because the main file panel remains the single selection source. Selected count, run mode, cleanup preference, sequential progress, stage/activity details, completion counts and failed-item retry remain available. Full per-comic outcomes remain in Activity Center.
- Rename filename settings expand inline in the Rename workspace, with the existing settings API persistence, filename tokens, padding controls, live backend example, preview, validation and per-file overrides retained.
- Move intentionally keeps the previously approved current interaction, including destination browsing, per-file overrides, preview and safe apply.
- [x] Render Auto Run and Bulk Edit in the shared inline workspace on desktop and mobile, retaining production job and save behavior.
- [x] Match Bulk Edit's five-tab group navigation and preserve selections/values across tabs.
- [x] Match Auto Run's configuration/activity layout without duplicating the selected-comics list, retaining progress, completion and retry behavior.
- [x] Keep Rename settings inline and preserve saved preferences, preview editing, validation and apply behavior.
- [x] Preserve the approved Move interaction and its safe folder-selection/apply behavior.
- [x] Verify the same file selection drives each workflow without duplicate selected-comics lists.

### Phase 5: Activity Center and Settings

The production Activity Center already follows the approved layout: a compact header summary, active operations with progress, server-backed Auto Run history with expandable per-comic outcomes and filters, and session-only recent results with dismiss/clear controls. The follow-up adds failed-item retry directly to expanded Auto Run history. It uses the existing `POST /api/jobs/{job_id}/items/{item_id}/retry` operation, preserving the backend's fresh-inspection/current-metadata baseline safeguard. Auto Run history remains server-backed; recent notifications remain session-only.

Settings retains the three approved sections and their real production contracts:
- Cache statistics, category clearing, cleanup and clear-all use the existing cache APIs.
- File renaming format, issue padding, volume padding and token insertion use the application settings API and the backend filename example.
- Inspection settings retain ComicVine Official Series destination and Auto Migration controls, backed by persisted settings.
- [x] Match the compact header summary and expanded Activity Center presentation.
- [x] Bind active progress and Auto Run history to the server job API; keep recent-result dismissal and clearing session-scoped.
- [x] Add safe retry for failed Auto Run items from expanded history using the existing retry endpoint.
- [x] Match Settings sections and connect controls to the existing settings/cache APIs.
- [x] Verify Auto Migration and file-renaming preferences persist across page reloads.

Merged in PR #441 (`c471c378444aa0220aa9bd704ceaf4907e0560eb`). Post-merge Application CI run #2111 passed all 12 jobs. No new backend endpoint, database table or persistence contract was introduced.

### Phase 6: Final parity and cleanup

The control-by-control review is recorded in [REDESIGN_CONTROL_AUDIT.md](./REDESIGN_CONTROL_AUDIT.md). The approved prototype interactions map to existing production frontend handlers and backend APIs. File browsing, ComicVine candidate data, metadata edits, batch operations, activity records and settings are not simulated in production. The prototype remains explicitly demo-only under `mockups/site/`; its legacy Actions context is historical mockup code, not a production navigation path.

- [x] Audit every interactive control in the prototype against a production handler/API and record intentional demo-only differences.
- [x] Remove obsolete production UI paths only after replacement parity is tested. The retired Actions mode, duplicate toolbars, mobile-only batch overlays and obsolete Save controls are absent from the production navigation/workspaces.
- [x] Keep the prototype explicitly marked as demo-only. Do not archive it until the owner accepts production parity.
- [x] Review Architecture, Data Model, Decisions, Project Status and Roadmap. No API or database schema changes were needed for Phases 1 through 5; the control audit and status records are updated in this documentation PR.
- [x] Verify the production baseline: PR #441 post-merge Application CI run #2111 passed all 12 jobs, including repository integrity, backend/frontend tests, production build, Docker and Compose validation.
- [x] Verify the CI gate correction in PR #442: post-merge Application CI run #2117 passed all 12 jobs on merge commit `f11e6b4b4087a60585cf31a4f34651375c81c44b`.
- [x] Fix the docs-only CI gate so all six required branch-protection contexts complete successfully while backend/frontend test matrices and Docker image builds remain skipped; lightweight branding and Compose checks still run.
- [x] Implement the approved reusable prior-context Back behavior. `createMenuContextHistory` records prior menu contexts, supports non-history replacement, and pops to the previous context with a Main fallback. Both the menu Back action and mobile browser Back use the same handler; reject/clear/delete tag actions return through that handler. Unit and Playwright regressions cover the shared behavior.

Completed in merged PR #443 (`53e36b23ec09005bd5280d33813d82cc559690c1`). Post-merge Application CI run #2119 passed all 12 jobs. Existing production APIs and database schemas remain unchanged.

## Dynamic Main menu capacity

The production Main menu uses the canonical option library on desktop and mobile. The renderer measures the actual navigation content width and each rendered option, includes the More control in the fit calculation when overflow exists, and displays the largest ordered prefix that fits. Desktop uses measured button widths and inter-button gaps; mobile uses equal-width grid tracks sized to the widest visible label. ResizeObserver recalculates capacity when the navigation area or rendered controls change. There is no fixed 5/3 visible-option cap. Edit and Edit Tags retain their existing contextual controls and behavior. No backend API, database, or archive-operation changes are required.

## Completion criteria

The redesign is not considered migrated merely because screens look similar. Every visible control must have a verified production action, correct disabled/confirmation behavior, backend validation where domain safety requires it, and regression coverage. No demo data or simulated success path may remain in the production application.


## PR #433 browser-test integration corrections

The first production navigation CI run exposed two integration details. The Edit context menu is now the single location for Home, Identify, Tags and Save, so the legacy duplicate Edit action toolbar is removed while the metadata editor's existing action portal remains. Responsive E2E helpers now follow the actual menu contract: mobile users explicitly enter Edit after inspecting a file, and desktop tests open overflow through More (returning to Main first when necessary) to launch Move. These changes keep tests aligned with the approved interaction rather than bypassing the responsive menu.


## Legacy toolbar cleanup

The old desktop-only Edit action toolbar has been removed from both the rendered component tree and its stylesheet. Edit actions are supplied only by the shared contextual navigation library. The metadata editor's action portal mount remains as an integration target for the editor's existing save/clear workflow, not as a second navigation toolbar. Browser coverage asserts that the legacy toolbar and any buttons in the former detail-action slot are absent.


The metadata editor no longer renders its own Save button in the footer. The footer retains only the unsaved-change status. Saving is initiated through the canonical Edit menu's Save option, which uses the existing saveRequest integration and the same metadata save implementation/API. This removes the duplicate action without changing save semantics or archive handling.


Final Edit chrome cleanup: the empty detail-header action mount and its legacy layout rules are removed entirely. The metadata editor's own duplicate Save control and old editor action toolbar styles are retired. The editor header remains a content title, and its footer now shows only the unsaved-change count/status on desktop and mobile. The only Save command is the shared Edit navigation option.

The follow-up stylesheet audit also removes the obsolete mobile Save dock, editor action groups, tags action bar, and layout rules for those retired controls. The remaining metadata footer is a passive status line, not a fixed toolbar or action area.

The obsolete Advanced Actions dropdown stylesheet and its responsive rules are also removed. Regression coverage now asserts that neither the old dropdown nor the old toolbar containers are present in the rendered navigation.


## Latest frontend CI correction

The failed browser run exposed outdated test setup assumptions after the shared contextual navigation replaced the legacy toolbar. The browser helper now enters the Edit context on both desktop and mobile after inspecting files, and can open multiple comics in one picker operation when a workflow needs them. Navigation-lock assertions now inspect the active contextual menu and the responsive More control rather than expecting hidden main-menu options to remain in the Edit context. Multi-file overflow tests explicitly inspect both comics before asserting selection behavior. No application behavior or assertions about backend requests were weakened.


The latest browser run confirmed that `openComic()` already enters the Edit context on mobile. Two mobile tests then attempted to click an Edit entry that correctly no longer exists in that context. Their setup now asserts the visible Identify control and tests the active Edit menu directly. The assertions for Home availability, Tags navigation, and save-time navigation locking remain intact.


The live-browser metadata-save integration test still targeted the retired `.desktop-edit-action-menu-top` toolbar. It now clicks Save from `.desktop-workspace-nav`, the canonical Edit navigation rendered by the shared menu system. The test continues to verify the actual API-backed archive metadata write and resulting ComicInfo.xml content.


## Phase 2 implementation audit, 2026-12-27

The initial Home/Edit audit confirms that the production file panel already uses the mapped-folder picker and inspection APIs, keeps one selected-comics list, and preserves the five backend-defined metadata groups. The production metadata editor also retains its existing save, reject, cover replacement, page metadata, Official Series, and pending-draft integrations. Do not replace these working production flows with the mockup's simulated picker or demo state.

PR #434 aligned the initial empty workspace with the mockup's "Choose comics to edit" guidance and made the selection-panel heading follow the active workspace on both viewport sizes. PR #435 added inspection-derived cover and metadata context to file rows. PR #436 completed the summary-first Edit workspace and five-tab metadata editor. The phase is complete; see the Phase 2 summary above.


## Phase 2 file-list presentation parity

The production selection list now follows the prototype's comic-row information hierarchy: each inspected archive displays a lazily loaded cover preview from the existing `/api/comics/cover-preview` endpoint, the archive filename, and available Series, issue number, and year values from its existing inspection result. Rows without an available cover retain the archive icon fallback, and rows without metadata omit the secondary line.

The change was presentation-only. It reused the existing inspection result and cover-preview route, preserved the single selected-comics list and all selection semantics, and introduced no backend route, database, archive, or persistence changes. Browser regression coverage verified the metadata line and lazy cover request. PR #436 subsequently completed the remaining Edit layout parity.


## Phase 2 summary-first Edit layout

The Edit workspace now follows the prototype's hierarchy: a comic summary row places the embedded cover and archive details beside six read-only facts (Series, Issue, Year, Publisher, Writer, and Pages), followed by the full-width five-section metadata editor. The workspace heading uses the comic's Series and issue number when available, with the archive filename as its fallback. Mobile keeps the cover and archive details compact, then stacks the fact grid and editor vertically.

The metadata tabs follow the approved presentation order: Issue, Credits, Story & Content, Notes & Sources, Technical & Pages. The backend metadata contract still owns field definitions, group membership, enumerations, and validation; the frontend only orders the existing groups for presentation. Save, draft, proposal, page, and cover replacement workflows remain unchanged. Playwright coverage checks desktop and mobile stacking, summary facts, and tab order. The live metadata-save integration test locates the redesigned workspace heading without depending on the previous filename-only heading, while retaining its real API and archive persistence assertions.


## Phase 3 Identify workspace presentation

Completed in merged PR #437 (commit `8e0a8ceea29a1a4f02cfddad342f0fef024fd82b`). Identify renders inside the main Edit workspace panel instead of a blocking modal. The selected-comics file panel remains visible on desktop; mobile shows the same Identify workspace in the detail pane with the existing responsive navigation. The existing Series, Issues and Review stages, provider APIs, rate-limit handling, activity log, explicit proposal confirmation and save-only archive-write boundary are preserved. Desktop and mobile Playwright regressions pass.

The existing three stages remain intact: Series candidates with cover/list presentation and evidence, Issues with verified issue records and a selected-cover preview, and Review with local/provider cover comparison. Search, filtering, provider rate-limit waits, activity logs, candidate selection, and the explicit Use this match action continue to use the existing ComicVine API client and backend routes. Use this match still creates a metadata proposal only; no archive write occurs until the existing metadata save workflow is invoked. No backend, database, archive, or persistence changes are included. Browser coverage verifies inline rendering, desktop/mobile navigation, close behavior, and the existing identification proposal flows.


## Mobile drawer discoverability and Edit-first navigation

The mobile file-selection drawer starts closed. A persistent left-edge handle remains visible while the drawer is open or closed, changes its accessible label and chevron direction with state, and closes the drawer directly. The workspace accepts a rightward swipe beginning at the left screen edge to open the drawer and a leftward swipe to close it. A short two-pulse handle nudge introduces the affordance on first load; reduced-motion preferences suppress the animation. Workspace navigation initially renders the Edit workspace action menu on desktop and mobile. Home is removed from the main workspace menu, and Back returns from Edit actions to the main tool menu. Desktop continues to render file selection beside the workspace without a drawer or handle. The change is frontend presentation and navigation only, preserving existing file selection, API, metadata, and archive behavior.


### PR #449 browser-test alignment

After selecting comics from the mobile file drawer, the drawer closes so the Edit workspace is immediately usable. The edge handle remains available to reopen it. Tests that verify the initial drawer state do not open comics first, swipe assertions target the single persistent handle rather than ambiguous accessible names, and the desktop overflow regression constrains the measured navigation width before checking More. Back remains visible in both Edit and nested Tags contexts.


### Edit-first navigation follow-up

The initial menu-context history is Edit, matching the initial rendered workspace. The Edit action menu uses the shared Back option to return to the main tool menu, the Tags submenu returns to Edit, and Back from an active Identify workspace closes Identify and restores Edit. The drawer backdrop and persistent edge handle remain separate accessible controls so automated and assistive interaction can identify each unambiguously.


### CI follow-up: contextual Edit state and desktop overflow selector

The Edit context is represented by its contextual Back, Identify, Tags and Save controls. Returning from Identify is verified by the restored Edit controls, rather than expecting a separate Edit button inside that context. When the main tool menu is shown, its Edit button is an entry action and is not marked active. Desktop responsive-overflow coverage uses the accessible `Desktop workspace` navigation landmark, avoiding the hidden measurement element that shares its styling class.


### Live metadata-save integration under Edit-first navigation

The full-stack metadata-save browser test no longer clicks a separate Edit entry after opening a comic. Opening a comic lands directly in the Edit workspace, where metadata fields are already available and Save is provided by the contextual workspace navigation. The integration test verifies the contextual Back and Identify controls, edits the Series field, invokes the shared Save action, and confirms the resulting ComicInfo.xml metadata through the live API.


### Edit navigation and Tags selection rules

The Edit action remains enabled in each workspace menu unless the shared navigation lock is active. Returning to Edit activates the only selected comic when exactly one is selected. With no selection or multiple selected comics, it activates the first file in displayed list order. The selection is cleared after navigation. If the list is empty, Edit returns to its initial empty state with no active comic. The Tags action remains visible but disabled until the active comic has a successful inspection, and the first-result fallback is not treated as an explicit selection. Browser regressions cover the Tags guard and the one, zero, multiple, and empty-list Edit navigation cases. This is a frontend navigation change only; nested Tags actions and existing metadata/archive workflows are unchanged.


### Explicit More boundary in workspace menu definitions

The canonical menu library supports a structural More marker within ordered workspace menu definitions. Auto Run and Bulk Edit keep Start and Edit as primary controls; Rename and Move keep Start, Refresh Preview and Edit as primary controls. Options after the marker are always placed in More, while primary controls can still move into More when measured width is insufficient. The marker is a placement boundary, not a visible option or action. Menus without a marker retain their existing measured-width behavior. Unit and desktop browser tests cover both modes. No backend, API, database or archive behavior changes.


### File selection status label visibility

Auto Run status labels displayed beside files in the shared selection list must remain fully readable. The file-list badge does not impose a fixed maximum width or clip text with ellipses. This preserves the full status label, including Unchanged, while the filename remains the flexible part of the row. Browser regression coverage asserts the status text and non-clipping styles.
