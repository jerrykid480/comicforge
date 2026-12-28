# ComicForge Navigation Action Catalog

This catalog is derived from `frontend/src/App.tsx` on the current baseline. It records what existing navigation controls do so the visual designer can refer to stable action IDs instead of inventing behavior.

The action IDs below are stable design-contract identifiers referenced by the canonical `optionLibrary`. The mockup's `actionRegistry` documents these contracts but is not an executable API or production registry. The generalized `navigate-back` contract is a design proposal, not a claim that production currently tracks and restores arbitrary prior menu contexts.

| Action ID | Existing behavior | Important availability/behavior |
|---|---|---|
| `navigate-home` | Return to the initial Home/file-selection view. | Closes the Actions context and returns to the file selection view. |
| `navigate-edit` | Return to the Edit workspace for the active inspected comic. | Requires a valid active inspection. |
| `open-actions-context` | Switch mobile contextual navigation into Actions mode. | Requires loaded results. Actions mode reuses the existing file list for multi-selection. |
| `start-identification` | Start the existing ComicVine identification workflow. | Requires an active inspected comic and no identification/workspace lock. |
| `open-edit-tags-context` | Open the nested Tags menu within Edit. | This is a contextual submenu, not a separate top-level application area. |
| `save-active-metadata` | Request save of pending metadata for the active comic. | Requires pending metadata changes and no save/workspace lock. |
| `navigate-back` | Proposed reusable behavior: return to the previously active menu or navigation context. The active navigation context determines the destination. | Design contract only. Production currently has a Tags-to-Edit return behavior; generalized prior-context navigation is not yet implemented. Does not perform a metadata operation. |
| `reject-active-metadata-changes` | Reject pending metadata changes for the active comic. | Requires pending changes. |
| `clear-active-comicinfo-tags` | Clear all tags from the active ComicInfo.xml. | Requires a valid active ComicInfo.xml source. |
| `delete-active-comicinfo-xml` | Delete the active ComicInfo.xml through the existing guarded operation. | Requires a valid active ComicInfo.xml source. |
| `start-auto-run` | Start Auto Run for the selected comic files. | Requires explicit selection, obeys the existing maximum selection limit and workspace locks. |
| `open-bulk-edit` | Open the Bulk Edit workflow for selected comics. | Requires selection and no pending metadata changes in the selected set. |
| `open-rename` | Open the Rename workflow for selected comics. | Requires selection and no pending metadata changes in the selected set. |
| `open-move` | Open the Move workflow for selected comics. | Requires selection and no pending metadata changes in the selected set. |
| `open-activity-center` | Open the Activity Center from its header control. | Separate header control, not part of the workspace menu. |
| `open-settings` | Open Settings from its header control. | Separate header control, not part of the workspace menu. |

## Canonical option mapping

| Canonical option ID | Label | Action ID |
|---|---|---|
| `home` | Home | `navigate-home` |
| `edit` | Edit | `navigate-edit` |
| `identify` | Identify | `start-identification` |
| `tags` | Tags | `open-edit-tags-context` |
| `save` | Save | `save-active-metadata` |
| `back` | Back | `navigate-back` |
| `reject-changes` | Reject Changes | `reject-active-metadata-changes` |
| `clear-all-tags` | Clear All Tags | `clear-active-comicinfo-tags` |
| `delete-xml` | Delete XML | `delete-active-comicinfo-xml` |
| `auto-run` | Auto Run | `start-auto-run` |
| `bulk-edit` | Bulk Edit | `open-bulk-edit` |
| `rename` | Rename | `open-rename` |
| `move` | Move | `open-move` |
| `activity-center` | Activity Center | `open-activity-center` |
| `settings` | Settings | `open-settings` |

Each canonical option is defined once. Section placement is represented by `sections[].optionIds`. Context-specific disabled conditions are stored in `optionOverrides` for that section. Header controls reference `activity-center` and `settings` from the same library without moving them into workspace navigation.

## Verified production contextual structure

- **Main:** Home, Edit, Actions.
- **Edit:** Home, Identify, Tags, Save.
- **Edit Tags:** Back, Reject Changes, Clear All Tags, Delete XML.
- **Actions:** Home, Auto Run, Bulk Edit, Rename, Move.
- **Desktop Workspace:** Edit, Auto Run, Bulk Edit, Rename, Move.
- **Header:** Activity Center and Settings remain separate.

## Approved target menu structure

- **Main:** Edit, Auto Run, Bulk Edit, Rename, Move.
- **Edit:** Home, Identify, Tags, Save.
- **Edit Tags:** Back, Reject Changes, Clear All Tags, Delete XML.
- **Desktop Workspace:** Edit, Auto Run, Bulk Edit, Rename, Move.
- **Header:** Activity Center and Settings remain separate.

The target design removes the separate Actions section and the canonical `actions` option. Multi-file actions are available directly in Main. The `open-actions-context` entry above remains documented only as a verified current production behavior until the target design is implemented.

## Implementation notes

- The current production desktop workspace menu and mobile contextual menu are not yet one shared rendered menu. The canonical option library is a mockup design model and does not claim production renderers already consume it.
- The current production Actions context reuses the existing selected-file list. It does not create a second file-selection list. The approved target design retires this separate context and places its operations directly in Main.
- Desktop workspace actions and mobile action options have different current disabled-state conditions. The eventual shared implementation must preserve correct context-specific availability while using the same action behavior.
- The desktop navigation currently uses Edit plus the four items in `workspaceActionItems`.
- The mobile Edit submenu and Tags submenu are rendered by `renderEditActionButtons()`.
- Before changing any action or condition, re-open the current source and relevant tests. Update this catalog when implementation behavior changes.
