# ComicForge Navigation Action Catalog

This catalog is derived from `frontend/src/App.tsx` on the current baseline. It records what existing navigation controls do so the visual designer can refer to stable action IDs instead of inventing behavior.

The action IDs below are stable design-contract identifiers referenced by the canonical `optionLibrary`. The mockup's `actionRegistry` documents these contracts but is not an executable API or production registry. Production implements the generalized `navigate-back` contract using shared menu-context history. The current visible use is Tags-to-Edit; the same action can be reused in any menu context.

| Action ID | Existing behavior | Important availability/behavior |
|---|---|---|
| `navigate-home` | Return to the initial Home/file-selection view. | Available from the Edit navigation context. |
| `navigate-edit` | Return to the Edit workspace for the active inspected comic. | Requires a valid active inspection. |
| `start-identification` | Start the existing ComicVine identification workflow. | Requires an active inspected comic and no identification/workspace lock. |
| `open-edit-tags-context` | Open the nested Tags menu within Edit. | This is a contextual submenu, not a separate top-level application area. |
| `save-active-metadata` | Request save of pending metadata for the active comic. | Requires pending metadata changes and no save/workspace lock. |
| `navigate-back` | Return to the previously active menu or navigation context by popping the shared context history. If history is empty, return to Main. | Reusable across menu contexts. Currently shown in Edit Tags; does not perform a metadata operation. |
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
| `more` | More | `toggle-overflow-menu` |

Each canonical option is defined once. The `more` option is a generated responsive layout control and is not included in the Main option order. Section placement is represented by `sections[].optionIds`. Context-specific disabled conditions are stored in `optionOverrides` for that section. Header controls reference `activity-center` and `settings` from the same library without moving them into workspace navigation.

## Production navigation structure after the shared-menu migration

- **Main:** Home, Edit, Auto Run, Bulk Edit, Rename, Move. One ordered option list is rendered in both desktop and mobile navigation.
- **Mobile Main:** Home, Edit and Auto Run are visible; Bulk Edit, Rename and Move are under a generated **More** control. More displays its icon and text label, and highlights when the active option is in the overflow list.
- **Desktop Main:** Home, Edit, Auto Run, Bulk Edit and Rename are visible; Move is under More. More is generated automatically for remaining options.
- **Edit:** Home, Identify, Tags, Save.
- **Edit Tags:** Back, Reject Changes, Clear All Tags, Delete XML.
- **Header:** Activity Center and Settings remain separate.

The obsolete Actions context and file-toolbar Actions dropdown/Start button are removed. Selecting Auto Run, Bulk Edit, Rename or Move directly changes the workspace and enables the existing file-list multi-selection behavior. Select All and Clear Selection are shown only in a multi-file action workspace.

## Implementation notes

- `frontend/src/navigation/menuOptionLibrary.ts` is the production source of canonical option definitions, stable IDs, labels, icons, action IDs and the shared Main ordering. `frontend/src/navigation/menuActionRegistry.ts` maps those action IDs to the existing component handlers.
- Desktop and mobile renderers use the same option definitions and dispatcher. The production renderer measures the available navigation width and rendered option widths, then generates the labeled More control for the remainder.
- The file list remains the single selection source. Selecting a direct workspace action changes row clicks into multi-selection; on mobile, tapping the active option again launches the selected tool after multi-select. There is no separate Actions context, dropdown or Start button.
- Select All and Clear Selection are available in multi-file action workspaces and hidden in Edit.
- Activity Center and Settings remain separate header controls. Edit and Edit Tags continue to use their existing contextual handlers.


## Edit workspace navigation placement

- **Edit workspace:** Identify, Tags and Save remain in the primary row. Auto Run, Bulk Edit, Rename and Move are always under More, in that order, using `MORE_MENU_MARKER` in `EDIT_WORKSPACE_MENU_OPTIONS`.
- **Auto Run workspace:** Start remains in the primary row. Edit, Bulk Edit, Rename and Move are always under More, in that order, using `MORE_MENU_MARKER` in `AUTO_RUN_WORKSPACE_MENU_OPTIONS`.
- **Bulk Edit workspace:** Start remains in the primary row. Edit, Auto Run, Rename and Move are always under More, in that order, using `MORE_MENU_MARKER` in `BULK_EDIT_WORKSPACE_MENU_OPTIONS`.
- **Rename workspace:** Start and Refresh Preview remain in the primary row. Edit, Auto Run, Bulk Edit and Move are always under More, in that order, using `MORE_MENU_MARKER` in `RENAME_WORKSPACE_MENU_OPTIONS`.
- **Move workspace:** Start and Refresh Preview remain in the primary row. Edit, Auto Run, Bulk Edit and Rename are always under More, in that order, using `MORE_MENU_MARKER` in `MOVE_WORKSPACE_MENU_OPTIONS`.
- This is a placement-only change. The canonical option IDs, action IDs, availability rules and existing handlers are unchanged.
