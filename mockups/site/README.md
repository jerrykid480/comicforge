# ComicForge responsive app demo

## Download the interactive demo

**[Download ComicForge responsive demo (single HTML file)](https://github.com/jerrykid480/comicforge/raw/refs/heads/main/mockups/site/index.html)**

Save the file, then open it in Chrome, Edge, Firefox, or Safari. It runs locally in the browser. No installation or web hosting is required.

The demo is self-contained in `index.html`. CSS, JavaScript, fictional sample data, and responsive layouts are included in that one file.

## Approved workflow represented

- **Edit is the default screen.** There is no separate Home page or Library workspace.
- **File selection follows the production picker model.** The always-visible library/search sidebar and folder shortcut tabs are removed. Choose files opens a mapped-directory browser with root and parent navigation, refresh, folder entry, file checkboxes, double-click to open one comic, and an explicit Open selected files action. Edit enforces one selected comic; Auto Run, Bulk Edit, Rename, and Move allow multiple selected comics.
- **Identify is launched from Edit.** It is not a separate main-navigation destination. It opens a linked identification flow for the currently selected comic, guides the user through Series, Issue, and Final Review, then returns the pending match proposal to Edit. Accepting a match does not simulate an archive write.
- **Metadata tabs are interactive** and contain the supported editable fields from ComicForge's metadata contract: Issue, Credits, Story & Content, Notes & Sources, and Technical & Pages.
- **Official Series** has separate Edit and Copy Series actions. Edit reveals the Official Series field; Copy transfers the Series value into it.
- **Auto Run, Bulk Edit, Rename, and Move** use multi-selection through the file picker's checkboxes. Edit remains single-selection.
- **Move follows the production destination workflow.** Each selected comic has its own destination preview and folder picker. Choosing a folder refreshes the preview immediately, and matching selected comics can receive the same destination through the apply-to-series option. Apply is demo-only.
- **Activity Center** is available from the header, not as a main workspace.
- **Rename follows the production preview workflow.** It exposes the filename format editor, issue and volume padding, insertable format fields, a generated example, per-comic editable filename stems, and a fixed archive extension. Apply is a demo-only confirmation.

## Demo interactions

Metadata tab switching, field editing, Official Series editing/copying, the linked Identify stages, returning a proposal to Edit, production-style single/multiple file selection, directory navigation, rename format and filename editing, move destination selection, apply-to-series, and workspace navigation are interactive.

All content is fictional and local to the browser session. The demo does not call ComicForge APIs, inspect real archives, save real metadata, rename files, or move files. Buttons that represent production operations only demonstrate the interaction and show a local confirmation.

## Responsive principles

1. One semantic interface and component model serves wide and narrow layouts.
2. Edit and Identify remain a connected single-comic workflow.
3. File selection is shared by the workspaces, with single-selection behavior in Edit and multi-selection behavior in Auto Run, Bulk Edit, Rename, and Move.
4. File browsing is a modal mapped-directory picker on wide and narrow screens, not a persistent library or comic-tab sidebar.
5. Narrow screens prioritize one task surface at a time. The file picker remains a focused overlay instead of a squeezed sidebar.
6. Touch targets, spacing, and content width are designed for phones rather than scaled down from desktop.

## Local use

If the download link does not start a download, open [index.html](./index.html), use GitHub's **Download raw file** control, save it, and open the saved file in your browser.
