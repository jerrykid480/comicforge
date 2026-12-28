# ComicForge workspace layout mockup

This directory contains an interactive, browser-only concept for the shared responsive workspace structure. Open [index.html](./index.html) directly in a browser.

## Purpose and status

The mockup demonstrates the agreed structural direction for the application workspaces. It is a design reference for future production planning, not a production implementation and not a complete inventory of every real workspace control or data field.

The mockup is intentionally small and focused on the shared layout behavior. It uses fictional sample data and local interactions only. It does not call ComicForge APIs, read or write comic archives, move or rename files, update metadata, or change application behavior.

## Agreed workspace structure

Every workspace has one persistent header followed by a content area.

- **Header:** Each workspace has a header containing its workspace title, a concise description or eyebrow label where appropriate, and its relevant header actions/context. The header remains visible while the content area changes or scrolls.
- **One-panel workspace:** The workspace declares one content panel. That panel fills the available content area below the header. There is no panel switcher because there is nothing to switch between.
- **Two-panel workspace:** The workspace declares two independent content panels.
  - On a sufficiently wide workspace, both panels are visible together below the header.
  - On a narrow workspace, only one panel is visible at a time.
  - The narrow presentation provides tabs identifying the panels and supports horizontal swipe navigation. Previous/next controls in the mockup are additional demonstration/accessibility controls, not a requirement to add prominent navigation buttons to the production design.
- **Shared behavior:** The same workspace structure and panel content are used at every width. Responsive behavior belongs to a shared workspace shell/layout system, not separate desktop and mobile workspace implementations.

The number of panels is a workspace-level decision. Do not create extra panels just to make the layout uniform. A workspace should use one panel when its content belongs together and benefits from the full available area. Use two when the content has a meaningful separation and both areas are useful side by side on wide screens.

## Responsive behavior and sizing

- Determine the layout from the actual width available to the workspace, not only the device viewport width. A workspace can be narrow inside a desktop split view or side panel.
- The header stays in the shared header position and does not become a swipeable panel.
- The content area uses the full remaining space below the header.
- At wide widths, a two-panel workspace displays both panels together. Their relative widths may be configured where content needs justify it, but both belong to the same shared layout model.
- At narrow widths, a two-panel workspace displays one panel at a time with a clear indication of the active panel and the available alternate panel.
- Swiping left/right and selecting a workspace panel tab change the active panel as one complete unit. All controls, cards, lists, and other content assigned to a panel stay together on that panel screen. The user must also be able to navigate without a touch gesture, such as by selecting the panel tab or using keyboard-accessible controls.
- Internal navigation inside a panel, such as Identify’s three stages or Edit’s five metadata groups, changes only that panel’s content. It must never create additional workspace swipe destinations.
- Switching panels must preserve panel state and user-entered values. Do not destroy and recreate panel content simply because the user changed tabs.
- Each panel manages its own internal scrolling when its content exceeds the available height. The overall workspace should not become a stack of independently scrolling page regions.
- The header and any truly persistent workspace-level controls remain available when switching panels.
- Avoid duplicate controls or status information. In particular, Auto Run's overall job progress belongs in Activity Center. Do not add a second progress bar or duplicate job-level percentage inside the Auto Run workspace.

The mockup determines wide/narrow presentation from the workspace container width. The exact production breakpoint, panel proportions, transition animation, and final tab styling remain implementation/design details to verify against the real application shell and available workspace dimensions. In the mockup, swipe gestures are recognized only when they begin and end within the same workspace panel, and vertical scrolling takes precedence over horizontal panel switching. The prototype's preview widths and threshold are illustrative, not approved production constants.

## Stable identity and configuration

Use separate stable IDs for the shared header, each panel slot, and each reusable display component. A panel ID identifies a placement slot; a component ID identifies the actual display unit placed inside it. IDs are identifiers, not display labels. Display labels may be revised without changing the identity of the underlying element.

The mockup demonstrates these IDs:

| Workspace | Panel 1 | Panel 2 |
|---|---|---|
| Auto Run | `current-comic`, `identification-stages` | `activity` |
| Identify | `identify-current-comic`, `identify-activity` | `identify-three-stage-review` |
| Edit | `edit-metadata` | None, one panel with five internal metadata-group tabs |
| Bulk Edit | `bulk-editor` | None, one continuous editor panel |
| Rename | `rename-preview` | None, one panel fills the content area |
| Move | `move-destinations` | None, one panel fills the content area |

These are the registered component IDs in the mockup library. They are stable within the prototype but are not automatically final production IDs. Before production implementation, inspect the actual workspace contents and confirm the production registry contract. Avoid encoding display order or a particular screen size into an ID.

The shared shell should receive a workspace definition that identifies its header and one or two panels. Each panel definition should provide its stable panel ID, display name, and ordered component IDs. The component library resolves those IDs to display content and behavior. Workspace-specific components own their content and behavior; the shared shell owns layout, responsive switching, panel navigation, and state-preserving presentation.

## Workspace component library and configuration

The mockup separates reusable display-unit identity from workspace placement. A workspace contains one or two **panels**, and each panel contains an ordered list of one or more **components**.

- **Component library:** A registry keyed by stable component IDs. Each entry owns one display unit's name and content. The registry is assembled from the original display definitions without duplicating their HTML.
- **Workspace configuration:** Each workspace has an ordered list of panel definitions. Each panel has its own stable panel ID, display name, and ordered list of component IDs. This lets multiple independent components appear together inside one panel.
- **Identity:** Component IDs are permanent identifiers, not display labels, panel numbers, or responsive-layout names. Panel IDs identify panel slots separately. Moving a component or changing its order does not change either identity.
- **Reuse:** A library component may be referenced by multiple workspaces, but only once in any one workspace. Component-specific interactions are routed by component ID.
- **Composition editor:** The inspector shows each panel and its component list. It supports reordering panels, reordering components within a panel, moving a component to the other panel, removing a component, creating a second panel, and adding a library component to a chosen panel. The shared shell supports one or two panels. A component remains in the library when removed from a workspace.
- **Separation of concerns:** Component definitions own display content. Workspace configuration owns panel membership and ordering. The shared shell owns responsive panel presentation and navigation.
- **Persistence boundary:** The standalone mockup keeps composition edits in browser-session memory only. Initial production implementation uses validated, source-controlled TypeScript workspace definitions, separate from the component registry. It does not add user-persisted layouts or a workspace configuration database without a separate approved product requirement. Validate IDs and panel limits before rendering.

### Registered display units

| Component ID | Display name | Initial workspace and panel |
|---|---|---|
| `current-comic` | Current Comic | Auto Run, Panel 1 |
| `identification-stages` | Identification Stages | Auto Run, Panel 1 |
| `activity` | Activity | Auto Run, Panel 2 |
| `identify-current-comic` | Current Comic | Identify, Panel 1 |
| `identify-activity` | Activity | Identify, Panel 1 |
| `identify-three-stage-review` | Identification Review | Identify, Panel 2 |
| `edit-metadata` | Comic Metadata | Edit, Panel 1 |
| `bulk-editor` | Bulk Metadata Editor | Bulk Edit, Panel 1 |
| `rename-preview` | Rename Preview | Rename, Panel 1 |
| `move-destinations` | Move Destinations | Move, Panel 1 |

### Initial workspace configurations

| Workspace | Panel 1 components | Panel 2 components |
|---|---|---|
| Auto Run | `current-comic`, `identification-stages` | `activity` |
| Identify | `identify-current-comic`, `identify-activity` | `identify-three-stage-review` |
| Edit | `edit-metadata` | None |
| Bulk Edit | `bulk-editor` | None |
| Rename | `rename-preview` | None |
| Move | `move-destinations` | None |

The Auto Run first panel contains two independently registered components, Current Comic and Identification Stages. Identify's first panel likewise contains Current Comic and Activity as separate components. Identify's Series, Issue, and Final Review stages remain internal to its Identification Review component. Edit and Bulk Edit metadata tabs remain internal to their respective single components.

## Workspace-specific content decisions captured so far

### Auto Run

- The header identifies the Auto Run Workspace and retains its relevant workspace actions/context.
- Auto Run has exactly two workspace panels. **Panel 1** contains the separately registered `current-comic` and `identification-stages` components together on the same screen. **Panel 2** contains the `activity` component.
- The `current-comic` section contains the comic currently being processed and its identification context. The `identification-stages` section communicates the per-comic stages and their states. These are two content sections within panel one, not separate workspace panels or swipe destinations.
- The `activity` panel shows the event log for the comic currently being processed, including completed, active, and pending steps. It is the second complete workspace panel on narrow screens.
- Overall Auto Run job progress, percentage, and job-level totals remain in Activity Center. The Activity panel is a per-comic event log, not a duplicate job-progress display.
- The existing desktop presentation should not be redesigned merely to introduce narrow-screen panel navigation. Preserve established desktop behavior unless inspection demonstrates a necessary change.
### Identify

- Identify uses exactly two workspace panels beneath the persistent header.
- **Panel 1: Current Comic and Activity** contains two separately registered components: the selected archive's current comic/file context, filename-derived hints, and match status; plus the identification activity log. Do not split Activity into a third workspace panel.
- **Panel 2: Identification Review** contains three clickable stages inside the panel. These are steps within panel two, not three workspace panels:
  1. **Series:** show the ComicVine series candidates and let the user select the correct series.
  2. **Issue:** show issue candidates for the selected series and let the user select the matching issue.
  3. **Final Review:** show the ComicVine-returned comic in the same visual structure as the Current Comic summary, including its cover, title, series, issue number, publisher, and relevant match details. Provide an explicit acceptance action.
- Selecting a stage changes only the content inside panel two. The Current Comic and Activity panel remains in place. The three-stage navigation is independent of the shared workspace's wide/narrow two-panel navigation.
- The final review is an acceptance checkpoint. Displaying a ComicVine candidate is not the same as accepting it or writing metadata to the archive.
- The mockup uses fictional sample results and local interactions only. Production implementation must preserve the real search, filtering, candidate selection, evidence, cover comparison, and acceptance behavior discovered in the current Identify workflow.

### Edit

- Edit remains a one-panel workspace with one full-area **Comic Metadata** panel. It does not display workspace panel tabs, pager controls, or swipe navigation.
- The single panel now reflects the production Edit interface and visual language: comic identity header, metadata source color legend, five horizontal metadata-group tabs, two-column field layout, dark input/select/textarea controls, field-level helper controls, and the compact save footer.
- The five groups retain the production order and names: **Issue**, **Credits**, **Story & Content**, **Notes & Sources**, and **Technical & Pages**. Switching groups changes only the content inside the same panel.
- The sample field inventory follows the backend ComicInfo metadata contract, including the Issue fields, all seven credit roles, story/content fields, notes and source fields, and technical metadata. The production-only **Official series name** editor is shown as a contextual field under Series. Page count is read-only; front-cover replacement and page-level metadata are represented in Technical & Pages.
- Existing/new/replaced metadata colors and unsaved-change indicators are represented in the mockup. The controls demonstrate local presentation only: Save, cover replacement, ComicVine preference controls, and field edits do not call APIs or write archive metadata.
- Sample values are fictional. Production metadata behavior, field options, validation, proposal selection, cover workflows, and save semantics remain owned by the real Edit implementation and are not reproduced as working backend operations in this static prototype.

### Bulk Edit

- Bulk Edit follows the current production `BulkMetadataEditor` composition as one full-area workspace panel. It does not split metadata fields and selected-comic results into separate workspace panels, and it has no workspace swipe navigation.
- The persistent workspace header identifies the batch operation and selected-comic count. Inside the panel, the production guidance explains that only checked fields are applied, unchecked fields remain unchanged, and a checked blank field clears that field on every selected comic.
- The five internal metadata tabs follow the backend bulk metadata contract and production labels/order: **Issue**, **Credits**, **Story & Content**, **Notes & Sources**, and **Technical**. These are tabs inside the single editor, not workspace panel destinations.
- Each editable field has its own checkbox and input. Inputs remain disabled until their field is selected. The production three-column desktop grid collapses to two columns at tablet widths and one column on narrow screens. Select options and multiline fields follow the backend metadata contract. Read-only Page count and ComicForge-only Official series name are excluded from bulk editing, as in production.
- The footer reports the number of selected fields and provides Cancel. The mockup also illustrates the production blank-field clearing confirmation and an in-panel progress/results area. In production, progress and individual file outcomes are driven by the batch save operation and Activity Center integration.
- All values and save results in this prototype are illustrative. The mockup interactions do not call APIs, modify archives, or persist metadata.

### Rename

- Rename is a one-panel workspace. Filename configuration and per-file preview remain together in the `rename-preview` component.
- Preserve the backend formatter, live example, saved settings, per-comic filename overrides, validation, and apply behavior.

### Move

- Move is a one-panel workspace. Destination preview, per-comic folder selection, validation, confirmation, and results remain together in the `move-destinations` component.
- Selecting a directory should refresh the preview immediately. Retain the approved option to apply a selected directory to all selected comics with the same matching series.
- Production planning must preserve backend mapped-path validation and safe apply behavior.

## Interaction and accessibility requirements

- Panel tabs identify their destination with readable labels, not dots alone.
- The active tab has a clear visual and programmatic selected state.
- Tabs and controls are keyboard reachable and have visible focus indicators.
- Swipe navigation must not prevent normal vertical scrolling within panel content.
- Panel changes must not unexpectedly reset scroll positions, selections, form values, or other local state.
- One-panel workspaces should not show empty tabs, pager indicators, or inactive navigation controls.
- If a workspace changes between one and two panels due to a legitimate state transition, the shell should update cleanly and keep focus in a sensible location.
- Respect reduced-motion preferences if transitions are added.

## Production migration guidance

Do not copy the mockup's HTML/CSS wholesale into the application. First perform a workspace-by-workspace implementation review:

1. Inspect the current production header and content structure for Auto Run, Identify, Bulk Edit, Rename, and Move, including their frontend components, shared state, APIs, storage interactions, and operation lifecycle.
2. Inventory the actual header actions and content elements for each workspace. Record which content belongs in panel one or panel two, and identify any workspace that should remain one-panel.
3. Identify existing shared workspace primitives, including the reusable panel styling introduced for Auto Run. Determine what can be extended and what should be replaced. Do not create a parallel responsive framework if the existing shared shell can be evolved safely.
4. Define the shared workspace shell and panel contract. Keep workspace-specific business logic in the workspace components and shared responsive behavior in one place.
5. Use stable IDs and declarative one-panel/two-panel definitions. Keep the header outside the swipeable panel region.
6. Base the wide/narrow transition on measured workspace container width. Verify split-view, resized desktop, tablet, and phone cases.
7. Preserve all current operations, selection semantics, error handling, progress ownership, and state across panel changes. Do not move business logic into layout code.
8. Add focused regression tests for one-panel layout, two-panel wide layout, narrow tab navigation, swipe behavior, keyboard navigation, panel state preservation, and workspace-width changes. Add workspace-specific regression coverage for any behavior touched.
9. Update the relevant project architecture/decision documentation and roadmap in the same PR as production code changes.
10. Review the complete diff and run the required frontend/backend/CI checks. Verify the rendered application at desktop and narrow widths before reporting completion.

Production implementation should be incremental and should not begin by changing all workspaces at once without a verified inventory and migration plan.

## Explicit non-goals

- Do not turn the header into a swipeable panel.
- Do not require every workspace to have two panels.
- Do not stack the two panels vertically on narrow screens as the default narrow layout.
- Do not create separate desktop and mobile versions of each workspace.
- Do not duplicate the workspace content to support the alternate layout.
- Do not use the browser/device viewport as the only responsive measurement when the workspace can be constrained by a parent layout.
- Do not move business logic, API calls, archive operations, or job lifecycle ownership into the shared layout shell.
- Do not reintroduce a second Auto Run progress display when Activity Center already owns overall progress.
- Do not treat prototype panel IDs, breakpoints, sample content, or proportions as final production decisions without reviewing the real implementation.

## Open implementation questions

These are intentionally not decided by this mockup and must be answered during production discovery:

- The exact production breakpoint based on usable workspace width.
- Whether all two-panel workspaces use equal widths or may declare a constrained ratio/minimum width.
- Whether panel tabs sit immediately below the header or use another compact treatment consistent with the app's existing design system.
- The production swipe gesture thresholds and transition behavior.
- How the shared shell handles a workspace whose second panel is conditionally unavailable.
- The final stable IDs and exact panel mapping for every real workspace.

## Prototype validation

The mockup is a standalone HTML page with no build step. Validate it by opening `index.html` in a browser and checking:

- All six workspace examples can be selected, including Edit.
- Edit remains a one-panel workspace at every preview width, with its five internal metadata tabs and production-style editable fields.
- Desktop shows both panels for two-panel workspaces.
- Narrow preview shows panel one as one complete screen and panel two as the other complete screen, with tabs and swipe navigation between those two screens only.
- Identify’s Series, Issue, and Final Review stages stay inside panel two. Edit’s five metadata groups stay inside its single panel.
- Rename uses one full-area panel and does not show panel navigation.
- Switching tabs preserves the rendered panel elements.
- The preview can be resized using the provided width presets.


## Earlier site-wide mockup decisions retained for context

The following notes were present in the previous site mockup README. They are retained so the workspace-layout update does not silently discard earlier menu, editing, file-selection, and Activity Center decisions. Treat them as historical design context. If any statement conflicts with current production behavior or newer project documentation, inspect the current implementation and project records before making a production change. The workspace structure and responsive rules documented above are the current agreed direction for this workspace mockup.


## Responsive menu behavior

- The approved production menu is one shared ordered list: Home, Edit, Auto Run, Bulk Edit, Rename, Move.
- Desktop displays up to five options; mobile displays up to three. Remaining options are automatically grouped under **More**, preserving order. More includes both its icon and visible text label and is highlighted when its active destination is in overflow.
- The prototype retains its old Actions context as historical demo code only. Production has removed the Actions mode; batch operations are direct Main menu options.
- The Edit and Edit Tags contexts retain their existing option order. The old Actions context remains in this prototype as historical demo code only; it is not part of the approved target.
- The shared 5/3 production navigation was migrated in merged PR #433 and parity work continued through PR #441. The standalone prototype remains demo-only and must not be treated as the source of real operation behavior.

## Design constraints reflected in this revision

- Desktop and mobile use the exact same contextual menu items and state transitions. The menu is placed horizontally below the header on desktop and in the bottom navigation area on mobile. Only placement and responsive presentation differ. Settings remains a separate header control on both sizes.
- Navigation follows the production contextual model:
  - Main view: **Home**, **Edit**, **Auto Run**, **Bulk Edit**, **Rename**, **Move**, with responsive overflow under **More**.
  - Edit view: **Home**, **Identify**, **Tags**, **Save**.
  - Tags submenu: **Back**, **Reject Changes**, **Clear All Tags**, **Delete XML**. Home is not placed inside this submenu.
  - There is no Actions view in the approved target design.
- The desktop layout keeps the selected comic list beside the active workspace. Desktop workspace navigation exposes Edit, Auto Run, Bulk Edit, Rename, and Move. Settings remains available from the header control, matching the current app rather than adding a new navigation rail.
- File selection has one primary location in the Home/file-selection workspace. Selecting Auto Run, Bulk Edit, Rename or Move directly activates multi-select in the existing selection list and exposes Select All and Clear there. In multi-select mode, clicking a comic row toggles its selection and the row background/border color indicates selection; no checkboxes are shown. Auto Run, Bulk Edit, Rename, and Move are selected directly from the contextual workspace navigation, so there is no duplicate action dropdown or Start control. No duplicate Select Files buttons are scattered through other screens.
- Edit preserves the five metadata groups and their fields from the backend metadata contract: **Issue**, **Credits**, **Story & Content**, **Notes & Sources**, and **Technical & Pages**. The Series label has a pencil control that opens the separate Official series name editor, including the copy-from-Series action. The Issue title label has a magnifying-glass control that opens the ComicVine preference for including the issue title in searches. These controls are prototype interactions, not live application settings.
- The Technical & Pages group retains front-cover replacement and page-level metadata. The ComicForge-owned Official Series extension remains associated with Series.
- The earlier site-wide prototype had a navigable three-stage Identify flow. The current workspace-layout mockup now expresses that workflow in the agreed two-panel structure: Current Comic and Activity in panel one, with Series, Issue, and Final Review as clickable stages contained within panel two. The final stage presents the ComicVine-returned comic for explicit acceptance. This remains demo-only, with no live ComicVine requests or archive writes.
- Auto Run, Bulk Edit, Rename, and Move retain the redesigned workspace layouts while matching the information and controls in the current production modals. Auto Run includes Normal Run/Dry Run, the remove-completed option, sequential job progress, stage/activity details, completion counts, and a failed-item retry example. Bulk Edit uses the five production metadata groups and all bulk-editable fields, including the production select options, blank-value clearing confirmation, progress, and per-file saved/failed results. Rename includes the saved filename format, issue/volume padding, insertable field tokens, live example, editable per-file preview names, validation states, refresh, and confirmation. Move includes each comic's saved Series, suggested destination, proposed path, per-comic folder selection, destination refresh, ready/already-there/needs-attention states, and the production confirmation warning.
- The persistent file panel is the only place that lists and manages selected comics. The redesigned workspaces show the selected count but do not repeat the selected-comics list. Per-file Rename and Move preview rows remain because they are the actual operation-specific previews, not a second selection list. All prototype actions use the same sample records and do not call APIs or modify archives.
- The prototype uses fictional comic records and demo-only interactions. It does not replace production workflows or change application behavior.

## Open the prototype

Open [index.html](./index.html) in a browser. Resize the viewport to compare desktop and mobile navigation.


### Demo File Selection

The Home screen's Select File for Edit and Select Folder controls open interactive mock file and folder browsers. Select File for Edit supports multiple comic archives, including selections across different folders, before opening them together in Edit. Select Folder opens the currently browsed directory, with an option to include all nested subfolders recursively. The sample library contains comic archive entries grouped by publisher and series. This is mock data only, with no operating-system file access, upload, or archive reads.

- The header stays pinned at the top while the workspace scrolls, keeping the Activity Center summary visible on desktop and mobile. The desktop horizontal workspace navigation is also sticky directly below the 66px header; the mobile bottom navigation remains unchanged. The Edit workspace has no separate Discard or Save footer buttons; use the existing Edit menu's Save and Reject Changes commands instead.

### Header and Settings

The header uses the ComicForge app name rather than page-specific breadcrumb text. Settings opens a modal matching the production sections: Cache (usage summary, cleanup, and clear-cache actions), File renaming (format, issue and volume padding, field-token insertion, and example), and Inspection (ComicVine Official Series destination and automatic metadata migration preferences). Cache figures and all settings interactions are illustrative only; the mockup does not load or save live server settings.

### Header Activity Center

The header includes the Activity summary control, with a status indicator. Clicking it opens a centered modal matching the production Activity Center layout, including the same modal header, section hierarchy, operation cards, progress display, status pills, Auto Run counts, expandable comic results, recent operation results, and mobile full-screen presentation. The prototype uses sample data for running/completed Auto Run, failed-item retry, and completed Move, Rename, and Bulk Edit notifications. Clear notifications and expansion are demo interactions; no activity data is loaded from or sent to the ComicForge server.


### Follow-up consistency fixes

- Batch actions now require an explicit file selection. Clearing the selection no longer silently treats every loaded comic as selected; Auto Run, Bulk Edit, Rename, and Move show a clear selection prompt until files are selected. Use Select All when all loaded comics are intended.

- Bulk Edit now uses the same five metadata-group tabs and ordering as the Edit workspace: Issue, Credits, Story & Content, Notes & Sources, and Technical & Pages. Only the active group is shown at a time; selected field values remain intact when switching tabs.
- The Activity Center modal now includes the production modal foundation and matching Activity Center dimensions: centered desktop presentation, 680px maximum width, 78vh/760px maximum height, production header spacing, border, radius, and shadow. The mobile breakpoint retains the production full-height, square-corner modal treatment.
- Rename now handles an empty or stale action selection without throwing while generating the live example. It presents a clear empty-selection state instead of failing to render.
- These are prototype-only presentation and interaction fixes. They do not change the production application or perform real file operations.

### Rename workspace corrections

- Rebuilt Rename to use the same shared action-workspace layout as Auto Run and Bulk Edit: the common action heading and selected-file strip, a two-column card layout, and the shared footer action row.
- Moved filename configuration into its own card and the per-file preview, validation status, progress, and results into a second card.
- Kept Rename-specific controls: filename tokens, issue and volume padding, per-file editable filename stems, duplicate checks, unchanged-file detection, confirmation, and per-file result statuses.
- Fixed the selected-file count used by the footer, removed the duplicate archive extension in the format example, and made the example update as the format is typed.
- The workflow remains a mockup demonstration. Refresh, validation, and confirmation do not rename real archives.


### Rename screen focus correction

- Reworked Rename into a single-column workspace so the per-file proposed names occupy the main available width.
- Reduced filename settings to a compact summary row. The format, padding, and token controls open only when requested.
- Kept inline per-file filename editing, validation statuses, progress, results, refresh, and apply actions visible as the primary workflow.
- The change is limited to the prototype and does not rename real archive files.


### Activity Center alignment correction

- Separated active operations from completed Auto Run history, matching the production Activity Center's section hierarchy.
- Active Auto Run displays its current progress without showing completed-job counts prematurely.
- Completed Auto Run history displays its status, summary counts, expandable per-comic results, and failed-item retry example.
- Recent Move, Rename, and Bulk Edit notifications include dismiss controls, while Clear notifications remains available for the recent-results section.
- The modal retains the production Activity Center's centered desktop dimensions and full-height mobile treatment. All records and actions remain sample-only.


### Centered Activity Center header summary

- Moved the compact Activity Center control out of the right-side action group and into the center column of the header, with the ComicForge brand on the left and Settings on the right.
- Matched the production compact control's rounded rectangular treatment, 42px height, border, spacing, colors, icon, and inline status presentation.
- Removed the mock-only numeric bubble and restored the production-style Activity / operation label plus status text.
- Kept the control centered at desktop and mobile widths. The expanded Activity Center behavior is unchanged.

### Rename workspace production-layout alignment

- Rename retains the current production embedded-workspace composition: its own title and close control, a filename-format summary, editable per-file filename previews with validation states, and the result count footer.
- The entire Filename format summary is one full-width collapsed button. Activating it reveals the format input, issue and volume padding controls, insertable metadata tokens, and live example. The same button can collapse the settings again, and the Done control closes the expanded section.
- No other Rename workflow or workspace structure is changed. Rename remains a single-panel workspace without swipe navigation. All records and controls are mockup-only and do not rename archive files.

### Move workspace destination-row redesign

- Move remains one workspace panel and follows the production Rename-style embedded layout with a workspace title and close control.
- Each comic is shown as a compact row: comic title first, then its assigned directory path or a clear “Not assigned” state beneath it.
- A small folder control at the right of each row opens the directory chooser within the workspace.
- Choosing a directory immediately updates the selected row and automatically refreshes the displayed destination summary, with no separate refresh action.
- The chooser includes an optional “Apply to all matching series” checkbox. When selected, the chosen directory is applied to every other selected comic with the same series value, avoiding repetitive per-comic folder selection.
- The mockup demonstrates the matching-series behavior with two Amazing Spider-Man issues. The chooser and directory choices are illustrative. No filesystem browsing, API calls, or file moves occur in the mockup.

### Identify candidate cover selection update

- Series selection now presents each ComicVine candidate as a cover-led card, with series title, start year, publisher, issue count, ComicVine volume ID, match evidence, and score. The layout reflects the production Covers/List result pattern, with Covers represented as the primary visual choice.
- Issue selection now presents a selectable issue list with cover thumbnails and publication details, alongside a larger preview of the selected issue cover. Selecting another issue updates the preview and its identifying details.
- Final Review compares the local archive cover with the selected ComicVine issue cover before the explicit acceptance action.
- The mockup uses externally hosted sample comic cover images so the visual comparison is realistic, but these are illustrative examples rather than live ComicVine responses. The production application continues to use the image URLs returned with its ComicVine volume and issue candidates. The sample images are sourced from Image Comics, DC Universe, and representative comic retailer/editorial image pages.
- All three identification stages remain inside the existing second workspace panel. They do not become additional workspace swipe destinations.

- Sample cover references used by the prototype: [Saga #68, Image Comics](https://imagecomics.com/comics/releases/saga-68), [Saga #67, Image Comics](https://imagecomics.com/comics/releases/saga-67), [Saga #66, Image Comics](https://imagecomics.com/comics/releases/saga-66-mr), [Saga series cover reference](https://comicspriceguide.com/titles/saga/1-2nd/ynwsmv), [Saga Book One cover reference](https://flippedpages.com/products/saga-volume-2-by-brian-k-vaughan-fiona-staples-3rd-print-2014-image-comics-copy), and [The Saga of the Swamp Thing #1, DC Universe](https://www.dcuniverseinfinite.com/comics/book/the-saga-of-the-swamp-thing-1982-1/47c52caf-483a-4d25-bca6-906499552352). These references are for mockup imagery only.
