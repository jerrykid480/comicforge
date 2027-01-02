# Primary ComicForge workspace presentation

This directory contains the production workspace shell used at the root URL (`/`).

- `RedesignedNavigation.tsx` provides the icon-only hamburger and contextual workspace action bar.
- The header places the hamburger at the left, Activity Center in the horizontal center, and app identity with API connection status at the right on desktop and mobile.
- `redesigned.css` contains the production workspace styles, scoped beneath `.redesigned-app`.
- Activity Center shows rolling-hour ComicVine Volume and Issue usage bars. During an Auto Run rate-limit wait, it replaces both bars with a countdown timer only.
- The existing `AppContent` owns application state and dispatches the existing workspace actions. The presentation does not fork file browsing, metadata editing, ComicVine, Auto Run, Bulk Edit, Rename, Move, or Pages workflows.
- Auto Run, Bulk Edit, Rename, and Move render as direct workspace surfaces. Their task-specific formatter, folder-picker, and confirmation dialogs remain dialogs.
- On desktop, the Auto Run content region owns vertical scrolling across both columns. On mobile, the metadata panel owns scrolling and the configuration and activity columns stack naturally.
- The mapped-directory picker, file list, selection, keyboard navigation, paging, and mobile file drawer retain their existing behavior.
- The hamburger contains top-level workspaces only. Pages remains an Edit sub-workspace.
- No library-style file search or filter is included.

The former `/redesigned/` URL redirects to `/` for existing bookmarks.
