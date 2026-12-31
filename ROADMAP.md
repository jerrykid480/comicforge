## Mobile Rename formatter layout regression, 2026-12-31

**Fix included in the OfficialSeries rename follow-up PR, pending CI verification.** On narrow mobile layouts, the additional filename token wraps the token row and places the Done action in the mobile navigation's hit area. The mobile navigation uses z-index 55, above the generic dialog backdrop at z-index 20. Set the Rename formatter backdrop to z-index 60 so it overlays the navigation. Retain browser coverage for opening and closing the formatter at mobile width.

## OfficialSeries filename token, 2026-12-31

**Implemented in the current follow-up PR, pending CI verification.** Add `{officialseries}` as an optional filename field sourced from the saved `OfficialSeries` ComicInfo extension. Expose it in both Settings and the per-rename formatter, and keep formatting, cleanup, validation, preview, and apply in the existing backend pipeline. The default rename format and all existing tokens remain unchanged.

**Identify workspace close control:** Use the shared icon-only X button style used elsewhere, retaining the accessible name and existing close behavior. Do not add a footer Cancel action or change Identify stage navigation.

**Selected Files status-label layout correction:** Keep the filename/details column flexible, but do not apply its flex growth to the Auto Run status label. Status labels remain fully visible and separate from the inspection checkmark at desktop and mobile widths. Preserve existing selection controls, row behavior, paging, drawer, and swipe navigation.

**Menu testing approach:** Treat menu order and placement as editable configuration, not workflow behavior. Unit tests cover canonical option metadata, unique IDs, marker validity, and generic responsive overflow semantics. Browser tests resolve an action whether it is in the primary row or More, then verify the action's behavior. Do not lock production menu order or fixed visible counts in workflow tests.

**Edit workspace menu boundary:** The Edit workspace primary row is Identify, Tags, Save. Auto Run, Bulk Edit, Rename and Move are always grouped under More through the shared structural marker. Desktop and mobile use the same centralized menu definition. No action behavior or backend contract changes.

**Bulk Edit workspace menu boundary:** Start remains in the primary row. The More marker follows Start, so Edit, Auto Run, Rename and Move are always grouped under More in that order. Desktop and mobile share the same menu definition, with no action behavior or backend contract changes.

**Rename workspace menu boundary:** Start and Refresh Preview remain in the primary row. The More marker follows Refresh Preview, so Edit, Auto Run, Bulk Edit and Move are always grouped under More in that order. Desktop and mobile share the same menu definition, with no action behavior or backend contract changes.

**Move workspace menu boundary:** Start and Refresh Preview remain in the primary row. The More marker now follows Refresh Preview, so Edit, Auto Run, Bulk Edit and Rename are always grouped under More in that order. Desktop and mobile share the same menu definition, with no action behavior or backend contract changes.

## Workspace navigation follow-up

- [x] Add dedicated Auto Run, Bulk Edit, Rename and Move menu definitions to the centralized frontend menu library.
- [x] Route shared Start and Refresh Preview actions to existing workspace handlers without changing backend contracts.
- [x] Remove duplicate embedded footer actions when the shared workspace menu owns them.
- [x] Standardize all six workspace titles and eyebrow labels.
- [x] Keep selection-driven workspace activation usable after removing redundant self-navigation options.

**PR #449 validation follow-up:** Align browser coverage with the closed-after-selection mobile drawer behavior, Back remaining available in the Tags context, and measured desktop overflow under a deliberately constrained navigation width.

**Mobile drawer discoverability and Edit-first navigation:** The mobile drawer has a labeled edge handle in both states, supports left-edge opening and drawer-close swipes, starts closed, and gives the handle a brief reduced-motion-aware first-load bounce. Edit is the initial workspace action, Home is removed from the main workspace menu, and Back returns to the main tool menu. Desktop remains side by side.

**Mobile file-selection drawer:** Small screens use an edge-mounted pull handle and left overlay drawer. Desktop retains its permanent side-by-side layout, and both layouts reuse the existing file-selection panel and state.

**Edit workspace header cleanup:** The Edit workspace header omits series, issue, publisher, and year. The workspace label remains, and comic metadata is viewed and edited in the metadata editor.

**Edit workspace cover and metadata layout:** The duplicate comic summary is removed, and the embedded cover preview is grouped with the existing five-tab metadata editor in one responsive section. Desktop places them side by side; mobile stacks them. Metadata behavior and API contracts are unchanged.

**Responsive workspace menu sizing:** The shared Main menu uses measured option widths and available navigation space instead of fixed desktop/mobile visible counts. It displays the largest ordered set that fits and moves the remainder into the labeled More menu. ResizeObserver recalculates capacity when the navigation area or button dimensions change. Backend APIs and persistence are unchanged.

**Production redesign migration, Phases 1 through 6:** Complete and merged. Phase 1 navigation/shell: PR #433. Phase 2 Home/file panel/Edit: PRs #434, #435 and #436. Phase 3 Identify: PR #437. Phase 4 shared mobile/desktop workspaces, Bulk Edit, Auto Run and Rename: PRs #438, #439 and #440. Phase 5 Activity Center retry and Settings persistence: PR #441 (`c471c378444aa0220aa9bd704ceaf4907e0560eb`). Post-merge Application CI run #2111 passed all 12 jobs.

**Production redesign migration, Phase 6 final control audit and reusable Back:** Complete in merged PR #443 (`53e36b23ec09005bd5280d33813d82cc559690c1`). Post-merge Application CI run #2119 passed all 12 jobs. PR #442's CI-gate correction and post-merge Application CI run #2117 also passed all 12 jobs. The detailed prototype-to-production handler/API map is in `docs/REDESIGN_CONTROL_AUDIT.md`. `createMenuContextHistory` implements generic previous-context navigation and is shared by menu Back and mobile browser Back. The mockup remains explicitly demo-only. Existing backend APIs, database ownership and archive-operation boundaries are preserved; no API or schema change was required.

**Rename filename editing and Official Series copy control:** Completed in merged PR #402. Per-comic filename overrides remain local to the rename preview, preserve the source archive extension, and are revalidated by the backend before apply. The Series copy icon is visible only while the Official Series editor is expanded, beside its edit pencil.

**TypeScript 7 CI compatibility correction:** Verified in merged PR #398. The focused frontend unit-test script (then named `test:matching`, now `test:unit`) uses `--ignoreConfig` for file-list compiler invocations, while the production `tsc -b` build remains project-configured. Frontend tests, production build, and post-merge Application CI run #1852 passed.

**Frontend dependency compatibility:** Completed in merged PR #398. React, React DOM, and both React type packages are aligned on major version 19. TypeScript 7 CSS side-effect imports use an ambient declaration, and focused test compilation uses `--ignoreConfig`. PR CI run #1851 and post-merge Application CI run #1852 passed all seven jobs.

**CI reliability and dependency maintenance:** Completed in merged PR #384, with the coordinated React 19 and TypeScript 7 dependency correction completed in PR #398. Weekly Dependabot updates, PR-only cancellation, job timeouts, verified SHA-pinned Actions, locked Playwright, production-build browser tests, and failure trace artifacts are in place. Repository-integrity, branding, and Compose checks remain separate. Docker image change classification and test-only build-context exclusions are implemented. Documentation-only and mockup-only changes skip backend/frontend test matrices and Docker image builds while retaining repository-integrity, classification, branding, and Compose checks.

**ComicInfo schema monitoring:** Removed at the owner's direction. No scheduled upstream schema polling or automated schema-update PRs remain. The approved production XSD, manifest, and runtime validation are retained.

**Provider cache incremental auto-vacuum:** Completed in PR #378. Fresh databases configure incremental auto-vacuum before WAL. The owner deployed the correction and verified the existing cache database was upgraded; PR #379 removes the no-longer-needed one-time VACUUM upgrade path. This does not change TTLs, size limits, or cache ownership.



**Documentation and mockups CI/Docker exclusion:** Implemented. Documentation and `mockups/`-only changes retain repository-integrity and change-classification checks; lightweight branding and Compose checks run, while backend/frontend test matrices and Docker image builds are skipped. Required aggregate Backend tests, Frontend identification tests and build, and Docker gate jobs still complete successfully so branch protection can merge docs-only PRs. `.dockerignore` excludes `mockups/` from the build context.

# ComicForge Roadmap

## Metadata save source-of-truth correction, 2026-12-29

**Implemented in merged PR #530; save-path consolidation in follow-up PR #531.** Inspection and enabled legacy conversion populate the website metadata fields from existing ComicInfo.xml and supported legacy formats. After that point, the complete editor field state is authoritative. Normal saves must not parse, merge, or fall back to old ComicInfo.xml values. The value-only serializer rebuilds a new canonical document and omits cleared fields. This applies to individual Edit, Save All, Auto Run, Bulk Edit, CBZ saves, CBR-to-CBZ conversion, and cover replacement. Legacy migration remains an inspection-time operation and continues to normalize existing values before the editor state is populated. PR #531 removes the Editor-only save-time comparison and progress-streaming path, aligning Edit with the normal save endpoint used by Bulk Edit and the shared backend service called directly by Auto Run.


## ComicVine request scheduling

**Status: Complete in merged PR #403.** A durable per-credential, per-resource rolling request budget uses the ComicTagger-observed custom-key windows of 10 requests per 10 seconds and 200 per hour. The burst value is not an official ComicVine guarantee. Reservations persist in the application database, cache/coalescing semantics and provider backoff remain intact, and wait states appear in Manual Identify and Auto Run. Regression coverage validates concurrency, restart persistence, endpoint normalization, independent credential/resource budgets, cache behavior, and failed requests. PR and post-merge Application CI passed all seven jobs. This work remains separate from cover hashing and Auto Run concurrency optimization.

## ComicVine front-cover matching

**Front-cover-only matching: Complete in merged PR #405** (`9c86ced33044b649f291b682d1eaf85debee9529`). Hash only the ComicInfo-aware front cover and compare it with the primary ComicVine issue image. Interior pages and issue-gallery variants are excluded; lower-resolution URLs are used only after download failure. Existing transformations, contrast normalization, thresholds, and saved-ID evidence behavior are preserved.

**Local front-cover fingerprint cache: Complete in merged PR #406** (`9a9e0c3493df61c5b15c584c9507b04fbef84b35`). Compact hash variants are cached in the existing bounded SQLite cache for 30 days. Keys include normalized resolved path, device/inode, file size, modification/change timestamps, and a fingerprint algorithm version. Normal filesystem changes trigger recomputation, and files changed during extraction/hashing are not cached. Only hash values are stored. Regression tests cover cache hits, file-change invalidation, mutation during hashing, and category retention. PR Application CI run [#52119454600](https://github.com/jerrykid480/comicforge/actions/runs/52119454600) passed all seven jobs, including 557 backend tests and Docker smoke test.

## Post-upgrade engineering review

**Status: Research complete. The owner approved findings 1, 2, and 6 for focused implementation, recorded in the approved improvements section below. Findings 3, 4, 5, and 7 remain research recommendations, not approved implementation work. Finding 8, the stale cover-extraction docstring, has been corrected.** The dependency/runtime PR queue is empty. The review identified a Python/Node test-runtime coverage gap, a measurable pHash kernel optimization candidate, cover-hash memory and cache scalability questions, incomplete real CBR format validation, missing full-stack browser coverage, backend dependency reproducibility concerns, and one stale cover-extraction docstring. This remains a review task, not authorization for broad rewrites or automatic implementation. The last full Application CI run #52119454600 passed all seven jobs on PR #406 application changes. Latest main run #52119923408 was documentation-only, so application jobs were skipped by design.

## Approved post-upgrade improvements, 2026-12-27

**Status: Implemented in PR #409 and verified by Application CI run #52124627079, all 10 jobs passed.** Owner approved three findings from the post-upgrade engineering review:

1. Runtime coverage: the original PR #409 matrix ran the backend suite on Python 3.11, 3.12, and 3.15; frontend build, unit tests, and mocked Playwright suite on Node 22 and 26; full-stack browser integration on Python 3.15 and Node 26. **Current CI configuration was narrowed by merged PR #512:** backend tests now run only on Python 3.15, matching the Docker runtime. Node 26 frontend coverage and the Python 3.15/Node 26 full-stack integration remain. The Node 22 leg was removed in PR #523.
2. pHash optimization: precompute the fixed DCT cosine basis while preserving the original floating-point multiplication/accumulation order and exact hash bits. Existing thresholds and identification policy remain unchanged.
3. Full-stack browser coverage: start the real FastAPI backend and production frontend preview, open a synthetic CBZ, save a metadata edit, and verify persisted ComicInfo.xml through the real API. Existing mocked Playwright workflows remain in place.

No dependency versions, ComicVine request behavior, cover-matching thresholds, archive safety limits, cache policy, or saved identity rules are changed by this work.

### Review scope

1. **Runtime and dependency compatibility:** Inspect Python backend usage for deprecated APIs, changed standard-library behavior, typing/runtime assumptions, and compatibility with the upgraded Python and Pillow versions. Review Node.js, React, TypeScript, and frontend build/test tooling for supported patterns and avoidable compatibility workarounds.
2. **Performance and resource use:** Trace representative application workflows and inspect database access, archive operations, image processing, filesystem I/O, network requests, memory use, and frontend rendering for measurable inefficiencies. Prioritize actual bottlenecks over speculative micro-optimizations.
3. **Browser and regression coverage:** Review Playwright coverage and test reliability against important user workflows. Identify meaningful gaps exposed by the upgraded browser tooling, and add tests only where they protect real behavior.
4. **Maintainability and modernization:** Identify obsolete APIs, unnecessary compatibility code, duplicated logic, and newer platform/library capabilities that offer a concrete benefit without increasing complexity or changing established behavior.
5. **Findings and implementation:** Record each finding with affected area, evidence, user impact, proposed correction, risk, and validation approach. Distinguish confirmed defects from optional improvements. Present the findings for owner review; implement only approved, worthwhile changes in focused PRs with regression tests and corresponding documentation updates.

### Review rules

- Begin only after the active dependency/runtime PR set is resolved and the current `main` branch and required CI checks are verified green.
- Establish the actual deployed/runtime versions before making compatibility claims. CI success alone does not prove production deployment behavior.
- Establish a baseline and use measurements or reproducible evidence before claiming a performance improvement.
- Preserve existing API contracts, archive safety, database ownership and transaction boundaries, identification behavior, and documented decisions unless a specific change is approved.
- Do not rewrite working code solely to use newer language or library features.
- The review itself does not authorize implementation. Each substantive change requires owner approval, a focused PR, regression coverage, complete diff review, and updated project records.
- Keep the review separate from the existing seven-phase code-consolidation proposal. It does not change the status or authorization of Phases 4-6.


**Database ownership redesign:** Completed in merged PR #373. Durable ComicVine series history and remembered Move destinations live in `/config/settings.sqlite3`; provider cache tables remain in `/config/cache/application.sqlite3`. The owner tested the fresh Docker `/config` rollout; no old-data migration was required. Jobs and Discovery remain separate.

**Manual Identify confirmation history:** Completed in merged PR #374. Stage 3 **Use this match** records the selected ComicVine series independently of ComicInfo.xml save. Unconfirmed candidates and generic issue metadata lookups do not write history.

**ComicVine cover matching:** The approved follow-up now narrows comparisons to transformations of the ComicInfo-aware front cover against the issue's primary ComicVine image. It removes interior-page hashing and gallery-image expansion, while retaining resolution failover only for download failures, contrast normalization, existing confidence thresholds, and conservative mismatch handling. Implementation and regression verification are tracked in the current PR. This supersedes the earlier expanded multi-page/gallery comparison approach from PRs #357 and #369.

**Official series search field:** Implemented and merged in PR #354. The Series-adjacent editor manages the ComicForge-owned `<OfficialSeries>` XML extension. Its icon-only copy control sits beside the Official series name label, above the input, and fills that input from the current Series value without saving. Manual Identify and Auto Run use it for ComicVine searches when nonblank, otherwise falling back to `Series`, while preserving the preferred `Series` value in identification proposals. The pinned upstream ComicInfo v2.0 XSD remains unchanged; only this recognized extension is removed from the validation copy, and unrelated unknown XML remains unsupported. The original icon-only control placement was restored in merged PR #370. The Official series editor is collapsed by default and does not carry its open state to another comic.


**Status:** Refreshed 2026-12-26 against `main` after PR #350 (`791cb518af7d0109454819bee89d206354de8337`). PR #350 post-merge Application CI run #52038031803 completed successfully.

**Workspace write-operation navigation lock:** Merged in PR #349. Post-merge Application CI run #52019974908 passed all seven jobs. The Move completion path does not wait for an unnecessary IndexedDB page-name cache migration; destination inspection rebuilds that cache. Workspace tabs, mobile navigation, and file selection are locked during archive-writing operations in Metadata Editor, Bulk Edit, Rename, and Move. Pending-draft saves and deletes are included, previews/setup remain unlocked, and the lock releases only after parent path/inspection updates. Successful saves clear only the matching comic's Identify proposal.

**Identify proposals across unsaved comics:** Implemented in PR #350. The initial browser-test selector mismatch was corrected to follow the established helper's partial accessible-name matching. Application CI run #1673 passed all seven jobs, including the identification and browser workflow regressions, frontend build, backend tests, repository integrity, configuration checks, and Docker build/publish. Each proposal and its checked/unchecked Use match field choices is keyed by comic path. Re-identification and cancellation are scoped to the active comic; rename remaps proposal keys, Move clears proposals for removed comics, and a new inspection resets the collection.

## Code consolidation and architecture review

**Status: Phases 1-6 are complete and merged (PRs #352, #371, #375, #508, #510, #514, and #515). Phase 7 is complete as a design-only item, with its approved application-database ownership implementation completed separately in PR #373.** The seven-phase code-review proposal supplied on 2026-12-26 remains recorded below for historical scope and constraints. No further Phase 7 implementation is outstanding or authorized by that design item.

### Mandatory execution rules

- Before each phase, refresh the repository state and inspect the relevant implementation, call sites, tests, current project records, and accepted/rejected decisions.
- Establish and reproduce the failure mechanism where possible. Write the failing regression test first, then implement the smallest robust correction.
- Preserve existing behavior, public API contracts, stored formats, transaction boundaries, and filesystem safety unless the phase explicitly approves a change.
- Compare reasonable approaches for correctness, reliability, performance, memory and I/O, compatibility, complexity, and maintainability.
- Run the relevant backend pytest suite and frontend build, and report the actual command output before calling a phase complete. Existing tests must continue to pass. Do not weaken or delete tests to obtain a pass.
- Review the complete diff for unintended behavior, unrelated changes, deletions, edge cases, and error handling. Update relevant project records in the same PR.
- Verify PR CI, repository integrity, merge status, and post-merge workflows before reporting completion. Never merge someone else's PR without explicit authorization. A PR created for this work may be merged only when all project merge conditions are satisfied.
- If scope, prior decisions, or behavior cannot be verified, stop and ask rather than guessing.

### Phase sequence

1. **Text normalization and matching. Completed and merged in PR #352.** Consolidate title/series and issue-number normalization in candidate ranking, identification history, identification matching, and provider code through `services/text_matching.py`. Matching keys use NFKC, case-folding, accent folding, ampersand expansion, year handling, and Unicode letter/digit tokenization. A trailing article such as "Batman, The" is moved to the front and matches "The Batman"; meaningful leading articles remain, so "The Batman" stays distinct from "Batman". Do not expand franchise-specific abbreviations such as `TMNT`; match the supplied series text using the shared normalizer only. Move history's stored identity remains deliberately conservative: trim, collapse whitespace, case-fold, and retain punctuation and words without changing stored-key semantics. Tests cover Latin, accented, CJK, Cyrillic, punctuation, articles, year suffixes, ranking/history consistency, non-Latin scoring, and shared issue-number normalization.

2. **Archive-entry rules. Completed and merged in PR #371.** Consolidate duplicated ComicInfo.xml detection, `__MACOSX` detection, image-page detection, natural page ordering, and archive member path normalization across archive inspection, CBZ writing, metadata save, legacy metadata, and cover replacement. The new `services/archive_entries.py` module owns member-path normalization, macOS metadata detection, ComicInfo entry selection, image-page selection, and the public natural-sort key. The implementation preserves existing case sensitivity, root-level `__MACOSX` handling, natural-sort ordering, and slash-normalization behavior. Tests cover helper contracts, ZIP and RAR entry protocols, inspection integration, and a source-level centralization guard. PR Application CI run #1770 and post-merge Application CI run #1771 passed all seven jobs.

3. **Database connection setup. Complete and merged in PR #375.** `services/database.py` centralizes only the genuinely common setup: `sqlite3.connect(..., timeout=30)`, `sqlite3.Row`, and `PRAGMA busy_timeout=30000`. Application, cache, Discovery, and Jobs stores delegate their common connection setup to it. Each database retains its path, schema, WAL/foreign-key/synchronous/auto-vacuum behavior, locks, connection lifetime, transaction boundaries, and migration semantics. No unified migration runner or cache invalidation change was introduced. PR and post-merge CI both passed all seven jobs.

4. **Archive lifecycle and filesystem hygiene. Complete in merged PRs #508 and #510.** Trace the complete lifecycle of temporary, staged, rollback, backup, conversion, and destination files across Metadata Editor saves and deletes, Bulk Edit, Auto Run, Rename, Move, cover replacement, legacy metadata migration, and duplicate ComicInfo repair. Bulk Edit and Auto Run must be traced through their shared metadata-save path rather than treated as independent archive writers. Identify which workflows actually create archive copies, which use same-filesystem rename/link operations, and which only update names or paths. Record every creation, ownership transfer, validation, install, rollback, and cleanup point, including interrupted/failing paths.

   - PR #508 added services/archive_transaction.py for single-archive staged installation. It preserves the original by same-directory hard link, falls back to same-directory rename when hard links are unavailable, validates the installed path, restores on validation/install failure, and retains/reports the recovery path if restoration fails. Callers retain their operation-specific validators and existing archive-write lock.
   - Preserve the original archive without copying its full contents where the filesystem supports a safe same-directory hard link or rename. Any fallback must be explicit, safe, and justified for the actual filesystem behavior. Avoid extra full-archive copies and unnecessary disk I/O.
   - Remove temporary and staged artifacts on success and ordinary failure. Retain rollback data only until final-path validation succeeds. If restoration fails, preserve the recovery artifact, report its exact path, and never describe the operation as rolled back.
   - Keep Move's existing multi-file hard-link transaction and Rename's path-rename rollback separate unless the audit proves a concrete defect. Do not force either into a single-archive helper.
   - Verify that Auto Run, Bulk Edit, and cover replacement inherit the correct cleanup behavior through their shared save paths. Check conversion backends and every staging helper for cleanup on all exits.
   - PR #510 completed the source-level inventory of app-owned hidden staging and rollback prefixes and their cleanup/recovery behavior. No mapped-folder scan or cleanup was run or required. Never automatically delete ambiguous hidden/recovery files; active operations and ambiguous recovery artifacts must be left untouched.
   - PR #508 added failure-injection tests for staging, replacement, final validation, restoration, rollback failure, and cleanup. They assert original archive bytes and filesystem contents, including absence of orphaned stage files after successful/ordinary failed operations and retention of recovery data when rollback fails. Concurrency remains covered under the existing lock.
   - Complete in PR #508: a full scan of all 49 backend production Python modules found no callers of safe_files.replace_file_atomically or sha256_file. The only references were its own three tests. The unused utility and its isolated tests were removed because the utility made an unnecessary second full-archive copy.

   **Acceptance:** Every reviewed workflow has a documented file-lifecycle map; every created artifact has a clear owner and cleanup/retention rule; successful operations leave no unnecessary temporary or rollback copies; ordinary failures leave the original archive intact and no orphaned temporary files; rollback failures retain recoverable data and report its location; no unrelated archive format, API, metadata, Move, Rename, or database behavior changes.

5. **Service/API layering. Complete in merged PR #514.** ComicVine orchestration now lives in `services/identification_engine.py`; `api/providers.py` retains HTTP routes and error mapping. Mapped-comic inspection, Rename, and Move operations live in services. Framework-independent application errors are mapped at the API boundary. Existing API responses, archive transaction differences, and distinct Manual Identify/Auto Run lifecycles are preserved.

6. **Shared application contract. Complete in this PR.** Added backend-owned `GET /api/app-contract` for the bulk limit, rename defaults/padding choices, and Auto Run job/item lifecycle values. The frontend loads the contract with a safe offline fallback and uses shared TypeScript status types. Backend settings, rename request validation, and rename execution now use one padding validator, correcting the prior API/service mismatch for padding value `1`. Both cover-cache identity paths reuse `services/file_fingerprint.py`; the local cover-cache version was advanced so old cache keys are not reused. Workspace action IDs remain centralized in the frontend menu library because they are frontend navigation behavior. OpenAPI-generated TypeScript types remain out of scope.

7. **Data-model design only.** Completed and approved. `docs/DATA_MODEL.md` records the current stores, target ownership, fresh-install bootstrap, frontend state boundaries, acceptance tests, and open questions. The separate implementation of the approved database ownership design is tracked in PR #373. No implementation of the remaining code-review phases is authorized by this item.

### Dependencies and risk notes

- Keep the order above and one PR per phase. Phase 7 is design-only. Its findings may inform later architectural work only after the owner reviews and approves them.
- Phase 1 must not alter Move's conservative stored identity. Trailing articles are repositioned before title matching; meaningful leading articles remain significant.
- The database ownership redesign in `docs/DATA_MODEL.md` is complete in PR #373. Phase 3 is complete in PR #375 and preserves those ownership boundaries. Do not add an old-data migration or change database-specific behavior.
- Phase 4 was high-risk filesystem work and is complete within the acceptance scope documented in PR #510. No exhaustive mounted/network filesystem matrix or mapped-folder cleanup is required.
- Phase 5 is the broadest layering refactor. Preserve API contracts and execution lifecycles.
- Phase 6 must follow the established backend-owned metadata-contract pattern without adopting unapproved code generation.
- Track each phase as Proposed, Approved, In Progress, or Complete. Phase 4 is Complete in PRs #508 and #510. Phase 5 is Complete in PR #514. Phase 6 is Complete in PR #515. Phase 7 is Complete as a design-only item; its approved database ownership implementation is complete in PR #373. Phase 3, shared connection setup, is separately complete in PR #375. Completing one phase does not automatically authorize unrelated follow-up work.

## Current baseline

ComicForge already includes archive browsing and inspection, ComicVine-assisted identification, ComicInfo editing, bulk editing, archive-safe saves, caching, background Auto Run processing, an Activity Center, Docker packaging.

See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the verified repository snapshot and recent merged work. See [README.md](README.md) for user-facing scope and limitations.

## Approved upcoming work

**Phase 3, database connection setup:** Completed in merged PR #375. Share only identical low-level SQLite connection defaults. Database-specific PRAGMAs, schema initialization, paths, locks, transactions, retention, and recovery behavior remain unchanged. PR and post-merge CI passed all seven jobs.

**Database ownership redesign:** Completed in merged PR #373. Application-owned schema bootstrap and moving ComicVine/Move history out of provider cache are complete. No legacy data migration, path rename, ORM, or changes to Jobs/Discovery lifecycle.


CR-005 explicit inspection metadata migration controls were completed in merged PR #277.

The CBZ copy-and-patch optimization was completed in PR #259.

Items should be added only after:
- The current behavior and code have been checked.
- The desired outcome and boundaries have been agreed with the project owner.
- Previously rejected decisions have been checked in [DECISIONS.md](DECISIONS.md).
- Dependencies and acceptance criteria are clear.

## Recently completed

**Mobile Activity Center full-screen overlay** completed in merged PR #346 (`5d777406f0707b2e06c0594680c99022ddd0dc3d`). The modal is portaled outside the sticky header and fills the mobile viewport. All seven PR checks passed; post-merge Application CI run #52001549914 is queued.

**Mobile Edit Home navigation** completed in merged PR #347 (`b0fd05caf0365c118e1d2a5adf7d62a0dfe9c0e5`). The bottom navigation now retains Home beside the editor actions, but not in the Tags submenu, which has its own Back action, so users can return to file selection without using browser Back or losing the active edit draft.

**Replace Cover modal Done action removal** completed in merged PR #347 (`b0fd05caf0365c118e1d2a5adf7d62a0dfe9c0e5`). The redundant Done button is removed while the footer status remains; users close with the existing header X, Escape, or backdrop click. Closing continues to preserve the staged replacement image until saved or explicitly removed.

**Mobile Activity Center full-screen overlay** is in progress. The sticky mobile header applies `backdrop-filter`, which traps the Activity Center fixed overlay because it is rendered inside the header. The correction portals the modal to `document.body`, gives it a full-viewport mobile layout, and adds a Playwright regression for the overlay bounds and portal placement.

**Mobile Home file-picker visibility correction** completed in merged PR #345 (`1e02866129c616717a5761b302def1c632b2666d`). The fix removes the contradictory mobile CSS hide rule and adds a Playwright regression at 390x844 verifying both controls are visible and open the correct picker. All seven PR checks and post-merge Application CI run #52000327639 passed.


**Rename Settings example parity** completed in merged PR #338 (`29780548a272e2a342f83144eb82bd4a330a225a`). Both desktop and mobile Settings examples call the backend formatter used by rename preview and apply, removing duplicate frontend formatting logic. The actual rename operation and filename rules are unchanged. Regression coverage verifies sample output, issue and volume padding, filename cleanup, unsupported tokens, and parity with an archive rename preview. PR CI run [#51986324187](https://github.com/jerrykid480/comicforge/actions/runs/51986324187) and post-merge run [#51986619190](https://github.com/jerrykid480/comicforge/actions/runs/51986619190), run #1607 and #1608, passed all seven jobs. The post-merge workflow built and published the Docker image; its push-event smoke test was skipped by design.

**Backend metadata comparison and cross-volume orchestration** completed in merged PR #336 (`3d2841974d43915b2adaf4b9fcb2dd489ffb1ba4`). Auto Run and the Metadata Editor now use one backend metadata comparison service, with the Editor retaining local immediate feedback and confirming the final write set at save time. Manual identification and Auto Run use the same backend cross-volume qualification, batch search, and selection orchestration while retaining their separate review and job lifecycles. PR Application CI run [#51984192269](https://github.com/jerrykid480/comicforge/actions/runs/51984192269) and post-merge run [#51984484611](https://github.com/jerrykid480/comicforge/actions/runs/51984484611), run #1601 and #1602, passed all seven jobs. The post-merge workflow built and published the Docker image; its push-event smoke test was skipped by design.

**Shared ComicVine identification and metadata proposal** completed in merged PR #334. Manual identification and Auto Run use one backend source of truth for series/issue selection, cross-volume qualification, metadata proposal construction, and provenance generation. The duplicate frontend TypeScript selection implementation was removed. Both workflows save through the shared archive metadata-save service while retaining separate manual-review and durable-job execution models. Successful identification saves replace the complete Notes value with exactly one new ComicForge provenance record; unmatched results and Dry Run do not write. All seven PR and post-merge Application CI jobs passed in runs [#1586](https://github.com/jerrykid480/comicforge/actions/runs/51927433671) and [#1588](https://github.com/jerrykid480/comicforge/actions/runs/51928009934).

## Work in progress


**ComicVine initial Title search preference** is complete in merged PR #330 and follow-up PR #331. Manual initial identification now sends the selected Series/Title composition as `query` and displays it in Stage 1, while retaining Title as separate matching metadata and preserving provider-query Year handling. The popover opens on hover or keyboard-visible focus and closes after the pointer leaves. The Year toggle remains removed, and Auto Run continues to use its queued preference snapshot. PR Application CI run #1560 passed all seven jobs, and post-merge run #1561 passed all seven jobs including Docker image build and publish.

**Stage 1 ComicVine result filtering** is implemented in merged PR #323, with its dedicated left-aligned filter row completed in merged PR #324. The local funnel and expanding filter input remain separate from the ComicVine provider search form. The existing Re-search action continues to contact ComicVine; the funnel control opens a separate local filter popover that filters loaded suggestions live without changing their score order or contacting the provider. The previously tagged failed-verification result remains separate and visible.

**Series-based Move** is complete in merged PR #308. It adds a separate Move work area to the existing selection workflow. Each selected comic displays the saved ComicInfo.xml Series value and its remembered destination, with a per-row folder override. Filename-derived Series values are never used. Missing XML Series requires a manual destination. Pending metadata changes use the existing save-before-selection confirmation. The backend validates all destinations under the mapped library, refuses overwrite conflicts, rolls back a partially completed batch where possible, using same-filesystem no-overwrite moves, and updates persistent destination history only after successful moves. Browser page-name metadata follows the moved archive. The feature does not modify ComicInfo.xml. PR Application CI run #1438 passed all seven jobs. Merged PR #315 clears a comic's manual folder override when it is deselected, so reselecting it restores the destination derived from saved Series and remembered history. The separate Clear override / Use saved destination row action is removed. The regression and pre-merge/post-merge Application CI runs #1460 and #1461 passed. The successful-move follow-up removes moved comics from both the active selection and the underlying Selected Files list, while retaining completed rows labeled Moved with their final paths in the Move workspace. The old source-path row is not rewritten to the destination, preventing a later click from reintroducing a stale path. The manual Choose folder fallback remains available only on active rows.

The cover replacement feature is complete, including its dedicated modal, selected-state styling, and preview refresh after a successful save. Merged PR #314 addresses the follow-up usability defect where paste required focus on the drop area, using a modal-scoped document-level listener. The stale pending-metadata warning after a successful XML + cover save was fixed in merged PR #309, with a browser regression that opens a second comic after saving.

## Completed work

- PR #326: expanded Auto Run history now uses the active workspace's status labels, and outcome count cards filter the selected run. Dry-run Changes are distinguished from Unchanged. Added Playwright coverage for filtering, clearing filters, and dry-run labels. All seven PR CI jobs and all seven post-merge Application CI jobs passed; the push-event Docker smoke test was skipped by workflow design.

- PR #325: added double-click inspection for one comic in Open Files while preserving checkbox-based multi-file inspection. The Playwright regression and all seven post-merge Application CI jobs passed in run #1499; the push-event Docker smoke test was skipped by workflow design.

- PR #320: clears transient Auto Run status labels from Selected Files when leaving the Auto Run workspace, preserving selection and Activity Center history. The Playwright regression and all seven pre-merge and post-merge CI jobs passed.
- PR #319: moved application preferences to the dedicated SQLite settings database, preserving the API contract and leaving the former runtime JSON file untouched. Pre-merge Application CI passed all seven jobs.

- PR #311: fixed stale Open Files directory listings by requesting a fresh browse snapshot on picker reopen, Refresh, and Comics root navigation, while retaining the existing snapshot for pagination. Added a Playwright regression for changing root-directory contents. PR Application CI run #1446 passed all seven jobs; post-merge run #1447 was still running at this documentation update.


- PR #298 initially exposed per-comic inspection errors through a popover. PR #300 removes that popup at the owner's direction. Failed comic rows remain unselectable and display only the red X.

- PR #295: fixed mapped-folder browsing and discovery for directory names containing spaces by emitting `%20` query encoding, improved non-JSON response diagnostics, surfaced discovery errors inside the picker, and added backend API regression coverage. All seven PR Application CI jobs passed, including the Docker smoke test. The subsequent PR #297 Docker field test confirmed that a directory containing spaces opens.

- PR #291: show a resolved saved ComicVine series as the first manual choice when its saved ID fails verification. The card is labeled Previously tagged and Failed verification, includes its cover and reason, is excluded from automatic selection and ordinary ranked candidates, and remains manually selectable. PR and post-merge Application CI runs #1349 and #1350 passed all seven jobs.

- PR #289: completed Activity Center XML create/update/delete reporting, affected comic identification, archive write/conversion method details, automatic/manual migration method reporting, and Bulk Edit method summaries. Post-merge Application CI run #1342 passed all seven jobs.
- PR #293: separated stable archive method identifiers from priority metadata, with display labels composed in Activity Center and Bulk Edit. Merged as `986db9b23c0f553c454d3e412bbc9af458170cdc`; post-merge Application CI run #1369 passed all seven jobs.

- PR #287: established the pinned Playwright browser regression suite for Auto Migration settings persistence, unsaved metadata selection protection, Bulk Edit clear-field confirmation, and rename preview/confirmation. It originally included a latest-finished Auto Run startup-recovery test, which was later removed with that feature in PR #511. Browser API responses are mocked. The suite has since expanded to cover current workspace workflows. Post-merge Application CI run #1322 passed all seven jobs.

- PR #285: report successful automatic metadata migrations in the Activity Center for selected-file and folder inspection, including affected comic counts, filenames, and migration types. Failed and no-op inspections do not create entries. Added frontend regression tests for single/multiple migrations, duplicate normalization, and no-op/failed results. All seven PR Application CI jobs passed.

- PR #283: strengthened Auto Run file fingerprints with device, inode, size, modification time, and change time at queue/retry capture, processing start, and pre-save validation. Added regression coverage for same-size replacement with preserved modification time. No archive-content hashing is performed. All seven PR Application CI jobs passed.

- PR #281: updated the inspection completion notice to say “Metadata migration completed” instead of “Metadata repair completed”.

- PR #279: three equal-width icon-over-label actions in the metadata migration popup, matching mobile bottom navigation.

- PR #278: removed the redundant Settings modal footer Close button while retaining the top-right X and existing dismissal behavior.

- PR #277: explicit inspection metadata migration controls, Off-by-default Auto Migration setting, read-only inspection previews, explicit migration actions, and migration reporting.

- PR #273: retain/display only the most recent finished Auto Run, keep active/queued jobs visible, and restore the prior Active operations progress display for running Auto Run jobs. Removed the aggregate Running/Completed/Needs attention counters.
- PR #270: consistent ComicInfo save and deletion activity display.
- PR #269: outside-image click closes the cover lightbox.
- PR #268: incremental Auto Run polling and bounded event responses.
- PR #266: universal 500-comic limit across inspection, Bulk Edit selection, rename, and Auto Run, with explicit folder truncation reporting and shared frontend/backend validation.
- PR #263: one-pass `bsdtar` CBR-to-CBZ conversion with temporary-CBZ metadata patching, validation, and the existing 7-Zip fallback. CI Docker build and smoke test passed. Real-world performance benchmarks and RAR3/RAR4 coverage remain follow-up validation.
- PR #259: CBZ ComicInfo updates, duplicate repair, and deletion use bounded copy-and-patch ZIP record compaction, preserving page payloads without decompression or recompression.

Other completed work is recorded in [CHANGELOG.md](CHANGELOG.md) and verified against merged pull requests.

## Roadmap maintenance

Update this file in the same PR that changes roadmap status or completes a tracked item. Do not silently convert suggestions, bugs noticed during unrelated work, or historical proposals into approved roadmap commitments.


The Move workflow's Activity Center result now follows Auto Run's expandable disclosure pattern: a compact Move row expands to show each moved comic and its final destination. Details remain session-only and reuse the existing activity notification lifecycle.

## CI execution efficiency

The CI optimization retains full test and integrity coverage. It caches Chromium browser binaries while keeping the existing pinned Playwright runner installation and continuing to install system dependencies on every fresh runner. PR and post-merge validation remain enabled. Docker image builds are gated separately from application tests: only Dockerfile inputs trigger an image build, while frontend/backend test-only changes still run their relevant test suites. The classifier is covered by executable positive and negative path assertions. The single-build PR smoke-test and main-branch publishing flow is unchanged. Further changes to eliminate duplicate PR/push validation are not approved without proving that branch protection, direct pushes, and Docker publishing remain equally protected.


The workspace-operation navigation lock was merged in PR #349. The corrected two-comic Move regression passed in Application CI run #1665, and post-merge Application CI run #52019974908 passed all seven jobs.


## Documentation-only CI gating

The Application CI workflow always runs repository integrity and change-classification jobs. Documentation-only changes skip the backend/frontend test matrices and Docker image build, but lightweight branding and Compose checks still run. The required aggregate Backend tests, Frontend identification tests and build, and Docker gate jobs report success after confirming their expensive matrix/build work was intentionally skipped. This keeps all six branch-protection status contexts successful without running the full application matrix for docs-only changes. Any non-documentation path, including `.github/workflows/**`, application code, dependencies, configuration, or Docker/build inputs, enables the applicable full validation path. Manual `workflow_dispatch` runs always enable full validation. The classifier includes executable assertions for representative documentation and non-documentation paths.

## ComicVine identification reliability

Implemented in PR #357:

- Added a contrast-normalized cover representation while retaining existing matching thresholds and strong-mismatch criteria.
- Made inconclusive/unavailable saved-cover comparisons neutral when the saved issue and local archive path are available. Actual strong mismatches and other identity conflicts still trigger investigation.
- Preserved XML/OfficialSeries query precedence. Filename-derived alternate searches are used only when the query itself is a filename fallback; filename parsing still fills missing fields.
- Added regression coverage for brightness washout, different covers, saved-ID verification, OfficialSeries precedence, and filename completion.

Application CI run #52050600762 passed all seven jobs, including 516 backend tests, six frontend identification tests, 33 browser tests, production build, repository integrity, Compose/branding validation, and Docker build/smoke test. Merged in PR #357 as `7e0e08fd882fa6665f3bff35dce9717cd014a2b9`; post-merge Application CI run #52051213934 passed all seven jobs.


**Phase 2, shared archive-entry rules:** Completed and merged in PR #371 (`112601ceb6f0ed83dc78a516e0e70ddc15ea0927`). PR Application CI run #1770 and post-merge Application CI run #1771 passed all seven jobs.\n
## ComicVine identification follow-up, 2026-12-27

Completed in merged PR #401 (`1c68eaa1c0f4d8a2f64d1e1762deb1f7cd51a57c`). The persistent Inspection setting `Use ComicVine name for Official Series` defaults OFF. OFF proposes the matched volume name in standard Series; ON preserves Series and proposes the matched name in OfficialSeries. OfficialSeries remains the preferred search field when populated. Manual Identify and Auto Run use the shared metadata builder, with regression coverage for both modes, Auto Run, defaults, and persistence.


## Shared responsive workspace navigation

**Initial implementation merged in PR #433; dynamic width fitting is implemented in this follow-up.** Canonical option definitions and Main ordering live in `frontend/src/navigation/menuOptionLibrary.ts`; `frontend/src/navigation/menuActionRegistry.ts` binds stable action IDs to existing frontend handlers. This follow-up replaces the original desktop/mobile option caps with measured button and container widths. The renderer fits the largest ordered prefix into the available navigation width and generates the labeled More control only for the remainder. ResizeObserver recalculates capacity as the navigation area or button dimensions change. The obsolete Actions navigation mode and file-toolbar Actions dropdown/Start button remain removed. Selecting Auto Run, Bulk Edit, Rename or Move directly activates that workspace and uses the existing file list for multi-selection. On mobile, users can select multiple comics first, then tap the active menu option again to open the tool. The existing Move interaction is preserved. Select All and Clear Selection remain limited to multi-file action workspaces. Playwright coverage verifies narrow/wide viewport fitting, resize recalculation, overflow order and existing action workflows.


## Production redesign migration

The owner approved migrating the responsive ComicForge site redesign into the production application. This is a phased UI and integration migration, not a replacement of existing backend domain services or a new database architecture. See [Production Redesign Migration](docs/REDESIGN_MIGRATION.md) for the screen-by-screen integration map, data ownership rules, phase gates, and acceptance criteria. The first implementation phase is the shared Home/Edit/action navigation with a visible-text More overflow control; subsequent phases bring each redesigned workspace into production parity while retaining the existing real APIs, persistence, archive safety, and job behavior.


## Edit navigation consolidation, 2026-12-27

PR #433 removed the duplicate Edit actions: the old detail-header toolbar and empty mount, MetadataEditor's footer Save button, the fixed mobile Save dock, and obsolete Actions dropdown styling. Save dispatches through the canonical Edit menu into MetadataEditor's existing save request and backend API path. The editor footer is passive unsaved-change status only. Playwright assertions cover absence of the retired controls. PR #433 is merged and its post-merge Application CI passed all 12 jobs.


Frontend CI follow-up resolved: Playwright navigation setup now follows the shared Edit context and multi-file selection behavior. The final PR #433 CI run passed.


Mobile browser-test setup was corrected to use the Edit context already established by `openComic()`, rather than looking for a redundant Edit button. Home visibility, Tags submenu behavior, and save-time locking remain covered. The final PR #433 CI run passed.


Live metadata-save integration coverage now targets Save in the canonical `.desktop-workspace-nav` instead of the retired detail toolbar. The real archive/API verification remains unchanged. The final PR #433 CI run passed.


## Production redesign migration, Phases 1 through 6 complete

PRs #433 through #443 are merged. PR #443's post-merge Application CI run #2119 passed all 12 jobs. The canonical frontend menu library/action registry, shared fixed-cap responsive navigation, Home/file selection and Edit presentation, inline Identify, shared desktop/mobile batch workspaces, five-tab Bulk Edit, Auto Run/Rename parity, Activity Center retry and Settings persistence are in production. The approved Move interaction remains unchanged. Post-merge Application CI runs #2111, #2117 and #2119 all passed all 12 jobs.

Phase 2 Home/Edit is complete in PRs #434 through #436. Phase 6 control audit is documented in `docs/REDESIGN_CONTROL_AUDIT.md`. PR #443 implements reusable prior-context Back navigation, including unit and Playwright regression coverage. The mockup remains demo-only.

**PR #449 navigation correction:** Align initial menu history with the Edit-first state, use the shared Back option in Edit, and return from Tags and Identify to the correct parent workspace. Keep drawer backdrop and handle browser assertions independently addressable.


**PR #449 CI follow-up:** Align active-context assertions with the actual menu model: Edit is a contextual workspace, while the main-menu Edit button is an entry action and is not active while Main is displayed. Scope desktop overflow tests to the accessible navigation element so the hidden measurement clone cannot create strict-locator ambiguity.


**PR #449 live integration CI follow-up:** Updated the full-stack browser test to match Edit-first navigation. The metadata field is available immediately after opening a comic, and Save remains in the shared Edit context menu. The test retains its live API and archive persistence checks.


## Auto Run workspace menu placement

Approved and implemented in the current follow-up: Start remains the sole primary Auto Run workspace action. Edit, Bulk Edit, Rename and Move are always grouped under More in that order. This changes menu presentation only and does not alter workspace operations or action dispatch.


## Phase 4, archive lifecycle and filesystem hygiene

**Status: Complete.** The rollback-safe single-archive installer is merged in PR #508. The source-level stale-artifact inventory and cleanup review are documented in PR #510.

Phase 4 verified that archive replacements preserve the original until the installed archive passes validation, restore the original on ordinary failure, and retain/report recovery data if restoration itself fails. Metadata save/delete, legacy migration, and duplicate ComicInfo repair use the shared installer. Bulk Edit, Auto Run, and cover replacement continue through the existing metadata-save path. Move's existing multi-file transaction and Rename's path-only rollback remain separate.

The audit traced app-owned staging and rollback artifacts and confirmed normal cleanup paths. No startup sweeper or age-based deletion was added because an old-looking rollback file may contain the only recoverable original. Cleanup failures are logged with the remaining path. No user library folders were scanned or modified.

Validation: PR #508 Application CI run #2518 passed the backend, frontend/browser, repository integrity, Compose, branding, Docker build, and Docker smoke-test jobs. The Python 3.11 backend suite reported 567 passed; Python 3.12 and 3.15 and Node 22 and 26 jobs also passed. Post-merge runs #2519 and #2521 passed. PR #510 documentation CI run #2522 passed repository integrity and all documentation-required checks.

Filesystem scope is intentionally practical: Phase 4 validates the standard CI/Docker path and safe failure handling, not every possible host or network filesystem. Move retains its documented same-filesystem hard-link requirement. Deployments using unusual network or mounted filesystems should follow those filesystem providers' hard-link and rename guarantees. No broader compatibility guarantee is made.


## Phase 5 implementation, 2026-12-29

**Status: Complete in merged PR #514.** The implementation was developed from `main` commit `0efa7c248842e2bc4403bcd543841ab5df461c95` on branch `refactor/phase-5-service-boundaries`.

The approved scope is limited to extracting ComicVine identification orchestration, mapped-comic inspection, Rename, and Move operations into service modules; removing FastAPI dependencies from the affected services; preserving API contracts and existing execution/transaction lifecycles; adding boundary and regression tests; and updating the architecture and project records in the same PR. `api/providers.py` and `api/files.py` remain API route modules. This phase does not authorize a generic filesystem framework, a database redesign, frontend redesign, or changes to matching thresholds and archive semantics.

**Verification:** Application CI run #2540 passed all 10 jobs. Backend: 567 passed on Python 3.15. Frontend identification/unit and Playwright browser tests passed on Node 22 and 26; the full-stack browser integration passed on Node 26. Repository integrity, Compose configuration, branding validation, Docker image build, and Docker smoke test all passed.


## Phase 6, shared application contract, 2026-12-29

**Status: Complete in merged PR #515.** The backend-owned GET /api/app-contract now supplies the 500-item limit, Rename defaults and allowed padding values, and Auto Run job/item status sets. The frontend uses a typed contract loader with an offline startup fallback. Rename settings, API request validation, and service execution share the same padding validator; padding value 1 is rejected consistently. Cover-preview ETags and local cover-hash cache keys reuse services/file_fingerprint.py without reading archive contents. Workspace action IDs remain frontend-owned.

No OpenAPI generation, dependencies, database schema changes, or existing API response-shape changes were introduced. Regression tests cover contract payloads, validation boundaries, defaults, cache identity, and service/API boundaries.

**Verification:** PR Application CI #2551 passed all 10 jobs, including 579 backend tests on Python 3.15, Node 22/26 frontend and browser tests, full-stack integration, repository integrity, Compose, branding, Docker build, and Docker smoke test. Post-merge run #2552 passed all jobs; the post-merge smoke-test step was skipped by workflow design.


## Node CI runtime alignment, 2026-12-29

Frontend CI now runs the production build, identification/unit tests, mocked Playwright browser workflows, and full-stack Playwright integration once on Node 26, matching the Docker frontend build stage (`node:26-alpine`). The redundant Node 22 job was removed. No test suites or browser coverage were removed, and the Node runtime in the application image is unchanged. The Node 22 compatibility claim is no longer verified by CI; the package has no separate Node 22 support commitment.


## Auto Run Dry Run proposal review, 2026-12-30

**Implementation in #524:** Auto Run opens in Dry Run mode by default, with Normal Run available by explicit selection. Dry Run results that contain proposed metadata are restored into the existing path-keyed Identify proposal state used by Edit. The Metadata Editor presents its normal per-field **Use match** controls, retains field selections per comic, and merges selected proposal values over any existing unsaved Edit draft. Switching between workspaces and comics does not discard the proposals. The Changes status label remains a transient Auto Run workspace indicator and clears when leaving that workspace. Dry Run remains read-only. The durable job result remains in Auto Run history; the Edit proposal itself uses the existing in-session state and is not a new cross-restart persistence layer.


## Rename workspace formatter scope, 2026-12-29

The formatter opened inside the Rename workspace is temporary and applies only to the current rename job. It does not change the permanent filename format or padding preferences. Each new Rename workspace session starts from the saved defaults. Users change defaults for future jobs in Settings, under File renaming. The workspace formatter explains this distinction, and regression coverage verifies that temporary edits do not write to application settings.


## Unified pending metadata changes, 2026-12-30

Edit and Auto Run Dry Run use the same per-comic pending metadata record. A Dry Run proposal is registered immediately, so its row highlight is present on return to Edit without opening the comic. Manual edits and selected proposal values are merged while preserving unrelated draft values. Field-level green and amber coloring continues to compare proposed values with the original metadata. The Auto Run `Changes` label remains exclusive to that workspace.


## Official Series pending-change indicator

The collapsed Official Series editor's pencil icon uses the field's existing pending-value classification. New values appear green and replacements appear amber, matching the field text when expanded. This keeps changes discoverable when Official Series is hidden by default.


## Settings reload hydration follow-up, 2026-12-30

The post-merge CI trace for PR #531 showed that the settings API returned the persisted filename preferences while the Settings input rendered the contract defaults. The frontend had two competing initialization sources for the same preference state. The follow-up removes the application-contract state reset, keeps /api/settings authoritative for persisted values, and strengthens the browser regression to verify the reload response and rendered inputs. Verification is pending.


## Unified comic record and metadata lifecycle

**Status: Complete.** Phases 0 through 6 are complete. PRs #535 and #536 delivered canonical metadata normalization; PR #537 delivered the unified record and workspace edit/save migration. PR #537 merged as `6e4c829573c551bddb22f85d8c49f9769d6f2cc8`, and post-merge Application CI run [#2674](https://github.com/jerrykid480/comicforge/actions/runs/52728443644) passed all nine jobs on the exact `main` commit (2026-12-30). The migration replaced the separate inspection, pending-draft, and workspace-specific metadata representations with one stable per-comic record. It keeps an immutable normalized inspection baseline solely for green/amber/normal comparison, plus one mutable current metadata value used by Edit, accepted Auto Run proposals, Bulk Edit, Save All, and the save action.

The migration includes canonical scalar and Pages normalization, absent Pages preservation without fabricating Story entries from archive image names, whole-list page replacement, a shared record update action, consolidated frontend save orchestration using the existing backend save service, baseline rebasing only after successful save, and explicit cleanup/rekeying on reinspection, move, CBR conversion, and removal.

The plan explicitly removes the old path-keyed pending metadata store, parallel PendingMetadataDraft model, duplicate Edit/Save All/Bulk payload builders, duplicate page normalizers, and obsolete draft synchronization code after migration. Frontend save orchestration is consolidated, while the existing shared backend save service, archive transaction, serializer, and verifier from PRs #530 and #531 are retained. Identify match context, Auto Run proposal comparison, archive page-name UI support, and inspection-time legacy conversion remain.

Detailed phases, current source findings, design constraints, deletion inventory, regression matrix, and acceptance criteria: `docs/UNIFIED_COMIC_RECORD_MIGRATION_PLAN.md`.


## Unified comic record migration, Phase 1 Pages slice

**Complete in merged PR #535** (`cccec3eac5d9038b36654c30f743981340d013c9`). The backend canonical Pages normalizer is used by XML inspection, serialization, and post-write verification. It canonicalizes Type whitespace, optional Key/Bookmark values, and pinned v2.0 defaults. Missing Pages remain absent, archive image names do not fabricate ComicInfo Page records, and the closed PR #533 verification correction is included. PR CI and post-merge Application CI passed.

PR #536 completed scalar normalization and passed PR and post-merge Application CI. Merged PR #537 implements the per-comic record, shared edit action, and shared save orchestration. Post-merge Application CI run #2674 passed all nine jobs on the exact merge commit.


## Unified comic record migration, Phase 1 canonical metadata normalization

**Pages normalization:** Complete in merged PR #535. One backend Pages normalizer is used by inspection, serialization, and save verification. Missing Pages remain absent, archive image names do not fabricate ComicInfo Page records, and XSD v2.0 defaults are canonicalized.

**Scalar normalization:** Complete in merged PR #536. PR CI run #52717832435 and post-merge Application CI run #52718760114 passed. One backend `normalize_comicinfo_metadata()` boundary handles scalar values and Pages for inspection, serialization, and post-write verification. It trims outer whitespace, treats blank scalar values as null, canonicalizes constrained integer values, validates enum and decimal rules, preserves Issue Number formatting, and retains meaningful false and zero values. The per-comic record, shared edit action, and shared frontend save orchestration were subsequently completed in merged PR #537.


**Inspection compatibility correction:** Canonicalization does not make inspection reject invalid legacy metadata. The inspector must return readable values and independently report XSD compatibility. Strict scalar validation is applied when creating new XML and verifying saved values. The first PR #536 CI failure exposed this distinction; a regression now covers it.


## Unified comic record and workspace implementation, PR #537

**Implementation complete and merged in PR #537.** Each inspected comic now has one stable-ID record with immutable baseline, mutable current metadata, metadata-free inspection context, series year, and staged cover replacement. MetadataEditor is controlled by that record. Manual edits, page edits, accepted Auto Run Dry Run proposals, and Bulk Edit all use the shared record edit action.

Individual Save, Save All, save-before-select, and Bulk Edit use one frontend save orchestrator and one complete-payload adapter. Auto Run normal jobs continue using the existing backend save service. The old path-keyed pending map, PendingMetadataDraft model, editor synchronization, and duplicate Edit/Save All/Bulk payload builders are removed. Pending status and green/amber display are derived from baseline/current values. The existing backend save transaction, serializer, verifier, and API contract are retained.

Unit tests cover record lifecycle, baseline/current comparison, explicit clears, Pages replacement, series year, and complete payloads. A new Playwright test checks Save All across multiple comics. Existing cross-workspace and Bulk Edit regressions remain in the suite. PR #537 Application CI run #2671 passed the pre-merge checks. Post-merge Application CI run #2674 passed all nine jobs on `main` at merge commit `6e4c829573c551bddb22f85d8c49f9769d6f2cc8`.

**Path-lookup audit resolved:** Remaining archive paths are location identifiers for selection, filesystem/API operations, and view-only lookup. Auto Run callbacks resolve the current path to a record ID before applying edits. Metadata mutations and saves use stable record IDs.


**PR #537 CI correction:** The first Application CI run passed backend tests and repository integrity but failed frontend tests/build. Root cause was removal of `dependencies` and `devDependencies` from `frontend/package.json` while the lockfile remained unchanged, so `npm ci` did not install React or the frontend toolchain. Dependency declarations are restored. The same run exposed a TypeScript UUID-template inference issue on the record ID parameter, now explicitly typed as `string`. Await the full rerun before considering the PR verified.


**PR #537 follow-up:** The second build found an unknown series-year fallback and a partial ComicRecord constructed by MetadataEditor. Both are corrected by explicitly stringifying the metadata fallback and introducing a narrow comparison view for baseline/current status functions. This avoids manufacturing missing inspection context inside the editor. CI must verify the latest head.


**PR #537 third CI correction:** Removed the stale `recordId` destructuring left behind after MetadataEditor was changed to consume only the comparison view. The latest TypeScript build caught it. Verify the corrected head through full Application CI.


**PR #537 save orchestration follow-up:** Cover preview invalidation belongs to the shared save action, not an individual Edit caller. The orchestrator now refreshes the active preview for any successful cover replacement, including Save All and save-before-select. Playwright coverage verifies Save All refreshes the cover preview.


**PR #537 source-of-truth correction:** The save orchestrator no longer reads series year from Identify match context. Match data may propose a value, but the accepted value must be applied to the record first. JSON and cover-save requests now serialize only `record.seriesYear`, preserving explicit clears and the record's sole-source-of-truth contract.


**PR #537 edit action consolidation:** Manual Edit, Pages, accepted Auto Run proposals, Bulk Edit, and cover replacement now route through the same record-ID mutation action. Path-based Auto Run job callbacks are resolved to the record ID before the metadata update. No second path-keyed edit wrapper remains.


**PR #537 test-fixture correction:** Save All is intentionally available only with at least two pending comics. The new cover-preview regression now stages two pending records and replaces the active second comic's cover before Save All (2). The prior single-record test timed out before reaching the save action.


## Unified comic record migration, completion verification

All phases 0 through 6 are complete. The final source review confirmed that archive-path references are retained only for location-based operations and are resolved to record IDs before metadata mutation. No duplicate metadata store, edit path, or payload builder remains. PR #537 is merged and post-merge Application CI run #2674 passed all nine jobs on the exact `main` merge commit.

## Auto Run uses the inspected ComicRecord snapshot, 2026-12-30

**Approved behavior:** Archive metadata inspection occurs when a comic is opened or added to the file list. After that, Edit, Auto Run, and Bulk Edit use the same ComicRecord current metadata. Auto Run must not inspect the archive again to establish a metadata baseline, including at job submission, worker execution, or retry.

**Implementation:** Initial inspection captures a lightweight archive fingerprint alongside its metadata and inspection context. Auto Run submission persists the current record metadata, series year, metadata source, filename-derived field list, and inspection-time fingerprint. The API checks the fingerprint under the archive write lock and rejects a stale record instead of replacing its snapshot. The worker uses that persisted snapshot for identification, comparisons, and the complete save payload. It checks the fingerprint before processing and again before writing, but never reads archive metadata to rebuild the record. Retry reuses the original snapshot and fingerprint. If the archive changed, retry is rejected and the comic must be reopened or re-added to establish a new record.

**Post-save behavior remains intentional:** The shared save service verifies the newly written XML and archive, then returns the updated inspection and fingerprint. The frontend rebases the existing ComicRecord from that verified saved result while preserving its stable ID. This is output verification and rebase, not a second inspection of the old metadata source.

**Regression coverage:** Auto Run processor tests reject any archive inspection and verify record metadata is used. Job API tests verify submission and retry preserve the same snapshot, validate fingerprints under the archive write lock, and reject changed archives without reinspection. The initial inspection fingerprint and post-save fingerprint keep subsequent Auto Run operations tied to the current verified archive.


## Browser compatibility: ComicRecord ID generation, 2026-12-30

**Root cause:** Opening files or directories creates a ComicRecord. Its default ID argument called `globalThis.crypto.randomUUID()` directly. That method is unavailable in some browser contexts, notably contexts that do not meet the Secure Context requirements, so the call threw before the inspection results could be added to the workspace.

**Correction:** Prefer `crypto.randomUUID()` when available, otherwise generate a UUID-shaped ID with `crypto.getRandomValues()`. Retain a timestamp/counter/random fallback for environments without the Web Crypto API. Record identity remains frontend-only and does not change the metadata or save contracts.

**Regression coverage:** Exercise record creation with `randomUUID` absent but `getRandomValues` available, and with the Web Crypto API unavailable. Verify IDs are valid and distinct. The fix does not alter file or directory browsing behavior.


## ComicTagger-compatible Pages workspace, 2026-12-30

**Approved implementation scope:** Replace the collapsed page-field list in Technical & Pages with a dedicated Pages workspace that takes over the editor area and returns through one Back to Edit control at the top. Display one horizontal row per page with an on-demand thumbnail preview, inline Type, Bookmark, and DoublePage controls, drag reordering, and up/down controls at the right. The normal ComicInfo save pipeline remains authoritative; there is no separate Pages save action or bottom navigation action.

**Inspection behavior:** Match ComicTagger's automatic default Page-list creation using naturally sorted archive image entries. Preserve existing Page records in archive-image order, append defaults for missing archive images, and assign FrontCover to the first displayed page only when no existing FrontCover is present. The generated list is part of the inspected ComicRecord baseline, so inspection alone does not create pending edits. This reads archive directory records only and does not extract page image data.

**Boundaries:** Page thumbnails are generated on demand when the Pages workspace opens, at a maximum of 160×220 while preserving aspect ratio. Clicking a thumbnail generates a larger 900×1200 maximum preview in the existing lightbox style. Both are uncached responses and remain transient in the browser; no persistent thumbnail cache or cache cleanup system is introduced. The larger preview is requested only after a click. Thumbnail generation is independent of optional future double-page detection. No add/remove Page controls, manual image-index editor, or editable ImageSize/ImageWidth/ImageHeight fields. ComicInfo Page element order identifies archive-image order; the Image attribute is display order. The UI lists pages by Image, and reordering updates Image values without moving their archive-image records. If a partial reordered list causes a default display-index collision, the new record receives the next unused index to preserve the canonical unique-Image rule.

**Verification:** Application CI run #52899012790 passed repository integrity, backend tests, frontend build/unit/browser tests, full-stack browser integration, branding and Compose validation, Docker build, and Docker smoke test.

## Shared ComicRecord comparison

**Status: Implemented in the shared comparison follow-up PR, verification pending until CI completes.**

One structured comparison result in `frontend/src/shared/comicRecord.ts` now defines pending state from the canonical metadata contract. App uses it for file-list highlighting/counts, Save/Save All eligibility, and Rename/Move guards. MetadataEditor consumes the same result for field colors, tab indicators, and change counts.

The comparison includes serialized ComicInfo scalar fields and complete Pages state. It excludes Series Year and read-only legacy extensions, includes PageCount and OfficialSeries when serialized, and includes publication Year. Staged cover replacement remains a separate archive modification included in overall pending state.

Rename and Move retain the save-or-reject gate, with no automatic save. Bulk Edit can select and open with pending Edit changes, without a pre-save gate. Auto Run retains its separate backend proposal/no-op comparison. Unit and browser regression coverage has been added; record final verification after CI.


## Cover replacement tab indicator

Show the green pending-change dot on **Technical & Pages** when a cover replacement is staged. Treat this as a narrow UI exception to the XML-only tab indicator rule, combined with XML/Pages changes using OR semantics. Removing or saving the cover removes only its contribution, while any remaining XML-driven changes continue to keep the dot visible. Do not add cover replacement to ComicInfo.xml metadata comparison or alter archive pending/save behavior.


## Desktop landscape workspace height

**Implemented in the current UI fix PR, pending CI verification.** Desktop workspace columns no longer impose a `100vh - 220px` minimum height that can exceed the available space on short landscape screens. Existing desktop flex sizing and independently scrollable panels are preserved. Browser coverage exercises portrait-to-landscape-to-portrait viewport changes.


## Galaxy landscape viewport follow-up

**Implemented in the visible-viewport follow-up PR, pending CI verification.** Desktop shell height is driven by the VisualViewport API when available, with `100dvh` fallback. Regression checks ensure the shell fills the visible viewport and workspace columns reach the available bottom edge after rotation.


## Galaxy S25 mobile rotation clipping

**Resolved in merged PR #553.** The physical Galaxy S25 issue was caused by full desktop vertical spacing consuming too much of the short landscape viewport. The shared desktop-width layout now compacts content padding, header spacing, and workspace navigation at heights of 600 CSS pixels or less. Android mobile-device emulation exercises portrait-to-landscape-to-portrait rotation and verifies that both work panels fill the workspace columns. The user confirmed the correction on the physical Galaxy S25. The app remains one responsive application with shared components and workflows.


**Galaxy S25 desktop-site zoom correction:** Android mobile emulation reproduced the issue: pinch zoom reduced `visualViewport.height` while `window.innerHeight` remained the layout viewport height, and the desktop shell incorrectly followed the reduced visual viewport. The shared app now uses layout viewport height while pinch zoom is active, returning to visual viewport height at scale 1 to retain browser-chrome resizing behavior. The existing Android desktop-site zoom regression verifies the shell and panels remain within the layout viewport. Physical Galaxy S25 testing is complete and the user confirmed the landscape workspace sizing works. Preserve one responsive application and shared workspace components.


## Short landscape workspace density

**Complete in merged PR #553.** Compact vertical chrome spacing when the shared desktop-width workspace is displayed in a short landscape viewport (600 CSS pixels high or less). Android rotation regression coverage verifies both work panels fill the workspace columns, rather than merely remaining inside the visible viewport. The user confirmed the correction on the physical Galaxy S25. PR CI and post-merge Application CI #2731 passed all nine jobs. The app remains one responsive application with independently scrollable panels.


## Inspection activity feedback

**Implemented in the current follow-up PR, pending CI verification.** Show a visible animated status in the mapped file picker while opening selected archives or inspecting a directory. The shared workspace also displays it when a comic is opened directly by double-click and the picker closes. Reuse the existing inspection state and request lifecycle. Do not display fabricated percentage progress; the API currently returns inspection results as a completed response. Respect reduced-motion preferences and verify both file and directory workflows with delayed browser-test responses.


## Legacy metadata migration source notice

**Implemented in PR, pending CI verification.** The migration success notice identifies all recognized source formats and states explicitly that the MetronInfo file remains in the archive when applicable. Keep `source_formats` separate from `removed_formats`, because MetronInfo is retained while its metadata is imported. Backend, frontend unit, and browser regression coverage covers individual formats and mixed-source archives.


## OfficialIssue extension, 2026-12-30

OfficialIssue is implemented as the direct counterpart to OfficialSeries. It is a writable ComicForge XML extension, appears with the same pencil/copy editor behavior, participates in comparison and Bulk Edit, takes precedence over Number in Manual Identify and Auto Run searches, and shares the existing match-destination setting. The standard ComicInfo v2.0 XSD remains pinned and unchanged. Regression coverage includes XML round-trip/clear/validation, both destination modes, Auto Run search precedence, Manual Identify search precedence, Bulk Edit, and the editor interaction.


## Pages workspace automatic double-page detection

**Implemented in PR #564.** Application CI run #2772 passed all nine jobs on implementation commit `8b7ad4f806203e20f0316bf40f90d7f207041d61`. The Pages workspace has an explicit **Auto Detect Double Pages** action. It scans CBZ/CBR images in natural archive order, applies ComicTagger's width-greater-than-or-equal-to-height rule, and fills the non-editable ImageSize, ImageWidth, and ImageHeight Page attributes. Existing true DoublePage flags remain true, unreadable or oversized images are skipped and counted, and all changes use the shared ComicRecord and normal save pipeline. The operation is user-triggered only, not part of inspection or workspace opening. Regression coverage includes service-level CBZ/CBR scanning, mapped API behavior, and the Pages browser workflow.


## Inspection Page-list finalization after legacy metadata, 2026-12-31

**Approved behavior:** Keep automatic default Page-list creation in inspection, but perform it after legacy metadata migration or preview metadata has been selected. Existing ComicInfo Page records remain authoritative, and default records are appended only for archive images not represented yet. This ensures a legacy metadata preview cannot replace and discard the generated list. The Pages workspace continues to consume the completed ComicRecord metadata and does not generate a second list.


## Pages workspace double-page count feedback, 2026-12-30

The Pages header displays the number of DoublePage flags already set in the current ComicRecord when the workspace opens. After Auto Detect, its header status reports only the number of scanned pages newly marked as double-page spreads, excluding pages already marked. This is display-only feedback: no comparison, ComicRecord ownership, or save behavior changes.


## Pages workspace header summary, 2026-12-31

The Pages header shows only the ComicRecord page count and current DoublePage count, for example `221 pages · 4 double-page spreads`. Do not show archive-image count because it duplicates the page count. After Auto Detect, show a concise separate result such as `Auto Detect: 2 new`; during scanning show `Auto Detect: scanning...`. Preserve skipped-image feedback when applicable. This is presentation-only and does not change detection, ComicRecord ownership, comparison, or saving.


## Auto Run Dry Run preserves Page records, 2026-12-31

Auto Run returns a complete proposed writer payload, which includes the structured `pages` list from the ComicRecord. The frontend excludes `pages` from editable Dry Run proposals because Page records are not scalar ComicVine metadata fields. Applying a Dry Run proposal preserves `ComicRecord.metadata.pages` as an array. Normal Auto Run explicitly copies the baseline Page list into its complete save payload. Regression coverage verifies the Dry Run Pages workspace remains enabled and that a normal Auto Run save payload preserves existing Page records and their `DoublePage` flags.
