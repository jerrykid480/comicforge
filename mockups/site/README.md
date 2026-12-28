# ComicForge workspace layout mockup

This directory contains an interactive, browser-only concept for the shared responsive workspace structure. Open [index.html](./index.html) directly in a browser.

## Purpose and status

The mockup demonstrates the agreed structural direction for the application workspaces. It is a design reference for future production planning, not a production implementation and not a complete inventory of every real workspace control or data field.

The mockup is intentionally small and focused on the shared layout behavior. It uses fictional sample data and local interactions only. It does not call ComicForge APIs, read or write comic archives, move or rename files, update metadata, or change application behavior.

## Agreed workspace structure

Every workspace has one persistent header followed by a content area.

- **Header:** Each workspace has a header containing its workspace title, a concise description or eyebrow label where appropriate, and its relevant header actions/context. The header remains visible while the content area changes or scrolls.
- **One-panel workspace:** The workspace declares one content panel. That panel fills the available content area below the header. There is no panel switcher because there is nothing to switch between.
- **Two-panel workspace:** The workspace declares two independent content panels.
  - On a sufficiently wide workspace, both panels are visible together below the header.
  - On a narrow workspace, only one panel is visible at a time.
  - The narrow presentation provides tabs identifying the panels and supports horizontal swipe navigation. Previous/next controls in the mockup are additional demonstration/accessibility controls, not a requirement to add prominent navigation buttons to the production design.
- **Shared behavior:** The same workspace structure and panel content are used at every width. Responsive behavior belongs to a shared workspace shell/layout system, not separate desktop and mobile workspace implementations.

The number of panels is a workspace-level decision. Do not create extra panels just to make the layout uniform. A workspace should use one panel when its content belongs together and benefits from the full available area. Use two when the content has a meaningful separation and both areas are useful side by side on wide screens.

## Responsive behavior and sizing

- Determine the layout from the actual width available to the workspace, not only the device viewport width. A workspace can be narrow inside a desktop split view or side panel.
- The header stays in the shared header position and does not become a swipeable panel.
- The content area uses the full remaining space below the header.
- At wide widths, a two-panel workspace displays both panels together. Their relative widths may be configured where content needs justify it, but both belong to the same shared layout model.
- At narrow widths, a two-panel workspace displays one panel at a time with a clear indication of the active panel and the available alternate panel.
- Swiping left/right and selecting a tab change the active panel. The user must also be able to navigate without a touch gesture, such as by selecting the panel tab or using keyboard-accessible controls.
- Switching panels must preserve panel state and user-entered values. Do not destroy and recreate panel content simply because the user changed tabs.
- Each panel manages its own internal scrolling when its content exceeds the available height. The overall workspace should not become a stack of independently scrolling page regions.
- The header and any truly persistent workspace-level controls remain available when switching panels.
- Avoid duplicate controls or status information. In particular, Auto Run's overall job progress belongs in Activity Center. Do not add a second progress bar or duplicate job-level percentage inside the Auto Run workspace.

The exact responsive breakpoint, panel proportions, transition animation, and final tab styling remain implementation/design details to verify against the real application shell and available workspace dimensions. The prototype's preview widths and threshold are illustrative, not approved production constants.

## Stable identity and configuration

Use stable IDs for the shared header and each panel. IDs are identifiers, not display labels. Display labels may be revised without changing the identity of the underlying element.

The mockup demonstrates these IDs:

| Workspace | Panel 1 | Panel 2 |
|---|---|---|
| Auto Run | `current-comic` | `identification-stages` |
| Identify | `identify-comic` | `identify-candidates` |
| Bulk Edit | `bulk-fields` | `bulk-selection` |
| Rename | `rename-preview` | None, one panel fills the content area |
| Move | `move-destinations` | `move-options` |

These IDs are prototype examples, not final production IDs. Before production implementation, inspect the actual workspace contents and choose stable IDs that represent real, reusable content elements. Avoid encoding display order or a particular screen size into an ID.

The shared shell should receive a workspace definition that identifies its header and one or two panels. Each panel definition should provide its stable ID, display name, and content. Workspace-specific components own their content and behavior; the shared shell owns layout, responsive switching, panel navigation, and state-preserving presentation.

## Workspace-specific content decisions captured so far

### Auto Run

- The header identifies the Auto Run Workspace and retains its relevant workspace actions/context.
- The two content areas are **Current Comic** and **Identification Stages** in this simplified model.
- Current Comic contains the comic currently being processed and its identification context.
- Identification Stages communicates the per-comic stages and their states.
- Overall job progress, percentage, and job-level status remain in Activity Center. Do not duplicate the overall progress display inside this workspace.
- The existing desktop presentation should not be redesigned merely to introduce narrow-screen panel navigation. Preserve established desktop behavior unless inspection demonstrates a necessary change.

### Identify

- Keep the workspace header persistent.
- The mockup uses two conceptual areas: selected comic context and candidate/evidence review.
- Production planning must inspect the actual Identify workflow and preserve its existing stages, selection behavior, and controls. The mockup's simplified content is not a replacement specification for those details.

### Bulk Edit

- Keep the workspace header persistent.
- The mockup uses metadata fields and selected-comic/result context as two conceptual areas.
- Preserve the established metadata groups, field behavior, selection rules, validation, confirmation, progress ownership, and result handling when mapping the real workspace into the shared structure.

### Rename

- The mockup deliberately demonstrates a one-panel workspace.
- Filename configuration and per-file preview are shown together in one full-area content panel for this structural example.
- This is not a final decision that every Rename control must remain in one component. Inspect the real workflow before implementation, but do not split it into two panels unless that separation improves the workflow.

### Move

- The mockup demonstrates two conceptual panels: destination preview and move options.
- Production planning must preserve the real per-comic destination selection, path preview, refresh, validation states, confirmation warning, and operation results.

## Interaction and accessibility requirements

- Panel tabs identify their destination with readable labels, not dots alone.
- The active tab has a clear visual and programmatic selected state.
- Tabs and controls are keyboard reachable and have visible focus indicators.
- Swipe navigation must not prevent normal vertical scrolling within panel content.
- Panel changes must not unexpectedly reset scroll positions, selections, form values, or other local state.
- One-panel workspaces should not show empty tabs, pager indicators, or inactive navigation controls.
- If a workspace changes between one and two panels due to a legitimate state transition, the shell should update cleanly and keep focus in a sensible location.
- Respect reduced-motion preferences if transitions are added.

## Production migration guidance

Do not copy the mockup's HTML/CSS wholesale into the application. First perform a workspace-by-workspace implementation review:

1. Inspect the current production header and content structure for Auto Run, Identify, Bulk Edit, Rename, and Move, including their frontend components, shared state, APIs, storage interactions, and operation lifecycle.
2. Inventory the actual header actions and content elements for each workspace. Record which content belongs in panel one or panel two, and identify any workspace that should remain one-panel.
3. Identify existing shared workspace primitives, including the reusable panel styling introduced for Auto Run. Determine what can be extended and what should be replaced. Do not create a parallel responsive framework if the existing shared shell can be evolved safely.
4. Define the shared workspace shell and panel contract. Keep workspace-specific business logic in the workspace components and shared responsive behavior in one place.
5. Use stable IDs and declarative one-panel/two-panel definitions. Keep the header outside the swipeable panel region.
6. Base the wide/narrow transition on measured workspace container width. Verify split-view, resized desktop, tablet, and phone cases.
7. Preserve all current operations, selection semantics, error handling, progress ownership, and state across panel changes. Do not move business logic into layout code.
8. Add focused regression tests for one-panel layout, two-panel wide layout, narrow tab navigation, swipe behavior, keyboard navigation, panel state preservation, and workspace-width changes. Add workspace-specific regression coverage for any behavior touched.
9. Update the relevant project architecture/decision documentation and roadmap in the same PR as production code changes.
10. Review the complete diff and run the required frontend/backend/CI checks. Verify the rendered application at desktop and narrow widths before reporting completion.

Production implementation should be incremental and should not begin by changing all workspaces at once without a verified inventory and migration plan.

## Explicit non-goals

- Do not turn the header into a swipeable panel.
- Do not require every workspace to have two panels.
- Do not stack the two panels vertically on narrow screens as the default narrow layout.
- Do not create separate desktop and mobile versions of each workspace.
- Do not duplicate the workspace content to support the alternate layout.
- Do not use the browser/device viewport as the only responsive measurement when the workspace can be constrained by a parent layout.
- Do not move business logic, API calls, archive operations, or job lifecycle ownership into the shared layout shell.
- Do not reintroduce a second Auto Run progress display when Activity Center already owns overall progress.
- Do not treat prototype panel IDs, breakpoints, sample content, or proportions as final production decisions without reviewing the real implementation.

## Open implementation questions

These are intentionally not decided by this mockup and must be answered during production discovery:

- The exact production breakpoint based on usable workspace width.
- Whether all two-panel workspaces use equal widths or may declare a constrained ratio/minimum width.
- Whether panel tabs sit immediately below the header or use another compact treatment consistent with the app's existing design system.
- The production swipe gesture thresholds and transition behavior.
- How the shared shell handles a workspace whose second panel is conditionally unavailable.
- The final stable IDs and exact panel mapping for every real workspace.

## Prototype validation

The mockup is a standalone HTML page with no build step. Validate it by opening `index.html` in a browser and checking:

- All five workspace examples can be selected.
- Desktop shows both panels for two-panel workspaces.
- Narrow preview shows one panel at a time with tabs and swipe navigation.
- Rename uses one full-area panel and does not show panel navigation.
- Switching tabs preserves the rendered panel elements.
- The preview can be resized using the provided width presets.
