# Isolated workspace redesign

The experimental layout is served at `/redesigned/`. The normal `/` route remains the default.

- `RedesignedNavigation.tsx` contains the icon-only hamburger and active-workspace action-bar presentation.
- The header places the hamburger at the left, Activity Center in the horizontal center, and the app name with API connection status at the right on desktop and mobile.
- `redesigned.css` contains styles scoped beneath `.redesigned-app`.
- The existing `AppContent` continues to own application state and dispatches the same workspace actions as the production interface.
- Auto Run, Bulk Edit, Rename, and Move render as direct workspace surfaces, not nested modal cards. Their separate formatter, folder-picker, and confirmation dialogs remain dialogs.
- On desktop, the redesigned Auto Run content region owns vertical scrolling across the full width. The configuration and activity panes expand naturally instead of requiring pointer-targeted nested scrolling.
- On mobile, the Auto Run panel and content wrapper establish a bounded flex-column height, matching the desktop panel and Move workspace. `.workspace-auto-run-surface` fills that constrained region, with `.auto-run-columns` as the scrollable content region. Configuration content expands naturally, while the activity log retains independent scrolling.
- The existing mapped-directory picker, file list, selection, keyboard navigation, paging, mobile drawer, and backend operations are reused without a parallel implementation.
- The hamburger contains top-level workspaces only. Pages remains an editor sub-workspace.
- No library-style file search or filter is included.

To remove the experiment, remove this directory, its import and conditional layout hooks in `frontend/src/App.tsx`, the `/redesigned/` FastAPI route, the route/browser tests, and the experiment note in the project records. The existing `/` interface must remain the default.
