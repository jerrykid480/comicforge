# ComicForge responsive app demo

This directory contains the standalone, interactive app-wide design concept. The demo is a static website and runs its sample interactions entirely in the browser.

## Open the interactive demo

Once GitHub Pages is enabled for this repository, use the hosted preview:

[ComicForge responsive demo](https://jerrykid480.github.io/comicforge/)

The first deployment is published by the `.github/workflows/deploy-mockup-demo.yml` workflow. In the repository, open **Settings → Pages** and set **Build and deployment → Source** to **GitHub Actions**. Then run **Actions → Deploy responsive mockup demo → Run workflow**, or push a later change to `mockups/site`. The workflow publishes this directory only, not the ComicForge application or repository contents.

For local use, open [index.html](./index.html) in a browser.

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

## Validation checklist

- At desktop widths, confirm the navigation rail, file-selection pane, and workspace are simultaneously usable.
- Search and filter the file list, select and deselect multiple comics, and confirm the selected count changes.
- Switch among all six workspaces and confirm the same selected-file set remains available.
- At phone widths, confirm the file pane disappears from the grid and opens as a full-height drawer from Files or Choose folder.
- In the drawer, search, change folders, and select files. Confirm the drawer closes cleanly and the selected count remains correct.
- Confirm the bottom navigation remains available and does not cover workspace content.
- Test intermediate widths, not only the desktop and phone presets.
