**Auto Run mockup-led rebuild, completed in PR #482:** The central component catalog is established. Auto Run uses the mockup's exact two-panel composition and the same shared shell before, during, and after execution. Activity Center remains the owner of overall job progress. Existing job lifecycle and archive behavior are preserved.

**Identify workspace close control:** Use the shared icon-only X button style used elsewhere, retaining the accessible name and existing close behavior. Do not add a footer Cancel action or change Identify stage navigation.

**Selected Files status-label layout correction, this PR:** Keep the filename/details column flexible, but do not apply its flex growth to the Auto Run status label. Status labels remain fully visible and separate from the inspection checkmark at desktop and mobile widths. Preserve existing selection controls, row behavior, paging, drawer, and swipe navigation.

**Menu testing approach:** Treat menu order and placement as editable configuration, not workflow behavior. Unit tests cover canonical option metadata, unique IDs, marker validity, and generic responsive overflow semantics. Browser tests resolve an action whether it is in the primary row or More, then verify the action's behavior. Do not lock production menu order or fixed visible counts in workflow tests.

**Edit workspace menu boundary:** The Edit workspace primary row is Identify, Tags, Save. Auto Run, Bulk Edit, Rename and Move are always grouped under More through the shared structural marker. Desktop and mobile use the same centralized menu definition. No action behavior or backend contract changes.

**Bulk Edit workspace menu boundary:** Start remains in the primary row. The More marker follows Start, so Edit, Auto Run, Rename and Move are always grouped under More in that order. Desktop and mobile share the same menu definition, with no action behavior or backend contract changes.

**Rename workspace menu boundary:** Start and Refresh Preview remain in the primary row. The More marker follows Refresh Preview, so Edit, Auto Run, Bulk Edit and Move are always grouped under More in that order. Desktop and mobile share the same menu definition, with no action behavior or backend contract changes.

**Move workspace menu boundary:** Start and Refresh Preview remain in the primary row. The More marker now follows Refresh Preview, so Edit, Auto Run, Bulk Edit and Rename are always grouped under More in that order. Desktop and mobile share the same menu definition, with no action behavior or backend contract changes.

## Reusable workspace architecture migration

**Phase 1 discovery, merged in PR #470:** Audit the production React workspace implementation and establish the component registry, panel composition, responsive shell, state-lifetime, API ownership, and migration contracts in `docs/WORKSPACE_ARCHITECTURE.md`.

**Approved initial architecture:** Use stable workspace, panel-slot, and display-component IDs. Keep the initial workspace definitions in source-controlled TypeScript and resolve component IDs to real React components through typed adapters. The shared shell owns responsive panel presentation only. Do not add user-persisted layouts, a workspace configuration API, or a new database without a separate approved product requirement.

**Approved composition:** Auto Run has two panels: `current-comic` plus `identification-stages`, then `activity`. Identify has two panels: `identify-current-comic` plus `identify-activity`, then `identify-three-stage-review`. Edit, Bulk Edit, Rename, and Move each have one panel. Identify's Series, Issues, and Final Review stages and Edit/Bulk Edit metadata tabs remain internal navigation.

**Migration order after Phase 1:** typed registry and shared shell; Auto Run pilot; Identify extraction; Bulk Edit; Rename; Move; Edit; integration cleanup. Preserve existing workflow controllers, backend validation, APIs, storage, archive operations, and job lifecycle. Move migration must include immediate preview refresh after folder selection and apply-to-all for selected comics with the same matching series.

**Responsive and lifetime contract:** Measure the workspace container with ResizeObserver. Wide mode shows two panels side by side; narrow mode shows one complete panel with labeled navigation, not a vertical stack. Keep inactive panels mounted so state, scroll, and user input survive panel changes. Keep the header outside the swipe region. Do not duplicate desktop/mobile component trees.

**Phase 2, merged in PR #471:** Add typed workspace/panel/component IDs, source-controlled definitions, typed React component registration, a reusable responsive one/two-panel shell, a registry-backed renderer, and isolated Playwright/unit coverage.

**Phase 3 Auto Run pilot, this PR:** Register the real `current-comic`, `identification-stages`, and `activity` React components. Started and completed jobs use the shared two-panel shell, while the pre-run configuration remains intact. Preserve Auto Run job lifecycle ownership, Activity Center progress ownership, and the existing App navigation lock. Add desktop and narrow-screen integration coverage.

**Phase status, verified 2026-12-28:** Phases 1 through 5 are complete. The typed registry and shared shell are merged; Auto Run and Identify use the two-panel shell; Bulk Edit, Rename, Move, and Edit use the one-panel shell. PRs #475 through #478 are merged. PR #479 began Phase 6 and merged at `e381a8594b5353a69348171faf54caacc5c97bed`; post-merge Application CI #2322 passed all 12 jobs. Phase 6 integration and cleanup is in progress. The first reference audit confirmed that Auto Run's pre-run layout and shared panel primitives remain active, while direct-child wrapper selectors for the shell-rendered Bulk Edit, Rename, and Move components are inert. PR #480 removes only those no-op selectors.

## Workspace navigation follow-up

- [x] Add dedicated Auto Run, Bulk Edit, Rename and Move menu definitions to the centralized frontend menu library.
- [x] Route shared Start and Refresh Preview actions to existing workspace handlers without changing backend contracts.
- [x] Remove duplicate embedded footer actions when the shared workspace menu owns them.
- [x] Standardize all six workspace titles and eyebrow labels.
- [x] Keep selection-driven workspace activation usable after removing redundant self-navigation options.

**PR #449 validation follow-up:** Align browser coverage with the closed-after-selection mobile drawer behavior, Back remaining available in the Tags context, and measured desktop overflow under a deliberately constrained navigation width.

**Mobile drawer discoverability and Edit-first navigation, this PR:** Keep a labeled open/close edge handle visible in both drawer states, support left-edge open and drawer close swipes, start closed, and give the handle a brief reduced-motion-aware first-load bounce. Start in the Edit workspace action menu and remove Home from the main workspace menu, using Back to return to the main tool menu. Desktop remains side by side.

**Mobile file-selection drawer, this PR:** Add an edge-mounted pull handle and left overlay drawer for small screens. Keep desktop's permanent side-by-side layout and reuse the existing file-selection panel and state.

**Edit workspace header cleanup, this PR:** Remove series, issue, publisher, and year from the Edit workspace header. Keep the workspace label and use the metadata editor section as the place to view and edit comic metadata.

**Edit workspace cover and metadata layout, this PR:** Removes the duplicate comic summary and groups the embedded cover preview with the existing five-tab metadata editor in one responsive section. Desktop places them side by side; mobile stacks them. No metadata behavior or API contract changes.

**Responsive workspace menu sizing, this PR:** Replaces the fixed desktop/mobile visible counts with measured width fitting. The shared Main menu measures rendered option widths and the available navigation area, displays the largest ordered set that fits, and moves remaining options into the labeled More menu. ResizeObserver recalculates when the navigation area or rendered button dimensions change. Backend APIs and persistence are unchanged.

**Production redesign migration, Phases 1 through 6:** Complete and merged. Phase 1 navigation/shell: PR #433. Phase 2 Home/file panel/Edit: PRs #434, #435 and #436. Phase 3 Identify: PR #437. Phase 4 shared mobile/desktop workspaces, Bulk Edit, Auto Run and Rename: PRs #438, #439 and #440. Phase 5 Activity Center retry and Settings persistence: PR #441 (`c471c378444aa0220aa9bd704ceaf4907e0560eb`). Post-merge Application CI run #2111 passed all 12 jobs.

**Production redesign migration, Phase 6 final control audit and reusable Back:** Complete in merged PR #443 (`53e36b23ec09005bd5280d33813d82cc559690c1`). Post-merge Application CI run #2119 passed all 12 jobs. PR #442's CI-gate correction and post-merge Application CI run #2117 also passed all 12 jobs. The detailed prototype-to-production handler/API map is in `docs/REDESIGN_CONTROL_AUDIT.md`. `createMenuContextHistory` implements generic previous-context navigation and is shared by menu Back and mobile browser Back. The mockup remains explicitly demo-only. Existing backend APIs, database ownership and archive-operation boundaries are preserved; no API or schema change was required.

**Rename filename editing and Official Series copy control:** Completed in merged PR #402. Per-comic filename overrides remain local to the rename preview, preserve the source archive extension, and are revalidated by the backend before apply. The Series copy icon is visible only while the Official Series editor is expanded, beside its edit pencil.

**TypeScript 7 CI compatibility correction:** Verified in merged PR #398. The focused `test:matching` script uses `--ignoreConfig` for file-list compiler invocations, while the production `tsc -b` build remains project-configured. Frontend tests, production build, and post-merge Application CI run #1852 passed.

**Frontend dependency compatibility:** Completed in merged PR #398. React, React DOM, and both React type packages are aligned on major version 19. TypeScript 7 CSS side-effect imports use an ambient declaration, and focused test compilation uses `--ignoreConfig`. PR CI run #1851 and post-merge Application CI run #1852 passed all seven jobs.

**CI reliability and dependency maintenance:** Completed in merged PR #384, with the coordinated React 19 and TypeScript 7 dependency correction completed in PR #398. Weekly Dependabot updates, PR-only cancellation, job timeouts, verified SHA-pinned Actions, locked Playwright, production-build browser tests, and failure trace artifacts are in place. Repository-integrity, branding, and Compose checks remain separate. Docker image change classification and test-only build-context exclusions are being implemented in the current follow-up PR.

**ComicInfo schema monitoring:** Removed at the owner's direction. No scheduled upstream schema polling or automated schema-update PRs remain. The approved production XSD, manifest, and runtime validation are retained.

**Provider cache incremental auto-vacuum:** Completed in PR #378. Fresh databases configure incremental auto-vacuum before WAL. The owner deployed the correction and verified the existing cache database was upgraded; PR #379 removes the no-longer-needed one-time VACUUM upgrade path. This does not change TTLs, size limits, or cache ownership.



**Documentation and mockups CI/Docker exclusion:** Implemented. Documentation and `mockups/`-only changes retain repository-integrity and change-classification checks; lightweight branding and Compose checks run, while backend/frontend test matrices and Docker image builds are skipped. Required aggregate Backend tests, Frontend identification tests and build, and Docker gate jobs still complete successfully so branch protection can merge docs-only PRs. `.dockerignore` excludes `mockups/` from the build context.

# ComicForge Roadmap

## ComicVine request scheduling

**Status: Complete in merged PR #403.** A durable per-credential, per-resource rolling request budget uses the ComicTagger-observed custom-key windows of 10 requests per 10 seconds and 200 per hour. The burst value is not an official ComicVine guarantee. Reservations persist in the application database, cache/coalescing semantics and provider backoff remain intact, and wait states appear in Manual Identify and Auto Run. Regression coverage validates concurrency, restart persistence, endpoint normalization, independent credential/resource budgets, cache behavior, and failed requests. PR and post-merge Application CI passed all seven jobs. This work remains separate from cover hashing and Auto Run concurrency optimization.

## ComicVine front-cover matching

**Front-cover-only matching: Complete in merged PR #405** (`9c86ced33044b649f291b682d1eaf85debee9529`). Hash only the ComicInfo-aware front cover and compare it with the primary ComicVine issue image. Interior pages and issue-gallery variants are excluded; lower-resolution URLs are used only after download failure. Existing transformations, contrast normalization, thresholds, and saved-ID evidence behavior are preserved.

**Local front-cover fingerprint cache: Complete in merged PR #406** (`9a9e0c3493df61c5b15c584c9507b04fbef84b35`). Compact hash variants are cached in the existing bounded SQLite cache for 30 days. Keys include normalized resolved path, device/inode, file size, modification/change timestamps, and a fingerprint algorithm version. Normal filesystem changes trigger recomputation, and files changed during extraction/hashing are not cached. Only hash values are stored. Regression tests cover cache hits, file-change invalidation, mutation during hashing, and category retention. PR Application CI run [#52119454600](https://github.com/jerrykid480/comicforge/actions/runs/52119454600) passed all seven jobs, including 557 backend tests and Docker smoke test.

## Post-upgrade engineering review

**Status: Research complete. The owner approved findings 1, 2, and 6 for focused implementation, recorded in the approved improvements section below. Findings 3, 4, 5, 7, and 8 remain research recommendations, not approved implementation work.** The dependency/runtime PR queue is empty. The review identified a Python/Node test-runtime coverage gap, a measurable pHash kernel optimization candidate, cover-hash memory and cache scalability questions, incomplete real CBR format validation, missing full-stack browser coverage, backend dependency reproducibility concerns, and one stale cover-extraction docstring. This remains a review task, not authorization for broad rewrites or automatic implementation. The last full Application CI run #52119454600 passed all seven jobs on PR #406 application changes. Latest main run #52119923408 was documentation-only, so application jobs were skipped by design.

## Approved post-upgrade improvements, 2026-12-27

**Status: Implemented in PR #409 and verified by Application CI run #52124627079, all 10 jobs passed.** Owner approved three findings from the post-upgrade engineering review:

1. Runtime coverage: backend suite on Python 3.11, 3.12, and 3.15; frontend build, identification tests, and mocked Playwright suite on Node 22 and 26; full-stack browser integration on Python 3.15 and Node 26.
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

**Status: Phases 1-3 are complete and merged (PRs #352, #371, and #375). Phases 4-6 remain proposed and unauthorized. Phase 7's data-model design and application-database ownership implementation are complete in PR #373.** The seven-phase code-review proposal supplied on 2026-12-26 remains recorded below with its scope and constraints. Each implementation phase requires its own pull request. Do not combine phases or change behavior outside the active scope.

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

4. **Archive install transaction.** Trace repeated stage, rollback preservation, replace, validate, restore, and cleanup flows in metadata save, legacy metadata, CBZ repair, file Move, and cover replacement. Consider a shared `services/archive_transaction.py` abstraction using the existing rollback preservation and archive write lock. Add failure-injection tests for each caller, including final validation failure, byte-for-byte original restoration, temporary-file cleanup, staging and replacement failures, rollback failure reporting, and concurrent operations. Do not claim rollback is guaranteed when restoration itself fails. Remove the currently unused `safe_files.replace_file_atomically` only after confirming all call sites.

5. **Service/API layering.** Trace identification engine functions currently in `api/providers.py` and the service-to-API import in Auto Run. Consider moving the engine to `services/identification_engine.py`, keeping API routes thin. Move rename/move preview and file-operation logic from `api/files.py` into services where appropriate. Replace service-layer `HTTPException` use with domain errors and map them to HTTP responses only at the API boundary. Preserve API responses and behavior; keep relocation separate from behavior changes.

6. **Shared application contract.** Investigate duplicated bulk limits, rename defaults/ranges, job statuses/terminal states, workspace action IDs, and file-fingerprint calculations. Consider a backend-owned `GET /api/app-contract` consumed by the frontend, following the existing metadata contract pattern. Define frontend types once and make the cover-cache identity reuse the existing fingerprint function. OpenAPI-generated TypeScript types are only a proposal and require owner approval before adoption. Preserve startup/loading fallback behavior and existing API contracts.

7. **Data-model design only.** Completed and approved. `docs/DATA_MODEL.md` records the current stores, target ownership, fresh-install bootstrap, frontend state boundaries, acceptance tests, and open questions. The separate implementation of the approved database ownership design is tracked in PR #373. No implementation of the remaining code-review phases is authorized by this item.

### Dependencies and risk notes

- Keep the order above and one PR per phase. Phase 7 is design-only. Its findings may inform later architectural work only after the owner reviews and approves them.
- Phase 1 must not alter Move's conservative stored identity. Trailing articles are repositioned before title matching; meaningful leading articles remain significant.
- The database ownership redesign in `docs/DATA_MODEL.md` is complete in PR #373. Phase 3 is complete in PR #375 and preserves those ownership boundaries. Do not add an old-data migration or change database-specific behavior.
- Phase 4 is high-risk filesystem work and requires failure-injection coverage across every migrated caller.
- Phase 5 is the broadest layering refactor. Preserve API contracts and execution lifecycles.
- Phase 6 must follow the established backend-owned metadata-contract pattern without adopting unapproved code generation.
- Track each phase as Proposed, Approved, In Progress, or Complete. A phase remains Proposed until the owner explicitly authorizes it. Completing one phase does not automatically authorize the next. The separate database ownership track does not automatically authorize any of Phases 3-6.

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

The cover replacement feature is complete, including its dedicated modal, selected-state styling, and preview refresh after a successful save. Merged PR #314 addresses the follow-up usability defect where paste required focus on the drop area, using a modal-scoped document-level listener. The stale pending-metadata warning after a successful XML + cover save was fixed in merged PR #309, with a browser regression that opens a second comic after saving. The three previously failing `Y: The Last Man` volumes remain a separate undiagnosed field issue.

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

- PR #287: completed CR-010 with pinned Playwright browser regression tests for Auto Migration settings persistence, unsaved metadata selection protection, Bulk Edit clear-field confirmation, rename preview/confirmation, and latest-finished Auto Run startup recovery. Browser API responses are mocked. The browser suite runs in frontend CI. Post-merge Application CI run #1322 passed all seven jobs.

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


## Shared responsive workspace migration, 2026-12-28

PR #472 merged the Auto Run production pilot. Auto Run now uses the shared responsive shell for its active and completed job view, while its existing controller and Activity Center job-progress ownership remain unchanged.

PR #473 merged as e26d772. Post-merge Application CI run #52418764830 passed, including Node 22/26 frontend tests, Python 3.11/3.12/3.15 backend tests, browser workflow regression coverage, repository integrity, and Docker image smoke test. The agreed composition remains two panels: Current Comic plus Activity, and Three-Stage Review. Series, Issues, and Final Review remain inside the review component. Existing App-owned identification session state, cancellation/session identity, ComicVine rate-limit polling, proposal generation, and explicit acceptance remain in place. Mobile panel-navigation regression coverage passes.

**Phase 5, Bulk Edit:** PR #475 merged as `7b81773`; post-merge Application CI run #2296 passed. The existing `BulkMetadataEditor` uses the registered `bulk-editor` display unit and shared single-panel shell. Its five metadata tabs remain internal, with field-selection semantics, blank-field clearing confirmation, batch API calls, progress, per-file results, and App-owned selection/save callbacks preserved.

**Phase 5, Rename:** PR #476 merged as `b7060b8`; post-merge Application CI run #2300 passed. The registered `rename-preview` display uses the shared single-panel shell, with settings state and preview/apply orchestration retained in App. The filename format editor, token insertion, live example, per-file overrides, validation, confirmation, Activity reporting, selected-path synchronization, and page-name updates remain unchanged.


**Phase 5, Rename:** PR #476 merged as `b7060b8`; post-merge Application CI run #2300 passed all jobs.

**Phase 5, Move:** PR #477 merged as `3c5e274`; post-merge Application CI run #2305 passed all 12 jobs. The registered `move-destinations` display uses the shared one-panel shell, with presentation extracted into `MoveDestinationsDisplay`. The existing Move controller retains preview/apply, directory browsing, confirmation, Activity, selected-path synchronization, rollback, and archive operations. Folder selection refreshes preview automatically, and the folder picker supports opt-in apply-to-all for selected comics sharing the same saved ComicInfo.xml Series value. No backend or archive API changes.

**Phase 5, Edit in PR #478:** The initial Edit migration into the shared one-panel shell is complete and post-merge verified. The later mockup-led follow-up rebuilds the Edit display as `EditWorkspaceDisplay` plus `EditMetadataFields`, with comic identity beside the metadata fields and the five tabs retained internally. The old top-level `MetadataEditor.tsx` and wrapper are removed on the follow-up branch after reference review.

**Edit state-lifetime regression correction, PR #478:** Pass the existing `pageNames` array reference directly from the Edit display adapter into `MetadataEditor`. Do not clone it during render: the editor uses the page-name input as an initialization dependency, and a fresh array on every parent render re-runs its initialization effect, clearing staged cover replacements during the paste workflow. The existing Replace Cover browser regression covers paste, browse, drag-and-drop, and cleanup; rerun it with the full browser suite before merge.


## Mockup-led workspace rebuild, starting with Edit

The approved source of truth for workspace appearance is `mockups/site`. Production components and services remain the source of truth for working behavior, API contracts, metadata serialization, archive operations, and job lifecycle. Rebuild each workspace as a coherent component rather than continuing to accumulate wrappers around legacy layouts. After the replacement passes its workflow regressions, remove the old component files, registry entries, styles, and other references that are exclusive to the retired implementation. Keep shared shell infrastructure and any behavior still used elsewhere.

**Edit, in progress on `workspace/edit-rebuild`:** One workspace panel, with comic identity and cover beside the metadata fields on wide containers. The metadata editor retains its five internal tabs. The new `EditWorkspaceDisplay` and `EditMetadataFields` replace the old Edit display wrapper and `MetadataEditor.tsx`; the stable `edit-metadata` registry ID remains. App continues to own cross-workspace save requests, Tags actions, proposal selection, selected-comic state, and post-save synchronization. The replacement retains the existing metadata contract, save endpoints, cover staging, page metadata, and confirmation behavior. Verified by Application CI #2332 on commit `162e00ad9b06e809e41826e9a0f7b27c8005b748` passed all 12 jobs: Node 22 and Node 26 frontend builds and browser workflows, full-stack metadata integration, workspace registry and shell tests, Python 3.11/3.12/3.15 backend tests, Compose and branding validation, repository integrity, and Docker build/smoke test. The Edit browser suite, including cover replacement and metadata save, passed on both Node versions. PR #481 is open and mergeable. Rename is next only after the Edit PR is merged and post-merge integrity/workflows are verified.


## Mockup-led workspace component rebuilds

The approved rebuild direction uses `mockups/site` as the presentation and panel-composition reference, while the current production workflows remain the source of truth for behavior and data contracts. Rebuild each workspace one at a time as fresh registered production components, then remove obsolete presentation wrappers, CSS, registrations, and references after repository-wide audits and regression tests. Keep the shared shell and business/workflow logic.

- [x] Auto Run (PR #482, merged as `6199688`): centralize all production display registrations, rebuild Current Comic, Identification Stages, and Activity from the mockup, use the exact mockup panel IDs, keep one shared shell across pre-run/running/completed states, and retire the per-workspace registries and obsolete Auto Run layout.
- [ ] Identify (PR #484): use `identify-panel-current-activity` with `identify-current-comic` and `identify-activity`, and `identify-panel-review` with `identify-three-stage-review`. Rebuild the mockup presentation while preserving candidate covers, selection, stage transitions, provider limits, proposal confirmation, and archive save boundaries.
- [ ] Rename, Move, and Bulk Edit: rebuild each workspace independently from its mockup component definitions after Identify is complete, using the central production catalog.
- [ ] Verify every rebuild with desktop/mobile and container-width regressions, state lifetime, API/workflow tests, repository integrity, and same-PR project documentation.


**Identify rebuild sequence:** Complete the two-panel composition and display components, verify Series/Issue/Final Review interactions, remove obsolete Identify-only CSS after repository-wide reference checks (completed in PR #484), then verify the final workspace. Keep the three-stage workflow inside panel two. Do not move ComicVine requests, cancellation/session identity, proposal ownership, or archive writes into display components.
