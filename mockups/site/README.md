# ComicForge responsive app demo

## Download the interactive demo

**[Download ComicForge responsive demo (single HTML file)](https://github.com/jerrykid480/comicforge/raw/refs/heads/main/mockups/site/index.html)**

Save the file, then open it in Chrome, Edge, Firefox, or Safari. It runs locally in the browser. No installation or web hosting is required.

The demo is self-contained in `index.html`. CSS, JavaScript, fictional sample data, and responsive layouts are included in that one file.

## Approved workflow represented

- **Edit is the default screen.** There is no separate Home page or Library workspace.
- **Edit selects one comic at a time.** File browsing, folder shortcuts, and search are available as part of the file-selection experience.
- **Identify is launched from Edit.** It is not a separate main-navigation destination. It opens a linked identification flow for the currently selected comic, guides the user through Series, Issue, and Final Review, then returns the pending match proposal to Edit. Accepting a match does not simulate an archive write.
- **Metadata tabs are interactive** and contain the supported editable fields from ComicForge's metadata contract: Issue, Credits, Story & Content, Notes & Sources, and Technical & Pages.
- **Official Series** has separate Edit and Copy Series actions. Edit reveals the Official Series field; Copy transfers the Series value into it.
- **Auto Run, Bulk Edit, Rename, and Move** use multi-selection. Select All is available in those workspaces, not Edit.
- **Activity Center** is available from the header, not as a main workspace.
- The same content model reflows between wide and narrow screens. On narrow screens, Files opens in a drawer and Workspaces opens the five primary workspaces.

## Demo interactions

Metadata tab switching, field editing, Official Series editing/copying, the linked Identify stages, returning a proposal to Edit, single/multiple file selection, folder filtering, search, and workspace navigation are interactive.

All content is fictional and local to the browser session. The demo does not call ComicForge APIs, inspect real archives, save real metadata, rename files, or move files. Buttons that represent production operations only demonstrate the interaction and show a local confirmation.

## Responsive principles

1. One semantic interface and component model serves wide and narrow layouts.
2. Edit and Identify remain a connected single-comic workflow.
3. File selection is shared by the workspaces, with single-selection behavior in Edit and multi-selection behavior in Auto Run, Bulk Edit, Rename, and Move.
4. Narrow screens prioritize one task surface at a time. The file browser is a drawer, not a squeezed sidebar.
5. Touch targets, spacing, and content width are designed for phones rather than scaled down from desktop.

## Local use

If the download link does not start a download, open [index.html](./index.html), use GitHub's **Download raw file** control, save it, and open the saved file in your browser.
