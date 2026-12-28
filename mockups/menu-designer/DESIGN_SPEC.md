# ComicForge Visual Menu Designer Specification

## 1. Purpose and boundary

The Visual Menu Designer is a development-time interactive interface recreated inside ChatGPT conversations. It is not a ComicForge feature, standalone web app, Docker service, frontend route, or production dependency.

Its purpose is to let the user visually define navigation sections and options, inspect desktop/mobile behavior, and approve a version-controlled configuration without repeatedly describing menu structure in prose.

The designer must be recreated from this specification and the latest committed `menu-config.json` in a new conversation.

## 2. Source-of-truth order

When recreating or editing the designer:

1. Current GitHub `main` source and project documentation establish what ComicForge actually does.
2. `menu-config.json` establishes the latest saved menu-design baseline and clearly labels proposed behavior.
3. `ACTION_CATALOG.md` records verified action identifiers and current behavior.
4. `DECISIONS.md` records approved design rules and unresolved work.
5. Conversation requests may propose changes, but do not silently override established project decisions.

Before implementing any production navigation change, inspect the current source, relevant tests, open PRs, and project documentation. Do not assume this design package has already been implemented in the application.

## 3. Designer layout

Recreate a consistent interface with these areas:

- **Section list:** Named navigation contexts/sections, ordering, visibility and edit controls.
- **Option list:** Options belonging to the selected section, with icon, label, action, availability and ordering.
- **Properties editor:** Edit the selected section or option without requiring JSON editing.
- **Responsive settings:** Preferred desktop/mobile visible counts, overflow behavior and width-aware fitting.
- **Live preview:** Desktop and mobile previews that update when the draft changes.
- **Change summary:** Clearly distinguish saved values from unsaved edits and show additions, removals, moves and property changes.
- **Configuration actions:** Add section, add option, duplicate, remove, reorder, reset draft, import and export.

Use the same visual language and control placement each time. Keep the interface compact enough to use in a normal ChatGPT conversation. Use actual interactive controls and state, not a static screenshot.

## 4. Section model

Every section has:

- Stable unique `id`.
- Human-readable `name`.
- Short `purpose`.
- `order` among sections.
- `context` describing when the section is active.
- `optionIds` in display order, referencing canonical definitions in `optionLibrary`.
- Optional `optionOverrides` keyed by option ID for context-specific availability or presentation differences. Overrides must not redefine the action.
- `visibility` rules.
- Desktop and mobile eligibility.
- Optional active-state identifier.
- A section may reference the shared `back` option. Back returns to the previously active menu/navigation context; the active navigation context, not the option definition, determines the destination.

A section is a named navigation context, not necessarily a separate application screen. Do not recreate the retired Actions section in the approved target model; its multi-file actions belong directly in Main. The approved model uses one shared Main section plus Edit and Edit Tags contextual sections. Production has already retired the Actions context. The old Actions section remains only as historical demo code in `mockups/site/index.html`; it is not part of the approved target or production UI.

Sections must be addable, editable, reorderable and removable in the designer. Removing a section must not silently delete its options. The designer must warn about orphaned options and require an explicit resolution.

## 5. Option model

Every canonical menu option has one definition in `optionLibrary` and has:

- Stable unique `id`.
- `label`.
- `icon` (Lucide kebab-case name).
- No owning `sectionId`: a definition can be reused by multiple sections.
- `actionId`, referring to a registered action.
- No owning `order`: each section controls display order through its `optionIds` array.
- `description`.
- `visibility` or availability conditions.
- Default availability metadata; section-specific `disabledWhen` conditions belong in `sections[].optionOverrides[optionId]`.
- Desktop and mobile eligibility.
- `overflowEligible`.
- Optional `priority` for tie-breaking when space is constrained; configured section order remains the default.

Options invoke registered application actions. The designer must not create arbitrary executable code or claim that an action exists when it is not present in the verified action catalog.

The same option must invoke the same action wherever it appears, including inside More.

## 6. Adaptive navigation rules

The target design uses one shared set of option definitions for desktop and mobile. The approved Main order is Home, Edit, Auto Run, Bulk Edit, Rename, Move. Edit context is Home, Identify, Tags, Save; Edit Tags context is Back, Reject Changes, Clear All Tags, Delete XML. More is generated from overflow and displays both its icon and the visible text label.

Initial preferred visible counts:
- Wide desktop: up to 5 options.
- Mobile: up to 3 options.

These counts are preferences, not guaranteed capacities. The mockup currently applies the 5-option desktop and 3-option mobile caps and generates More for the remainder. The production implementation currently applies the five-option desktop and three-option mobile caps at the desktop/mobile breakpoint. Pixel-by-pixel container-width measurement is not implemented. More is rendered only when the ordered list exceeds the active cap, and its visible label is “More” alongside the configured icon.

Rules:
- Preserve configured order.
- A section may include one structural More marker in its ordered option references. Options before the marker form the responsive primary group; options after it are always placed in More, even when primary space remains. The marker is a placement boundary, not an option definition or action.
- Keep the active option visible when possible; if it overflows, More must indicate the active descendant.
- Put every remaining eligible option in More in its original order.
- Never duplicate an option in both the visible row and More.
- Never silently drop an eligible option.
- Recalculate when the desktop/mobile breakpoint changes. Pixel-by-pixel container-width fitting is a separately tracked enhancement and must not be claimed as implemented.
- Apply identical availability and action semantics across layouts.
- Do not maintain separately authored desktop and mobile option lists.
- Keep special contextual states, such as the Edit Tags submenu, explicit in the section/context model.
- Treat `back` as a reusable navigation action, never as a Tags-specific close action. Reuse the same option ID and action ID in any section that needs to return to its prior context; the navigation state supplies the destination.
- Settings and Activity Center are header controls in the current app, not ordinary workspace navigation options. Do not move them into More without an explicit approved decision.

The ChatGPT preview may simulate available widths and fitting. It must not imply that production width measurement has already been implemented.

## 7. Preview behavior

Provide:
- Wide desktop preview.
- Narrow desktop preview.
- Tablet preview.
- Mobile preview.
- Adjustable width or named viewport presets.
- Visible options and More contents.
- Active and disabled states.
- Context switching between configured sections.
- A clear indication of options hidden in More.

Preview clicks change preview state only. They must never invoke real ComicForge archive, API, metadata, or file operations.

## 8. Editing and validation

The designer must support:
- Add, edit, duplicate, reorder and remove sections.
- Add, edit, duplicate, reorder and remove options.
- Select icons from a known icon set.
- Select actions only from the registered action catalog.
- Edit visibility and disabled conditions using named condition identifiers.
- Configure responsive preferences.
- Undo/reset unsaved changes by reloading the last saved configuration.
- Export the complete configuration as JSON.

Validate:
- Unique IDs.
- Existing section references.
- Existing action references.
- No duplicate option IDs in a section.
- Valid ordering.
- No option orphaning.
- No option silently excluded from both layouts unless explicitly marked unavailable.
- Responsive counts are positive integers.
- Overflow is enabled when a layout may exceed its available width.

Show validation errors in the designer and prevent export of invalid configuration.

## 9. Configuration contract

Use a versioned JSON document with:
- `schemaVersion`
- `status`
- `responsiveSettings`
- `sections` containing ordered `optionIds` references and context-specific overrides
- `optionLibrary`, containing each canonical option exactly once
- `actionRegistry`, containing stable action contracts and implementation status, never executable source
- `headerControls`, referencing canonical option IDs for Activity Center and Settings
- `idAliases`, mapping retired duplicate IDs to canonical IDs during migration

A canonical option definition owns its stable ID, label, icon, action ID, description and layout eligibility. A section owns placement and context-specific conditions. The action registry owns action identity and its eventual production binding. Never duplicate option definitions to express placement in another menu. Never treat a design-contract action ID as an executable function.

Keep stable IDs across edits. Use explicit status labels to distinguish verified current behavior from proposed target behavior. Do not convert a proposal into a claim about production behavior.

## 10. GitHub workflow

The designer itself runs in ChatGPT. GitHub stores the durable specification, baseline configuration, action catalog and decisions.

Workflow:
1. Read the latest files from `mockups/menu-designer/`.
2. Recreate the designer and load the committed configuration.
3. Make edits in the interactive draft.
4. Show a before/after summary and validate the draft.
5. Export or prepare the complete updated JSON.
6. With user approval, commit the configuration and related documentation through a branch and PR.
7. If production code changes are also requested, implement those separately in the same PR where appropriate, with tests and documentation.
8. Verify CI and repository integrity. Never merge another person's PR without explicit authorization. Assistant-created PRs follow the project's established automatic-merge conditions.

A configuration change alone does not change the running application. It becomes production behavior only after an approved implementation is merged and deployed.

## 11. Conversation recreation checklist

At the start of a new conversation:
- Verify the current `main` SHA.
- Inspect open PRs and relevant outstanding work.
- Read all files in this directory.
- Inspect current production navigation source before asserting behavior.
- Recreate the same designer structure and controls.
- Load the latest committed configuration.
- Preserve existing IDs and decisions.
- Clearly label unsaved proposals.
- Ask only for genuinely missing decisions.

## 12. Production migration requirements

The production migration is implemented. Preserve these requirements for future menu-option changes:
- Preserve canonical option IDs, labels, icons and action IDs in `frontend/src/navigation/menuOptionLibrary.ts`.
- Keep presentation definitions in the frontend. Backend APIs remain responsible for domain operations and authorization.
- Bind action IDs to existing frontend handlers and backend APIs, preserving current behavior rather than reimplementing operations.
- Use one shared definition for desktop and mobile, with section references and context-specific availability overrides.
- Keep Activity Center and Settings as header controls unless explicitly approved otherwise.
- Generate More in the renderer using the agreed five-option desktop and three-option mobile caps. More includes both its icon and text label.
- Keep one production source of truth; do not recreate desktop/mobile option arrays.
- Maintain regression tests for option uniqueness, action bindings, desktop/mobile parity, ordering, and overflow.
- Update the roadmap, action catalog and technical decisions in the same PR when menu behavior changes.
- Verify all existing handlers, API calls, tests, CI and repository integrity before reporting completion.

## 13. Explicit non-goals

- No production route or UI for the designer.
- No runtime import from ComicForge.
- No Docker service or development server.
- No direct access to the user's local Docker instance.
- No real application actions from preview clicks.
- No arbitrary code execution or user-authored JavaScript callbacks.
- No automatic production changes when the user edits the preview.


### Explicit More boundary

The production library exposes a structural `MORE_MENU_MARKER` for menu arrays. It is omitted from rendering and measurement. Only options before it participate in primary-row width fitting; all eligible options after it are appended to More in their configured order. Without the marker, all options continue to participate in the existing responsive fitting algorithm.
