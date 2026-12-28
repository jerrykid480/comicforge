# ComicForge responsive site mockup

This standalone prototype explores a visual refresh while preserving the current application's workflows. It is a design artifact only. The owner has approved migrating the design into production. This prototype remains demo-only and is not authoritative for real operations; production APIs and current backend behavior remain the source of truth. File and folder selection use mock data; it does not implement real archive access, operating-system file selection, ComicVine requests, metadata writes, or file operations.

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
- Identify now has a navigable three-stage prototype based on the production workflow: Series candidates (cover/list layout, search, result filtering, evidence and scores), Issues (issue list and selected-cover preview), and Review (local/provider cover comparison, match facts, and Use this match proposal). The Activity panel expands to show sample search steps. Candidate data and actions are fictional/demo-only; no ComicVine requests or archive writes occur.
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
