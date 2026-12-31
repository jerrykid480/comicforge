# Unified Comic Record and Metadata Lifecycle Migration Plan

**Status: Complete.** Phases 0 through 6 are complete. Canonical Pages/scalar normalization shipped in PRs #535 and #536. The stable per-comic record, shared edit action, unified frontend save orchestration, and removal of superseded state shipped in merged PR #537 (`6e4c829573c551bddb22f85d8c49f9769d6f2cc8`). Post-merge Application CI run [#2674](https://github.com/jerrykid480/comicforge/actions/runs/52728443644) passed all nine jobs on that exact `main` commit.
**Prepared:** 2026-12-30
**Base:** `main` at `d475115412f08513543c2373c107eee6f98c6303` for the unified record/workspace implementation.
**Related work:** PR #533 was closed without merging. Its required page-verification normalization is incorporated into this implementation, with broader canonical page rules and regression coverage.

## 1. Goal

Replace the current collection of partially overlapping inspection, draft, proposal, and workspace-specific metadata representations with one per-comic working record.

Inspection creates the record and resolves all supported sources into normalized metadata. The record retains:
- an immutable original inspection baseline, used only for comparison and display;
- one mutable current metadata value, which is the sole working truth;
- stable comic identity and the current archive path;
- operation-specific transient state only where it belongs to that comic (for example, a pending cover replacement).

Edit, Auto Run, Bulk Edit, and Save All must apply changes to that same current metadata value through one shared edit operation. They must not independently construct competing metadata states.

A save serializes the current metadata only. It must not consult old ComicInfo.xml, legacy JSON, filename parsing, or other inspection sources to restore values.

## 2. Current implementation findings

The following are verified from the current source at the base commit:

- `App.tsx` owns inspection results in `results`, selects the active comic by `activeResultPath`, and stores pending edits separately in `pendingMetadataChanges`, keyed by path.
- `PendingMetadataDraft` contains a separate string `draft`, optional `pages`, `pagesTouched`, `updates`, `seriesYear`, and cover-replacement state.
- `getIdentifyMetadata()` combines inspected metadata with the separate pending draft for identification.
- Identify match details and selected fields live in another path-keyed `identifiedMatches` store. The match details are still needed for the existing per-field Use match review UI, but should not be a second metadata truth or pending-change store.
- Individual Edit, Save All, and Bulk Edit have separate complete-payload construction paths. Auto Run starts from inspected metadata and overlays accepted proposals. Their proposal-selection semantics differ intentionally, but their resulting edits should converge through the same record update operation.
- `MetadataEditor.tsx` owns local draft and page component state, then synchronizes it outward through `onDraftChange`.
- `MetadataEditor.normalizePages()` currently creates Story page records from `pageNames` when `metadata.pages` is absent. This fabricates ComicInfo metadata and must be removed.
- The same frontend page normalizer and backend `normalize_comicinfo_pages()` are separate implementations with different behavior.
- The backend save service already requires a complete metadata payload, and Edit, Save All, and Bulk Edit use the normal JSON save endpoint. Auto Run calls the same backend save service. The backend serializer writes a fresh XML document from submitted values and post-write verification reads the newly generated XML.
- The backend save service, archive transaction, serializer, and verifier are already shared across Edit, Save All, Bulk Edit, and Auto Run (PRs #530 and #531). Do not create another backend save service or change the established archive transaction path. What remains is frontend orchestration: a shared save action accepts a comic record ID, resolves that record's current canonical metadata, and calls the existing JSON save endpoint/service. The backend continues to receive the complete metadata payload, not an ID that exists only in React state. A server-owned record store is not justified by current requirements.

## 3. Target record and lifecycle

Use one application-level record per inspected comic, keyed by a stable generated identity rather than archive path alone. The path can change after CBR-to-CBZ conversion or other path operations, while the record identity should remain stable for the current inspection/workspace lifecycle.

Conceptual shape:

```ts
type ComicRecord = {
  id: string;
  path: string;
  originalMetadata: CanonicalComicMetadata;
  metadata: CanonicalComicMetadata;
  inspection: InspectionContext;
  pendingCoverReplacement?: CoverReplacement;
};
```

This is a conceptual contract, not a demand to introduce a database table or a new backend persistence layer.

Lifecycle rules:
1. Successful inspection creates a record. All source parsing and enabled legacy conversion finish before the baseline and current metadata are initialized.
2. The baseline is immutable for the lifetime of that inspected record.
3. Every accepted user or Auto Run change updates the record's current metadata through the shared edit operation.
4. Workspace switching changes the view, not the record or its identity.
5. A successful save replaces the record's baseline with the canonical saved metadata and clears pending operation state. A failed save leaves both baseline and current metadata intact.
6. Reinspection creates a fresh baseline only after the existing unsaved-change confirmation flow is satisfied.
7. Removing a comic, completing a move, or replacing the inspection result removes or rekeys the record deliberately. CBR-to-CBZ path changes preserve the record ID.
8. Bulk operations address records by ID and update each comic independently.

## 4. Baseline comparison and field status

The baseline is required. It is not a second editable metadata source.

Calculate status from `originalMetadata` and `metadata` on demand:
- Normal: canonical current value equals canonical baseline value.
- Green: baseline value is empty and current value is populated.
- Amber: baseline value is populated and current value differs, including an explicit clear.
- If both are empty, status is normal.

Use one shared comparison function for text fields, hidden fields such as Official Series, page metadata, pencil indicators, and row-level pending status where applicable. Do not persist per-field colors, change-origin flags, or a second dirty map. Compare canonical values with field-appropriate semantics, not display strings.

After successful save, baseline becomes the saved canonical state, so statuses return to normal. On save failure, retain the old baseline.

## 5. Canonical metadata and page rules

Create one canonical metadata contract/normalization boundary and use it for inspection output, record initialization, workspace edits, save payload construction, XML serialization, and post-write verification.

Scalar rules:
- Keep the pinned ComicInfo v2.0 schema and current ComicForge OfficialSeries extension behavior.
- Preserve meaningful `false`, zero, and literal enum value `Unknown`; do not collapse them into empty values.
- Preserve Issue Number as text because ComicInfo Number is an XML string.
- Normalize and validate types and numeric constraints once, using the existing metadata contract and pinned XSD as authority.
- Keep read-only extension fields out of ordinary writable metadata unless existing product behavior explicitly requires otherwise.
- Distinguish missing/unspecified values from explicit user clearing where the record/update contract needs that distinction.

Pages rules:
- Pages are a complete list value. Replacing Pages replaces the whole list; never merge old page entries into a new list.
- Inspection builds the ComicTagger-compatible default Page list from naturally sorted archive image entries. Existing Page records remain in archive-image order; missing archive image records are appended in that order. If no existing FrontCover is present, the first displayed page is marked FrontCover. A default record whose initial display index conflicts with an existing Page receives the next unused display index so canonical Image indexes remain unique.
- The generated list is stored in the canonical ComicRecord as both current and original metadata, so inspection alone does not create a pending edit. Archive directory records are sufficient; inspection does not extract page image payloads or generate thumbnails.
- ComicInfo Page element order identifies archive-image order. Each Page's unique non-negative integer Image value is its display order. The frontend displays rows sorted by Image and changes Image values when reordered, without moving the underlying Page records.
- A user edit replaces the complete Pages list. An explicitly empty list remains distinct from an absent/unmodified list under the existing save contract.
- Do not force PageCount to equal the number of Pages.
- Normalize page records once in the backend canonicalizer: unique non-negative integer Image display index; canonical Type tokens from the pinned XSD; preserve meaningful optional DoublePage and image dimensions/size, including false and zero; omit empty optional Key and Bookmark attributes; canonicalize whitespace in Type before validation. Inspection, serialization, and post-write verification use this canonical representation. The frontend retains the inspected page list without a second semantic normalizer.
- Respect the pinned XSD defaults when comparing parsed XML and canonical records: Type=Story, DoublePage=false, ImageSize=0, Key/Bookmark empty, and ImageWidth/ImageHeight=-1. The canonical record includes the semantic defaults (except blank Key/Bookmark, which remain omitted); the serializer may omit attributes whose omission has the same schema-defined meaning. Serializer and verifier must use the same canonical representation.
- Keep the XSD-pinned behavior, including the distinction between the v2.0 Deleted token and documentation prose that may say Delete.

## 6. Shared edit action

Introduce one record-level update operation, conceptually `applyComicEdit(recordId, change)`.

It must:
- accept scalar field updates and explicit clears;
- replace the complete Pages list when Pages is changed;
- preserve unrelated fields and pending cover state;
- apply only accepted Auto Run proposal fields;
- support manual edits without Auto Run's non-empty-only proposal restrictions;
- normalize and validate changes through the canonical metadata contract;
- update the same record used by every workspace;
- expose one consistent dirty/status result derived from baseline comparison.

Auto Run may keep its existing identification comparison and proposal-selection logic to decide which values to propose. Once a proposal is accepted, its values must be passed to the shared edit operation. Do not make Auto Run's no-op detection or proposal overlay rules the generic edit behavior.

## 7. Save flow

The shared save action accepts a record ID, resolves the record's current canonical metadata, and sends a complete payload through the existing save endpoint. The backend remains responsible for archive transactions and fresh XML serialization.

Preserve the established contract:
- no save-time read of old XML values;
- no legacy JSON or filename fallback at save time;
- explicit clears remain cleared;
- all hidden and inactive-tab fields are included;
- Pages null, empty, and populated remain distinct;
- post-write verification reads only newly generated XML;
- cover replacement uses the same current metadata record;
- CBR conversion preserves the record identity while updating its path.

Only after the backend confirms a successful archive installation and returns the new inspection should the frontend rebase the baseline and clear pending state.

## 8. Migration phases and removal of old systems

This is a replacement, not a permanent compatibility layer. Do not leave old stores or builders running beside the new record model.

### Phase 0: inventory and freeze the contract
- [x] Recheck PR #533, current main, docs, all open PRs, and CI before coding. PR #533 was closed without merging; the migration plan was merged in PR #534; main is based on merge commit `f46d9f18527f55baa22158a26d341b66612ca142`.
- [x] Trace every read/write/removal path for inspection results, pending drafts, Auto Run proposals, Bulk Edit, Save All, cover replacement, save success/failure, reinspection, move, CBR conversion, and file removal.
- [x] Record exact call sites and tests for each state owner.
- [x] Finalize absent-vs-empty Pages semantics and the frontend/backend save boundary before implementation.

### Phase 1: canonical metadata normalization
- [x] Add the backend canonical Pages normalizer and use it for ComicInfo inspection, serialization, and post-write verification, including XSD page defaults (Story, false, 0, and -1 dimensions).
- [x] Remove frontend page-name-to-Story fabrication and the duplicate frontend page normalizer.
- [x] Add backend normalization, save-verification, and browser regressions for absent Pages, empty Type, whitespace Type, empty Key/Bookmark, false, and zero.
- [x] Add one backend scalar-and-pages canonicalization boundary used by inspection, serialization, and post-write verification.
- [x] Cover numeric formatting, blank values, enum validation, false/zero preservation, and repeated normalization with focused regression tests.
- [x] Keep frontend editor values in the record without introducing a second semantic normalizer; submit the complete current record through the backend canonicalizer.
- [x] Keep archive page-name storage solely for archive UI behavior.
- [x] Normalize empty Key/Bookmark, Type whitespace, and schema defaults consistently.
- [x] Make serializer and verifier compare the same canonical page values.
- [x] Retain PR #533's empty-Type regression in the expanded API save-verification test.

### Phase 2: introduce the per-comic record
- [x] Create records from inspection results with stable IDs, immutable baseline, mutable current metadata, and metadata-free inspection context.
- [x] Preserve path as mutable archive location while record ID remains stable across rename and successful CBR-to-CBZ conversion.
- [x] Create a new record on reinspection after the existing unsaved-change confirmation; remove records with their comic when files are removed or moved.
- [x] Keep baseline/current metadata together and derive pending state from their comparison, including series year and staged cover replacement.
- [x] Keep the record in application state; no database table or backend session store is required.
- [x] Use record IDs for all edit, update, and save actions. Retain the current archive path as the Selected Files and active-view locator and for filesystem/API operations; it is not a metadata state key.

### Phase 3: route all changes through one edit operation
- [x] Make MetadataEditor controlled by the record. Remove its local metadata draft and page ownership, retaining only transient UI state such as tabs, dialogs, and preview URLs.
- [x] Route manual scalar edits, explicit clears, and complete Pages replacements through the shared `applyComicEdit()` operation.
- [x] Route accepted Auto Run Dry Run proposals through the same edit operation while preserving Auto Run's separate proposal/no-op decisions.
- [x] Route Bulk Edit changes through the same edit operation for each record.
- [x] Keep Identify match details only for Use match controls, not as a second metadata or dirty-state store.
- [x] Preserve the Auto Run Changes label as Auto Run-only UI state.

### Phase 4: switch display and save to the record
- [x] Derive field colors, hidden Official Series pencil color, row highlights, and pending counts from baseline/current comparison.
- [x] Remove the path-keyed pending metadata map and `PendingMetadataDraft` as working state.
- [x] Replace the Edit, Save All, and Bulk Edit payload builders with one `buildComicSavePayload()` adapter.
- [x] Use one `saveComicRecordById()` frontend orchestrator for individual save, Save All, save-before-select, and Bulk Edit. It resolves the current record and calls the existing JSON or cover-save endpoint.
- [x] Reuse the existing backend save service, archive transaction, serializer, and verifier from PRs #530 and #531. Auto Run's normal server job continues to call that same backend service; its accepted Dry Run proposals use the shared frontend record action.

### Phase 5: delete superseded state and paths
- [x] Delete `pendingMetadataChanges` and its path-keyed lifecycle/update/cleanup helpers.
- [x] Delete `PendingMetadataDraft`, including the separate draft, pagesTouched, and duplicate updates representations.
- [x] Delete MetadataEditor's draft synchronization callbacks/effects and make the fields/pages controlled by the record.
- [x] Delete separate dirty state and derive all pending/highlight state from the record.
- [x] Delete duplicate Edit, Save All, and Bulk Edit complete-payload builders.
- [x] Keep the duplicate frontend Pages normalizer and filename-to-Story fallback removed by PR #535.
- [x] Remove stale types, props, imports, and callbacks belonging only to the replaced model.

Do not delete:
- Identify candidate/match details required by Use match;
- Auto Run's proposal/no-op comparison logic;
- archive page-name storage used for archive UI, cover selection, and previews;
- the shared backend save endpoint, transaction services, serializer, or post-write verifier;
- the inspection-time legacy conversion path;
- the Auto Run-only Changes label and job history.

Use repository-wide search and call-graph review to prove each removed symbol has no remaining callers. Do not retain deprecated wrappers, fallback branches, duplicate stores, or migration shims unless a concrete external compatibility contract is found.

### Phase 6: verification and project records
- [x] Run focused canonicalization, record lifecycle, and workspace tests first.
- [x] Run full backend, frontend, browser, and full-stack suites.
- [x] Inspect complete diffs and CI failure traces. Fix root causes and add regression coverage, not assertion-only patches.
- [x] Verify repository integrity, Compose, branding, Docker build, and required workflows.
- [x] Update Decisions, Project Status, Roadmap, Code Review, and this plan in the documentation follow-up PR.
- [x] Merge only after all project merge conditions pass. Verify main SHA, post-merge workflows, and repository integrity.

## 9. Required regression matrix

Tests must prove:
- inspection initializes baseline and current metadata identically after normalization;
- baseline never changes during unsaved edits or workspace switching;
- green, amber, and normal status including explicit clears and hidden Official Series;
- manual Edit, accepted Auto Run proposals, Bulk Edit, and Save All produce the same canonical record shape;
- one comic's edits never affect another comic;
- Auto Run proposal rejection clears only the intended comic's accepted changes;
- Pages absent stays absent through Edit, Auto Run, Bulk Edit, Save All, and save;
- populated Pages are preserved when unrelated scalar fields change;
- explicitly cleared Pages remain empty;
- archive image names never generate ComicInfo Page entries;
- complete page-list replacement does not merge old entries;
- empty Key/Bookmark omission, Type normalization, XSD defaults, and meaningful false/zero values;
- PageCount remains independent of Pages length;
- successful save rebases baseline; failed save retains pending state and baseline;
- CBR-to-CBZ path change preserves record identity;
- move/removal/reinspection clean up or rekey the correct record;
- old XML/legacy sources cannot restore values during save;
- all superseded state/builders are removed, not merely bypassed.

## 10. Acceptance criteria

The migration is complete only when there is one per-comic current metadata record, one immutable inspection baseline, one shared update action, one canonical normalization contract, one shared frontend save orchestrator and save-payload adapter, and all workspaces use them. The existing shared backend save service, archive transaction, serializer, and verifier from PRs #530 and #531 are retained and reused, not recreated. The old pending draft store, duplicate payload builders, and duplicate page normalizers are deleted. No old-source metadata fallback exists at save time. Required CI and repository integrity checks pass, and project documentation accurately reflects the merged implementation.


## Phase 1 scalar normalization follow-up

The backend now exposes `normalize_comicinfo_metadata()` as the shared scalar-and-Pages canonicalization boundary. XML inspection normalizes parsed values through it, serialization normalizes the complete submitted values through it before writing, and post-write verification normalizes expected values through the same function before comparing them with the canonical inspection result.

Scalar normalization trims outer whitespace, represents blank values as null, canonicalizes constrained integer fields to decimal integer strings, validates enumerations and community-rating constraints, and preserves text identifiers such as Issue Number exactly (including leading zeros). False and zero remain meaningful values. The existing ComicInfo v2.0 page canonicalizer remains the only page-record normalizer.

Regression coverage checks repeat normalization, inspection normalization, save-verification normalization, and invalid scalar rejection. Frontend scalar editing remains a separate pending record-migration concern; this phase does not claim cross-language normalization is complete.


**Inspection compatibility rule:** The canonicalizer has one normalization implementation with two validation policies. Inspection canonicalizes values without rejecting invalid scalar enum/numeric text, allowing the existing schema validator to report invalid embedded metadata while keeping it visible. Serialization and post-write verification use strict validation. This preserves the existing inspection diagnostic contract and avoids a second semantic normalizer.


## Phase 2-5 implementation review, PR #537

The current implementation stores each successful inspection as a `ComicRecord` with a stable generated ID, metadata-free inspection context, immutable `originalMetadata`, mutable `metadata`, `seriesYear`, and optional replacement cover File. Inspection metadata is not retained as a second editable source. Archive page names remain in the existing page-name store and are not copied into ComicInfo Pages.

The shared `applyComicEdit()` operation is used by the controlled MetadataEditor, Auto Run Dry Run proposal application, and Bulk Edit. Bulk Edit immediately passes the updated record snapshot to the shared `saveComicRecordById()` orchestrator. Individual Save, Save All, and save-before-select use that same orchestrator. `buildComicSavePayload()` builds the complete payload only from current record metadata, retaining explicit clears, null Pages, populated Pages, false, and zero. The existing backend save services and archive transaction are unchanged.

Pending state and field status are derived from baseline/current comparison. Successful save and inspection-time repair rebase the baseline from the returned inspection; failed save leaves the current record unchanged. Rename updates the path while preserving ID, CBR-to-CBZ save rebases under the new path while preserving ID, and reinspection/removal/move replace or remove the record as appropriate.

The PR adds unit coverage for stable identity, baseline/current separation, filename-derived green values, whole-list Pages replacement, field status, product-note normalization, series-year dirty state, complete payload construction, explicit clears, false/zero, and successful rebase. Playwright coverage adds Save All through the shared orchestrator; existing cross-workspace Auto Run/Edit, Bulk Edit, cover replacement, save-before-select, and workspace-lock regressions continue to exercise the migrated flows.

**Verification:** PR #537 merged as `6e4c829573c551bddb22f85d8c49f9769d6f2cc8`. Post-merge Application CI run [#2674](https://github.com/jerrykid480/comicforge/actions/runs/52728443644) completed successfully on that exact `main` SHA. All nine jobs passed, including backend tests, frontend build/unit/browser/full-stack integration, repository integrity, branding, Compose validation, and Docker build/publish.


**PR #537 CI root-cause correction:** The initial Application CI failure was not caused by the record architecture. `frontend/package.json` had lost its dependency declarations while the lockfile remained unchanged, so CI's `npm ci` did not install React or the frontend build toolchain. The declarations are restored. The CI log also identified a UUID template-literal inference mismatch on the rebase ID parameter, now explicitly typed as `string`. The complete Application CI run must pass on the corrected head.


**Editor record boundary correction:** MetadataEditor consumes the baseline/current comparison view only. It must not construct a fake full ComicRecord without inspection context. Shared status helpers accept a narrow `ComicRecordComparison` shape; the application remains the sole owner of the complete record. Auto Run's optional metadata series-year fallback is converted to a string before being passed as a snapshot.


**Editor cleanup regression review:** The comparison-view refactor also removes the unused `recordId` prop from MetadataEditor's parameter destructuring. The full CI build caught this stale prop reference after the type and call site had already been removed.


**Shared save side effects:** Successful cover replacement invalidates the active cover preview within the common frontend save orchestrator. Individual Save, Save All, and save-before-select therefore share the same post-save refresh behavior. A Playwright regression verifies the Save All path.


**Series year save rule:** The record's current `seriesYear` is the sole save value. Identify match context is proposal context only and must never be consulted as a fallback during save. This prevents stale match data from restoring a cleared or rejected series year.


**Record-ID mutation boundary:** The App-level shared edit action accepts a stable record ID and a change object. MetadataEditor binds to the active record ID; Bulk Edit passes its selected record ID; Auto Run resolves its path-based callback to a record ID before applying accepted proposals. Do not maintain a second path-based metadata edit wrapper.


**Save All cover test setup:** The UI only renders Save All when at least two records have pending changes. The regression uses two pending comics and stages the cover replacement on the active second record, then verifies the shared save action refreshes that active preview.


## Phase 6 completion, 2026-12-30

The complete migration is merged and verified. The final source audit confirmed that archive paths remain only where they identify the current filesystem/API location or support selection and view-only lookup. Auto Run's path-based completion callbacks resolve the current record before applying metadata edits; edit and save mutations operate on stable record IDs. These remaining path references are not a parallel metadata state model and do not require migration to record IDs.

Post-merge Application CI run #2674 passed all nine jobs on `main` at `6e4c829573c551bddb22f85d8c49f9769d6f2cc8`. Phases 0 through 6 are complete. No additional implementation work is outstanding within this migration plan.

## Auto Run uses the inspected ComicRecord snapshot, 2026-12-30

**Approved behavior:** Archive metadata inspection occurs when a comic is opened or added to the file list. After that, Edit, Auto Run, and Bulk Edit use the same ComicRecord current metadata. Auto Run must not inspect the archive again to establish a metadata baseline, including at job submission, worker execution, or retry.

**Implementation:** Initial inspection captures a lightweight archive fingerprint alongside its metadata and inspection context. Auto Run submission persists the current record metadata, series year, metadata source, filename-derived field list, and inspection-time fingerprint. The API checks the fingerprint under the archive write lock and rejects a stale record instead of replacing its snapshot. The worker uses that persisted snapshot for identification, comparisons, and the complete save payload. It checks the fingerprint before processing and again before writing, but never reads archive metadata to rebuild the record. Retry reuses the original snapshot and fingerprint. If the archive changed, retry is rejected and the comic must be reopened or re-added to establish a new record.

**Post-save behavior remains intentional:** The shared save service verifies the newly written XML and archive, then returns the updated inspection and fingerprint. The frontend rebases the existing ComicRecord from that verified saved result while preserving its stable ID. This is output verification and rebase, not a second inspection of the old metadata source.

**Regression coverage:** Auto Run processor tests reject any archive inspection and verify record metadata is used. Job API tests verify submission and retry preserve the same snapshot, validate fingerprints under the archive write lock, and reject changed archives without reinspection. The initial inspection fingerprint and post-save fingerprint keep subsequent Auto Run operations tied to the current verified archive.


## Browser compatibility: ComicRecord ID generation, 2026-12-30

**Root cause:** Opening files or directories creates a ComicRecord. Its default ID argument called `globalThis.crypto.randomUUID()` directly. That method is unavailable in some browser contexts, notably contexts that do not meet the Secure Context requirements, so the call threw before the inspection results could be added to the workspace.

**Correction:** Prefer `crypto.randomUUID()` when available, otherwise generate a UUID-shaped ID with `crypto.getRandomValues()`. Retain a timestamp/counter/random fallback for environments without the Web Crypto API. Record identity remains frontend-only and does not change the metadata or save contracts.

**Regression coverage:** Exercise record creation with `randomUUID` absent but `getRandomValues` available, and with the Web Crypto API unavailable. Verify IDs are valid and distinct. The fix does not alter file or directory browsing behavior.


## Auto Run recovery proposal ordering, 2026-12-30

**Root cause:** Job recovery can inspect and restore records when the workspace currently has no results. The restore callback schedules `setResults(restored)` and returns. `syncJob()` then replays saved Dry Run proposals immediately, before React commits that state update. The path-to-record lookup therefore sees no record and drops the proposal, while the Auto Run status can still report `Changes`.

**Correction:** App keeps a synchronous ref synchronized with the current inspection results. Recovery publishes the restored array to the ref before scheduling the React state update. Shared record lookup and record-ID edit resolution read that ref, so proposal replay sees the newly restored ComicRecord without timers, duplicate state, or a second metadata model.

**Coverage note:** The existing browser workflow verifies ordinary Dry Run proposal application, shared pending state, and editor field indicators. A dedicated recovered-job browser regression is still outstanding and must be added before claiming this specific recovery path is independently regression-tested.


## Pages tab behavior and approved UI follow-up, 2026-12-30

**Existing behavior to preserve:** Users are not required to create, edit, or manage ComicInfo Page tags during normal editing. The Technical & Pages tab already keeps the page-level fields section collapsed by default. If page records exist in ComicInfo metadata, users can expand the section to view and edit those existing records. If no page records exist, archive image names are not converted into Page tags. Saving unrelated metadata does not create Page records.

**Approved UI direction for future Pages work:**
- Keep the existing Technical & Pages tab and its current overall layout.
- Keep page-level fields collapsed by default.
- Keep Page-tag management optional. Do not add a required step, prompt, warning, or workflow gate that makes users manage Page tags during ordinary editing.
- Preserve the current simple workflow for users who do not use Page tags.
- Any later enhancement should make optional page-level editing more complete, including a considered way to add or remove Page records, without changing the complete-list replacement and absent-versus-empty save rules.
- Do not add page thumbnails or extra metadata clutter as part of this follow-up unless separately justified and approved.

**Scope and status:** The no-required-Page-tags principle is already implemented behavior, not a new coding task. The UI follow-up is a documented future consideration only. No Pages UI implementation is authorized by this note. Defer it until the user has tested the current application and any immediate issues have been addressed.

## Shared ComicRecord comparison implementation, 2026-12-30

**Status: Implemented in the shared comparison follow-up PR.** This is a focused consistency follow-up after completion of the unified ComicRecord migration, not a redesign of the record or save architecture.

`compareComicRecord()` in `frontend/src/shared/comicRecord.ts` returns changed writable scalar fields, newly populated fields, Pages-changed state, metadata-pending state, staged-cover state, and overall pending state. It uses the canonical metadata field contract's `read_only_extension` flag to determine which scalar fields are serialized. This includes read-only `PageCount` and `OfficialSeries`, excludes `gtin` and `story_arc_number`, excludes Series Year, and includes publication Year. Pages are compared as a complete list. A staged cover is tracked separately and contributes to overall pending archive state.

App calculates the comparison for each record and uses it for file-row highlighting, pending counts, Save/Save All eligibility, and operation guards. MetadataEditor receives the same result for field colors, tab indicators, and change counts. Its duplicated baseline/current dirty-state calculations have been removed.

**Confirmed workflow behavior:**
- Rename and Move continue to require pending changes to be saved or rejected before proceeding. This includes cover-only changes, so the archive is in its final saved state before either filesystem operation. No automatic save is introduced.
- There is no save-before-switch workflow.
- Bulk Edit can select and open with pending Edit changes. It does not require saving or rejecting those changes first. Bulk Edit applies its edits to the current ComicRecord and the shared complete save payload preserves the current record state.
- Auto Run's backend proposal/no-op comparison remains separate. Accepted proposals update the existing ComicRecord and the shared frontend comparison determines pending state.

**Regression coverage:** Unit tests cover serialized and excluded fields, PageCount, OfficialSeries, publication Year, Series Year exclusion, explicit clears, Pages, new-value classification, and cover-only pending state. Playwright coverage verifies that Select All in Bulk Edit includes comics with pending Edit changes without showing the save-before-select dialog. Existing Rename and Move save-before-select coverage remains.

**Verification:** The implementation PR's CI and post-merge verification results must be recorded here before claiming completion.


## Cover replacement tab indicator exception, 2026-12-30

The Replace Cover control is part of the existing **Technical & Pages** tab. A staged cover replacement therefore activates that tab's green pending-change dot as a specific exception to the normal XML-persisted-field indicator rule. The condition is XML/Pages changes OR staged cover replacement; it does not replace or mutate the XML comparison result. When the cover is removed or saved, its contribution becomes false, but the dot remains if XML/Pages changes still exist. Overall pending archive state, save behavior, and Rename/Move guards are unchanged. Browser regression coverage checks cover-only dot activation and clearing, plus persistence of the dot when an XML field on the same tab remains changed.


## Mobile landscape viewport sizing follow-up

The desktop workspace shell now tracks the browser's visible viewport using `window.visualViewport.height` when available. Window resize, orientation change, and VisualViewport resize/scroll events refresh the CSS viewport-height variable. This supplements the prior flex/min-height correction and is specifically intended to handle browser chrome changes on mobile landscape. A browser regression checks visible-height equality and bottom alignment, rather than only asserting that the columns do not overflow their parent.
