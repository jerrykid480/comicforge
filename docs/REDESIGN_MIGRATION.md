# Production Redesign Migration

**Status:** Owner-approved, in progress.  
**Design reference:** `mockups/site/index.html` and `mockups/menu-designer/`.  
**Production source of truth:** Current frontend, backend APIs/services, database ownership records, and verified tests.

## Purpose

Move the approved ComicForge visual redesign into the actual application while preserving the real capabilities, safety rules, data contracts, and operational behavior already implemented in production. The prototype is a visual and interaction reference only. Demo records, fake API responses, and simulated actions must never be copied into production.

This is a phased migration because the redesigned Home, Edit, Identify, action workspaces, Activity Center, and Settings all cross existing frontend and backend boundaries. Each phase must be independently testable and documented.

## Architecture ownership

### Frontend

Own presentation and interaction:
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
| Home and file panel | `GET /api/files`, `GET /api/comics/discover-folder`, mapped inspection APIs | Replace demo file/folder browser data with existing mapped-folder APIs. Do not implement browser-local filesystem access or a fake OS picker. Preserve paging, recursive discovery, selection and inspection limits. |
| Edit | `MetadataEditor`, metadata field contract, comparison and save APIs | Preserve Issue, Credits, Story & Content, Notes & Sources, and Technical & Pages, including existing fields and save semantics. |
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

## Phased delivery

### Phase 1: Navigation and application shell
- [ ] One production menu option library with stable IDs, labels, icons and action IDs.
- [ ] Runtime action registry binds every visible option to an existing handler.
- [ ] Shared desktop/mobile option order, active context menus and responsive More behavior.
- [ ] Remove obsolete Actions mode and duplicate toolbar controls.
- [ ] Preserve Home, Edit, Tags, file selection and workspace navigation locks.
- [ ] E2E tests cover visible/overflow options, active state, mobile selection and desktop/mobile parity.

### Phase 2: Home, file panel and Edit
- [ ] Match the approved responsive shell, file panel, empty state, selection states and editor layout.
- [ ] Connect every file/folder interaction to the existing mapped-folder APIs.
- [ ] Match the five metadata groups and all production field controls.
- [ ] Verify save, reject, cover replacement, page metadata, Official Series and pending-draft behavior.

### Phase 3: Identify
- [ ] Match all three redesigned stages and candidate layouts.
- [ ] Bind search, issue selection, review, comparison and Use this match to existing provider APIs.
- [ ] Verify provider rate limits, history rules, error states and no-write-before-confirmation behavior.

### Phase 4: Multi-file workspaces
- [ ] Auto Run visual parity and existing job lifecycle.
- [ ] Bulk Edit parity and backend-authoritative metadata writes.
- [ ] Rename parity, saved preferences, preview, validation and apply.
- [ ] Move parity, preview, folder selection, per-file overrides and safe apply.
- [ ] Verify the same file selection drives each workflow without duplicate lists.

### Phase 5: Activity Center and Settings
- [ ] Match the compact header summary and expanded Activity Center presentation.
- [ ] Bind progress, history, retry and dismissal to the existing persistence model.
- [ ] Match Settings sections and connect every control to settings/cache APIs.
- [ ] Verify persistence across reload/restart where the backend contract requires it.

### Phase 6: Final parity and cleanup
- [ ] Audit every interactive control in the prototype against a production handler/API.
- [ ] Remove obsolete production UI paths only after replacement parity is tested.
- [ ] Keep the prototype explicitly marked as demo-only or archive it after the owner accepts production parity.
- [ ] Update Architecture, Data Model, Decisions, Project Status and Roadmap records for any actual API/schema changes.
- [ ] Verify CI, repository integrity, Docker/Compose validation and production build before declaring completion.

## Completion criteria

The redesign is not considered migrated merely because screens look similar. Every visible control must have a verified production action, correct disabled/confirmation behavior, backend validation where domain safety requires it, and regression coverage. No demo data or simulated success path may remain in the production application.
