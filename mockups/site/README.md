# ComicForge responsive site mockup

This standalone prototype explores a visual refresh while preserving the current application's workflows. It is a design artifact only. It does not implement real archive access, file selection, ComicVine requests, metadata writes, or file operations.

## Design constraints reflected in this revision

- Desktop and mobile use the exact same contextual menu items and state transitions. The menu is placed horizontally below the header on desktop and in the bottom navigation area on mobile. Only placement and responsive presentation differ. Settings remains a separate header control on both sizes.
- Navigation follows the production contextual model:
  - Main view: **Home**, **Edit**, **Actions**.
  - Edit view: **Home**, **Identify**, **Tags**, **Save**.
  - Tags submenu: **Back**, **Reject Changes**, **Clear All Tags**, **Delete XML**. Home is not placed inside this submenu.
  - Actions view: **Home**, **Auto Run**, **Bulk Edit**, **Rename**, **Move**.
- The desktop layout keeps the selected comic list beside the active workspace. Desktop workspace navigation exposes Edit, Auto Run, Bulk Edit, Rename, and Move. Settings remains available from the header control, matching the current app rather than adding a new navigation rail.
- File selection has one primary location in the Home/file-selection workspace. The Actions workflow reuses the existing selection list and exposes Select All and Clear there. In multi-select mode, clicking a comic row toggles its selection and the row background/border color indicates selection; no checkboxes are shown. Auto Run, Bulk Edit, Rename, and Move are selected directly from the contextual workspace navigation, so there is no duplicate action dropdown or Start control. No duplicate Select Files buttons are scattered through other screens.
- Edit preserves the five metadata groups and their fields from the backend metadata contract: **Issue**, **Credits**, **Story & Content**, **Notes & Sources**, and **Technical & Pages**. The Series label has a pencil control that opens the separate Official series name editor, including the copy-from-Series action. The Issue title label has a magnifying-glass control that opens the ComicVine preference for including the issue title in searches. These controls are prototype interactions, not live application settings.
- The Technical & Pages group retains front-cover replacement and page-level metadata. The ComicForge-owned Official Series extension remains associated with Series.
- Identify now has a navigable three-stage prototype based on the production workflow: Series candidates (cover/list layout, search, result filtering, evidence and scores), Issues (issue list and selected-cover preview), and Review (local/provider cover comparison, match facts, and Use this match proposal). The Activity panel expands to show sample search steps. Candidate data and actions are fictional/demo-only; no ComicVine requests or archive writes occur.
- Auto Run, Bulk Edit, Rename, and Move now use the same sample comic records as the file list and Identify preview. Auto Run shows a processing queue and completion state; Bulk Edit provides selectable metadata fields, shared values, and an affected-record preview; Rename provides a tokenized filename pattern and per-file preview; Move provides a destination and per-file path preview. Demo actions update only the in-memory sample data or preview state and never access or modify real archives.
- The prototype uses fictional comic records and demo-only interactions. It does not replace production workflows or change application behavior.

## Open the prototype

Open [index.html](./index.html) in a browser. Resize the viewport to compare desktop and mobile navigation.
