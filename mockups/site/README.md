# ComicForge responsive app demo

## Download the interactive demo

**[Download ComicForge responsive demo (single HTML file)](https://github.com/jerrykid480/comicforge/raw/refs/heads/main/mockups/site/index.html)**

Save the file, then open it in Chrome, Edge, Firefox, or Safari. It runs locally in the browser. No installation, web hosting, server, or internet connection is required after the file has been downloaded.

The demo is self-contained in `index.html`. Its CSS, JavaScript, sample data, and responsive layouts are included in that one file. The inline JavaScript is syntax-checked as part of the mockup fix workflow.

## Design direction

This is a fresh visual design, not a continuation of the former workspace-panel mockup. It keeps the six established workspaces, Edit, Identify, Auto Run, Bulk Edit, Rename, and Move, while redesigning the application shell and responsive behavior around the real day-to-day workflow.

## What the demo covers

- **File selection is a first-class part of the app.** On wide screens, the comic browser is a persistent left-hand pane with folder shortcuts, search, cover thumbnails, multi-select, selected count, and select-all. The selected set is shared by all workspace screens.
- **On phones, file selection becomes a dedicated full-height drawer.** The Files action in the bottom navigation and the Choose folder action open it. The drawer has the same folder filters, search, comic rows, covers, and multi-selection as the desktop pane. It does not remain squeezed beside the workspace.
- **Wide-screen application shell:** compact icon navigation rail, top app bar, persistent file browser, and a flexible workspace surface.
- **Narrow-screen application shell:** simplified top bar, full-width workspace, and fixed bottom navigation for Home, Files, Activity, and Workspaces. The Workspaces destination opens the Home workspace chooser.
- **All six existing workspaces** have representative interactive layouts and sample content.
- **Responsive preview:** resize the browser to see the layout reflow. The breakpoint changes the application composition, not merely font sizes or panel padding.
- **Local-only interactions:** selecting comics, filtering folders, searching, switching workspaces, editing sample fields, and opening the file drawer. No API calls or archive writes occur.

## Workspace coverage

| Workspace | Demonstrated content |
|---|---|
| Edit | Metadata fields and internal metadata-group tabs |
| Identify | Current comic and series/issue/final-review stage concept |
| Auto Run | Current comic, identification stages, and per-comic activity |
| Bulk Edit | Field-level enablement and batch update concept |
| Rename | Filename format and per-file validated preview |
| Move | Destination selection and preview workflow |
| Activity | Recent operation history and status |

## Responsive principles

1. File selection is always reachable without sacrificing workspace width.
2. The same selected-file state is available to every workspace.
3. Desktop uses persistent navigation and a persistent file browser when there is room.
4. Narrow screens prioritize one task surface at a time. Files and workspace navigation are explicit destinations, not tiny sidebars.
5. Touch targets, spacing, and content width are designed for phones rather than scaled down from desktop.
6. The design uses one semantic content model and responsive CSS, not separate desktop and mobile implementations.

## Scope and safety

This is a visual/product interaction prototype only. It uses fictional sample data and browser-session state. It does not access the ComicForge backend, read archives, modify metadata, rename or move files, or persist settings. The demo is not a production implementation specification. Before production work, inspect each existing workspace's real behavior, API contracts, validation, and operation lifecycle, then update the architecture and project records in the implementation PR.

## Local use

If the download link above does not start a download, open [index.html](./index.html), use GitHub's **Download raw file** control, save it, and open the saved file in your browser.
