## Unified comic record migration, complete and verified, 2026-12-30

**Status: Complete.** PR #537 merged as `6e4c829573c551bddb22f85d8c49f9769d6f2cc8`. Post-merge Application CI run [#2674](https://github.com/jerrykid480/comicforge/actions/runs/52728443644) passed all nine jobs on that exact `main` commit, including backend, frontend/browser/full-stack integration, repository integrity, Compose, branding, and Docker validation.

Phases 0 through 6 in `docs/UNIFIED_COMIC_RECORD_MIGRATION_PLAN.md` are complete. Canonical Pages and scalar normalization are in merged PRs #535 and #536. PR #537 completes the stable per-comic record, shared record-ID edit action, unified frontend save adapter/orchestrator, baseline-derived pending state, and deletion of the superseded path-keyed draft model and duplicate payload builders.

The remaining archive-path references are intentional location identifiers for selection, filesystem/API operations, and view-only lookup. Auto Run callbacks resolve a path to the current record before applying edits. Metadata mutation and save actions use stable record IDs. No parallel metadata state remains.

---

**Auto Run Dry Run proposal review, #524:** Auto Run now opens in Dry Run mode by default, with Normal Run requiring an explicit selection. Proposed metadata from Dry Run is handed back to Edit's existing per-comic Identify proposal state. The Metadata Editor shows the existing Use match field controls, and proposals remain available while switching workspaces or comics. The Changes status label remains a transient Auto Run workspace indicator and clears when leaving that workspace. Unsaved Edit drafts remain tracked per file, and their pending-save highlight is restored in the file list when returning to Edit. Existing unsaved Edit drafts are preserved and selected proposal fields are applied over them. Dry Run still performs no archive writes; no new API, database table, or persistence store is added. This is in-session Edit state, while the durable job result remains in Auto Run history.

**Node CI runtime alignment, this PR:** Frontend build, identification/unit tests, mocked Playwright browser workflows, and full-stack browser integration run once on Node 26, matching the Docker frontend build stage. The redundant Node 22 leg is removed. Test coverage is unchanged, and the Docker runtime is unchanged.

**Python CI runtime alignment (merged PR #512):** Backend tests now run only on Python 3.15, matching the Docker runtime. The lightweight branding validation job also uses Python 3.15. Python 3.11 and 3.12 backend test legs are removed. Node 26 frontend tests, browser workflows, and full-stack integration remain; the redundant Node 22 leg is removed. The package metadata minimum (`requires-python >=3.11`) is intentionally unchanged.

**Identify workspace close control, this PR:** Replaced the text-labeled secondary Close button with the shared icon-only X control used by other workspace and modal headers. The existing accessible name, close handler, and workspace behavior are preserved; desktop browser coverage verifies the shared icon-button treatment.

**Selected Files status-label layout correction, this PR:** Narrowed the row's flexible text-column selector to `.selected-file-copy`, so status labels retain their natural width and the inspection checkmark keeps its reserved space. Added desktop and mobile browser coverage for a full `Unchanged` label beside the checkmark. Selection controls, row activation, paging, the mobile drawer, and swipe navigation are unchanged.

**Menu regression-test strategy:** Menu order and placement are configurable presentation data. Unit tests validate stable option metadata, unique actions, valid marker usage, and generic responsive/More-boundary behavior without asserting production menu order. Browser tests locate actions in either the primary navigation or More and verify the resulting workflow, so reordering or moving an action does not invalidate unrelated behavior tests.

**Edit workspace More boundary:** The centralized Edit workspace menu now keeps Identify, Tags and Save in the primary row and places Auto Run, Bulk Edit, Rename and Move in More. The structural marker is shared by desktop and mobile renderers; options after Save always remain in More even when the primary row has spare width. Existing action handlers, selection rules and backend/API/archive behavior are unchanged. Unit tests validate menu configuration invariants and generic overflow behavior; browser tests exercise actions independently of their primary-row or More placement.

**Bulk Edit workspace More boundary:** Start remains in the primary row. The structural More marker now appears immediately after Start, placing Edit, Auto Run, Rename and Move in More in that order on desktop and mobile. Existing action handlers, selection rules and backend/API/archive behavior are unchanged; unit tests cover menu invariants and browser tests cover the workflow independent of placement.

**Rename workspace More boundary:** Start and Refresh Preview remain in the primary row. The More marker follows Refresh Preview, placing Edit, Auto Run, Bulk Edit and Move in More in that order. Existing action handlers and behavior are unchanged; unit tests cover menu invariants and browser tests cover the workflow independent of placement.

**Move workspace More boundary:** Start and Refresh Preview remain in the primary row. The More marker now follows Refresh Preview, placing Edit, Auto Run, Bulk Edit and Rename in More in that order. Existing action handlers and behavior are unchanged; unit tests cover menu invariants and browser tests cover the workflow independent of placement.

**Workspace-specific navigation and headers, this PR:** The centralized menu library now defines dedicated Auto Run, Bulk Edit, Rename and Move workspace menus, including shared Start and Refresh Preview actions. Start dispatches into each workspace's existing validated execution flow; Refresh Preview reuses the existing preview refresh functionality. Embedded duplicate footer Start/Refresh controls are removed where the contextual menu owns those actions. Auto Run, Bulk Edit and Rename panels open/update when file selection changes, so removing self-navigation entries does not strand an empty panel. Workspace titles and eyebrow labels are standardized. No backend API, database, or archive-operation behavior changes.

**Shared workspace Start action, this PR:** Added `frontend/src/components/actions/StartButton.tsx` as the common frontend action control for Auto Run, Bulk Edit, Rename, and Move. Each workspace retains its existing validation, handler, API interaction, and operation-specific confirmation safeguards. The shared component standardizes the visible Start label, primary styling, disabled/loading behavior, and duplicate-click prevention. Regression workflow selectors were updated; no backend, API, database, or archive-operation behavior changed.

**Edit workspace menu correction, this PR:** Edit contains Identify, Tags, Save, Auto Run, Bulk Edit, Rename, and Move in one shared responsive menu. Measured-width overflow moves options that do not fit into More on desktop and mobile. Back is removed from Edit and retained in the Tags submenu. Existing action handlers, selection behavior, metadata flows, backend APIs, and archive operations are reused unchanged.

**PR #449 CI correction:** The mobile drawer closes after opening selected comics, keeping the workspace unobstructed. Browser tests now isolate the initial closed state, target the unique drawer handle for swipe assertions, and constrain the desktop navigation width when verifying generated More overflow.

**Mobile drawer and Edit-first navigation, this PR:** The file-selection drawer starts closed on small screens and keeps a clearly labeled edge handle visible in both states. The handle changes direction and label to make closing discoverable. Swiping right from the left screen edge opens the drawer; swiping left across the open drawer closes it. The handle gives a brief two-pulse first-load hint, disabled for reduced-motion preferences. Desktop and mobile start in the Edit workspace action menu, with Home removed from the main workspace menu and Back used to return to the main tool menu. Desktop retains its side-by-side file list and workspace layout. Existing selection state, metadata flows, backend APIs, and archive operations are unchanged.

**Mobile file-selection drawer, this PR:** On screens at or below 680px, the existing file-selection panel becomes a left-edge overlay drawer. A narrow edge handle with a thicker center grip and right chevron opens it; tapping the backdrop or swiping left closes it. The workspace remains underneath and is not resized. Desktop retains the existing side-by-side file list and workspace. Existing selection, inspection, paging, and archive/API behavior are unchanged.

**Edit workspace header cleanup, this PR:** The Edit header retains only its workspace label. Series, issue range, publisher, and year are no longer repeated above the cover and metadata editor. The full metadata remains available in its dedicated tabs.

**Edit workspace cover and metadata layout, this PR:** Removes the duplicate six-field comic summary panel and places the existing five-tab MetadataEditor in a dedicated section beside the embedded cover preview on desktop. Mobile stacks the same two sections vertically. Metadata fields, draft state, save handling, and backend/API contracts are unchanged.

**Responsive workspace menu sizing, this PR:** Replaces the fixed desktop/mobile visible counts with measured width fitting. The shared Main menu measures rendered option widths and the available navigation area, displays the largest ordered set that fits, and moves remaining options into the labeled More menu. ResizeObserver recalculates when the navigation area or rendered button dimensions change. Backend APIs and persistence are unchanged.

**Production redesign migration, Phases 1 through 6:** Complete and merged. Phase 1 navigation and application shell: PR #433 (`be3f7106b8b623b36883f1efc0a93b593f505d42`). Phase 2 Home/file panel/Edit: PRs #434 (`699b9d7139e07178cd40db763a50c3781e297903`), #435 (`8d473cfde7e0c72315e7723443ec1360030b7be0`), and #436 (`2261c9013004665a5d48ac84d20bb6b5217a9ffb`). Phase 3 Identify: PR #437 (`8e0a8ceea29a1a4f02cfddad342f0fef024fd82b`). Phase 4 shared mobile/desktop workspaces and Auto Run/Bulk Edit/Rename parity: PRs #438 (`a83ada5576e3240bf5c30b348a88e8decb86ca0d`), #439 (`aad49b5d92ca4c716a260ebe822393c463ce58bd`), and #440 (`c29edd4c9f137ccd29fecd13b9c626886d0f5438`). Phase 5 Activity Center retry and Settings persistence: PR #441 (`c471c378444aa0220aa9bd704ceaf4907e0560eb`). Post-merge Application CI run #2111 passed all 12 jobs.

**Production redesign migration, Phase 6 final control audit and reusable Back:** Complete in merged PR #443 (`53e36b23ec09005bd5280d33813d82cc559690c1`). Post-merge Application CI run #2119 passed all 12 jobs. PR #442's CI-gate correction is merged as `f11e6b4b4087a60585cf31a4f34651375c81c44b`; post-merge Application CI run #2117 passed all 12 jobs. The control mapping is recorded in `docs/REDESIGN_CONTROL_AUDIT.md`. `createMenuContextHistory` now provides generic prior-context navigation for the canonical Back action and mobile browser Back. Production controls reuse existing frontend handlers and backend APIs; no backend/API/schema change was required. Retired production Actions/toolbar paths and duplicate mobile tool overlays are removed. The standalone prototype remains demo-only.

**ComicInfo XML clean reconstruction:** The canonical serializer was introduced in merged PR #410 and the source-of-truth correction was implemented in merged PR #530. Inspection and enabled legacy migration normalize old metadata into the editor fields, then normal saves serialize the complete current editor state without reading or merging source XML. This includes hidden fields, inactive tabs, explicitly cleared values, Save All, Auto Run, Bulk Edit, CBR conversion, and cover replacement. The serializer writes canonical ComicInfo v2.0 output and retains the supported ComicForge `OfficialSeries` extension. Follow-up PR #531 removes Edit's obsolete save-time comparison and streaming route so Edit uses the same normal save contract as Bulk Edit and the shared backend service used by Auto Run.

**Rename filename editing and Official Series copy control:** Completed in merged PR #402 (`d4173631222ca344e14c0fe4c036a41083d0fe55`). Rename preview rows support per-comic filename-stem edits, retain the source archive extension, preserve edits through refresh/apply, and revalidate on the backend. The saved filename format is unchanged. The Series-to-Official-Series copy icon appears beside the Series edit pencil only while the Official Series editor is expanded.

**Post-upgrade engineering review:** Research is complete. The owner-approved runtime matrix, pHash calculation optimization, and full-stack browser integration improvements were implemented in PR #409. The stale cover-extraction docstring was corrected in PR #522. Remaining research recommendations are recorded in [ROADMAP.md](ROADMAP.md) and are not approved implementation work.

**TypeScript 7 CI compatibility correction:** Verified in merged PR #398. The focused `test:matching` script uses `--ignoreConfig` for file-list compiler invocations, while the production `tsc -b` build remains project-configured. Frontend tests, production build, and post-merge Application CI run #1852 passed.

**Frontend dependency compatibility:** Completed in merged PR #398 (`3b5b5c88448d075eb864c90c3414d7f400067e68`). React, React DOM, and both React type packages were upgraded together to compatible major versions. TypeScript 7's CSS side-effect import checking is handled with an ambient `*.css` declaration. The individual Dependabot updates #394, #396, and #397 were superseded. PR CI run #1851 and post-merge Application CI run #1852 passed all seven jobs.

**CI reliability and dependency maintenance:** Completed in merged PR #384. Weekly Dependabot updates, PR-only cancellation, job timeouts, verified SHA-pinned Actions, locked Playwright, production-build browser testing, and failure trace artifacts are implemented. Repository-integrity, branding, and Compose checks remain separate. Coordinated React 19 and TypeScript 7 compatibility was completed in PR #398. Docker image change classification and test-only build-context exclusions are implemented. Documentation-only and mockup-only changes skip the expensive test matrices and Docker image build while retaining lightweight validation.

**ComicInfo schema monitoring:** Removed at the owner's direction. The scheduled/manual GitHub Actions workflow, monitoring script, and schema-update review documentation are deleted. The pinned production XSD, manifest, and runtime XML validation remain unchanged; upstream schema updates now require deliberate manual review.

**Provider cache auto-vacuum:** PR #378 corrected initialization so fresh databases configure incremental auto-vacuum before WAL and existing databases can be upgraded without losing cache entries. The owner deployed the correction and confirmed the existing cache database is upgraded. PR #379 removes the now-unneeded one-time VACUUM upgrade path; initialization retains only the fresh-database PRAGMA setup.

**Verified application implementation baseline:** PR #375 merged as `48075daa1bec0d557bf66ebabd9c67cc83662691` (2026-12-27, America/Phoenix). PRs #373-#375 are merged. Post-merge Application CI run #1809 passed all seven jobs. Documentation-only project-record follow-up PR #376 also merged, and its repository-integrity workflow run #1811 passed.

**Phase 3, shared SQLite connection setup:** Completed in merged PR #375 (`48075daa1bec0d557bf66ebabd9c67cc83662691`). The shared helper owns only `sqlite3.connect(path, timeout=30)`, `sqlite3.Row`, and `PRAGMA busy_timeout=30000`. Store-specific PRAGMAs, paths, schemas, locks, transactions, and connection lifetimes remain unchanged. Backend tests: 543 passed, one existing warning. PR Application CI run #1808 and post-merge run #1809 passed all seven jobs.

**Database ownership redesign:** Completed in merged PR #373. `services/application_database.py` owns the `app_settings`, `comicvine_series`, and `series_move_destinations` schemas. `AppSettingsStore` initializes all three tables; identification and Move history connect to `settings.sqlite3` without per-connection DDL. Provider cache remains limited to `cache_meta` and `cache_entries`. The PR's seven CI jobs passed, including backend tests (537 passed, one existing warning), frontend identification and browser regressions/build, repository integrity, branding, Compose validation, Docker build and Docker smoke test.

**Manual Identify series-history correction:** Completed in merged PR #374. Stage 3 **Use this match** records the selected volume in durable `comicvine_series` history after validating selected issue/volume IDs, without waiting for ComicInfo.xml to be saved. Generic issue metadata lookups and unconfirmed candidates do not write history. Regression tests cover confirmation without metadata save and generic lookup without confirmation. Post-merge Application CI run #1798 passed all seven jobs.



**ComicVine cover matching and local fingerprint cache:** Completed in merged PRs #405 (`9c86ced33044b649f291b682d1eaf85debee9529`) and #406 (`9a9e0c3493df61c5b15c584c9507b04fbef84b35`). Matching uses only transformations of the ComicInfo-aware front cover against ComicVine's primary issue image. Local hash variants are cached in the bounded SQLite cache for 30 days, keyed by normalized path and filesystem identity/change metadata. Changed files are rehashed; a file that changes during hashing is not cached. The cache stores only hash values, not cover image bytes. PR #406 Application CI run [#52119454600](https://github.com/jerrykid480/comicforge/actions/runs/52119454600) passed all seven jobs, including 557 backend tests, frontend identification and browser workflow tests/build, repository integrity, Compose/branding validation, Docker build, and Docker smoke test.

**Documentation and mockups CI/Docker exclusion:** Implemented. Documentation and `mockups/`-only changes retain repository-integrity and change-classification checks; lightweight branding and Compose checks run, while backend/frontend test matrices and Docker image builds are skipped. Required aggregate Backend tests, Frontend identification tests and build, and Docker gate jobs still complete successfully for branch protection. `.dockerignore` excludes `mockups/` from the build context.

**Official series search field:** Implemented and merged in PR #354. The Metadata Editor adds an edit control beside Series for the ComicForge-owned `<OfficialSeries>` XML element. Its icon-only copy control sits beside the Official series name label, above the input, and fills that input from the current Series value without saving. Manual Identify and Auto Run use this value for ComicVine series searches when populated, otherwise they use `Series`. The persistent Inspection setting `Use ComicVine name for Official Series` controls the destination for a matched ComicVine volume name. OFF (default) proposes it in `Series`; ON preserves `Series` and proposes it in `OfficialSeries`. Both Manual Identify and Auto Run use the same backend setting and metadata builder. The extension is validated separately from the pinned upstream ComicInfo v2.0 XSD; unrelated unknown XML remains unsupported and is discarded. The copy button placement was restored to its original position in a follow-up UI change, with a browser regression. The editor remains collapsed by default, including when a comic already has an OfficialSeries value, and opening another comic starts with the editor collapsed.

**Workspace write-operation navigation lock:** Merged in PR #349 as `a8ff400ccfdc79d13c3bf2c28f0409e0aee2255f`. Post-merge Application CI run #52019974908 passed all seven jobs. Workspace navigation and file selection are disabled while individual metadata save/delete, Save All, Bulk Edit, Rename, or Move is writing and applying its returned path/inspection updates. Auto Run retains its existing lock. Successful metadata saves clear only the matching comic's Identify proposal; failed saves retain it. Returning from a tool workspace preserves the previously active comic when it still exists.

**Code consolidation and architecture review:** Phases 1-6 are complete and merged: Phase 1 in PR #352, Phase 2 in PR #371, Phase 3 in PR #375, Phase 4 in PRs #508 and #510, Phase 5 in PR #514, and Phase 6 in PR #515. Phase 7 is complete as a design-only item, and its approved application-database ownership implementation was completed separately in PR #373. The fresh `/config` rollout required no old user data migration.

**PR #350, Identify proposals across unsaved comics:** Merged as `791cb518af7d0109454819bee89d206354de8337`. Application CI run #1673 passed all seven PR jobs, and post-merge Application CI run #52038031803 completed successfully. Proposals and their individual Use match field selections are stored independently by comic path, remain available while switching between unsaved comics, follow renamed paths, and are cleared only for the comic saved, cancelled, moved, or replaced by a new inspection.

**PR #348, Identify modal Cancel action:** Completed in merged PR #348 (`37e89e234526822619baeb253337cad8f300677f`). The redundant footer Cancel button was removed; the header X, Escape, backdrop dismissal, and stage-specific Back navigation remain. Post-merge Application CI run #52006938641 passed.

**PR #347, mobile Edit navigation:** Completed in merged PR #347 (`b0fd05caf0365c118e1d2a5adf7d62a0dfe9c0e5`). The Home action remains available in the bottom navigation while editing, but not inside the Tags submenu, which already has a Back action. It returns to file selection without discarding the active comic or pending metadata draft; a 390x844 Playwright regression covers the return path.

**PR #347, Remove redundant Replace Cover Done action:** Completed in merged PR #347 (`b0fd05caf0365c118e1d2a5adf7d62a0dfe9c0e5`). The Done button is removed while the footer status and existing close controls remain. The regression verifies the button is absent and that closing/reopening preserves the staged replacement.

**PR #346, Mobile Activity Center full-screen overlay:** Merged as `5d777406f0707b2e06c0594680c99022ddd0dc3d`. All seven PR checks passed. Post-merge Application CI run [#52001549914](https://github.com/jerrykid480/comicforge/actions/runs/52001549914) is queued.

**PR #345** is merged as `1e02866129c616717a5761b302def1c632b2666d`. The mobile Home Open files and Open dir buttons are visible and usable again. All seven PR checks passed, and post-merge Application CI run [#52000327639](https://github.com/jerrykid480/comicforge/actions/runs/52000327639) passed.

**Mobile Activity Center overlay:** Completed in merged PR #346 (`5d777406f0707b2e06c0594680c99022ddd0dc3d`). The modal is portaled outside the sticky header and fills the mobile viewport. All seven PR checks passed; post-merge Application CI run [#52001549914](https://github.com/jerrykid480/comicforge/actions/runs/52001549914) is running.

**PR #344** is merged as `c9938960fee7de4a47a5dff42270f9bfcee6207e`. The ComicVine title preference popover now supports desktop hover/focus and touch tap-to-toggle. All seven PR Application CI jobs passed in run [#51996360793](https://github.com/jerrykid480/comicforge/actions/runs/51996360793), and all seven post-merge Application CI jobs passed in run [#51996753730](https://github.com/jerrykid480/comicforge/actions/runs/51996753730). The post-merge workflow built and published the Docker image; its push-event smoke test was skipped by workflow design.

**Mobile Home file-picker buttons:** Completed in merged PR #345 (`1e02866129c616717a5761b302def1c632b2666d`). The Open files and Open dir buttons are visible and usable on mobile. The fix removes the conflicting mobile-only hide rule and adds a 390px-wide Playwright regression for both picker actions.

**PR #338** is merged as `29780548a272e2a342f83144eb82bd4a330a225a`. The Rename Settings live example now calls the existing backend `_rename_target` formatter used by rename preview and apply, replacing the duplicate frontend implementation in both desktop and mobile layouts. The actual rename operation and filename rules are unchanged. PR Application CI run [#51986324187](https://github.com/jerrykid480/comicforge/actions/runs/51986324187), run #1607, and post-merge Application CI run [#51986619190](https://github.com/jerrykid480/comicforge/actions/runs/51986619190), run #1608, passed all seven jobs. The post-merge workflow built and published the Docker image; its push-event smoke test was skipped by workflow design.

**PR #336** is merged as `3d2841974d43915b2adaf4b9fcb2dd489ffb1ba4`. Auto Run and the Metadata Editor now use the shared backend metadata comparison service, with the Editor retaining immediate local feedback and confirming the final write set once at save time. Manual identification and Auto Run use one backend cross-volume orchestration for candidate qualification, bounded issue-batch search, and conservative selection. Manual review and durable Auto Run execution remain separate. PR Application CI run [#51984192269](https://github.com/jerrykid480/comicforge/actions/runs/51984192269), run #1601, and post-merge Application CI run [#51984484611](https://github.com/jerrykid480/comicforge/actions/runs/51984484611), run #1602, passed all seven jobs. The post-merge workflow built and published the Docker image; its push-event smoke test was skipped by workflow design.

**PR #334** is merged as `fbe81fccf7c519105c83a077cf4c0e277472b010`. Manual identification and Auto Run now use one backend source of truth for series/issue selection, cross-volume qualification, metadata proposal construction, and provenance generation. The duplicate frontend TypeScript selection implementation was removed. Both workflows save through the shared archive metadata-save service while retaining separate manual-review and durable-job execution models. Successful identification saves replace the complete Notes value with exactly one new ComicForge provenance record; unmatched results and Dry Run do not write. PR Application CI run [#51927433671](https://github.com/jerrykid480/comicforge/actions/runs/51927433671), run #1586, and post-merge Application CI run [#51928009934](https://github.com/jerrykid480/comicforge/actions/runs/51928009934), run #1588, passed all seven jobs. The post-merge workflow built and published the Docker image; its push-event smoke test was skipped by workflow design.

**PR #330** is merged as `ae2436633a569a77c9a6662dbfad60232c5da804`. It adds the persistent Title preference and removes the obsolete Year toggle. Post-merge Application CI run [#51920106663](https://github.com/jerrykid480/comicforge/actions/runs/51920106663) passed all seven jobs.

**PR #331** is merged as `0031f67cac87f2e7a6221d2e1eee4b3127dd9269`. The manual initial `query` reflects the Title preference before the backend request, and Stage 1 displays that same selected query. Title remains separately available as matching metadata, and the provider-query override prevents the backend from re-adding it when disabled. The magnifying-glass popover opens on hover or keyboard-visible focus and no longer remains stuck open after mouse interaction. PR Application CI run [#51921539335](https://github.com/jerrykid480/comicforge/actions/runs/51921539335) and post-merge run [#51921770146](https://github.com/jerrykid480/comicforge/actions/runs/51921770146) both passed all seven jobs. The post-merge workflow built and published the Docker image; its push-event smoke test was skipped by workflow design.

**PR #325** is merged as `6479ee9a9c2ddf660b3672589f968beaf026a160`. Double-clicking a comic file in Open Files now inspects only that file and closes the picker; checkbox selection and **Open selected files** remain the multi-file workflow. The Playwright regression and all seven post-merge Application CI jobs passed in run [#51903192325](https://github.com/jerrykid480/comicforge/actions/runs/51903192325). The push-event Docker smoke test was skipped by workflow design.

**Activity Center Auto Run history presentation** is complete in merged PR #326 (`ed555dfc22b36e3c57599e86a20fdba11edec61d`). Expanded comic results reuse the active Auto Run status labels, and clickable outcome counts filter the selected run, including separate Changes and Unchanged handling for dry runs. The implementation uses existing durable job history and snapshots, with no backend or persistence changes. All seven PR CI jobs and all seven post-merge Application CI jobs passed; the push-event Docker smoke test was skipped by workflow design.

**PR #323** implements the Stage 1 live local result filter and its browser regression. The existing ComicVine re-search remains independent from the local filter. The layout follow-up is complete in merged PR #324: the funnel and expanding input occupy a dedicated left-aligned row, separate from provider search. All seven PR Application CI jobs passed.\n\n**PR #322** is merged as `305858bbacc458adf954fe0206ee9812e4e5cdf2`:  ComicVine suggested series candidates sort strictly by displayed score across search interpretations, while a failed previously tagged ID remains a separate first manual-review result. All seven pre-merge Application CI jobs passed in run [#51895304238](https://github.com/jerrykid480/comicforge/actions/runs/51895304238); all seven post-merge jobs passed in run [#51898132129](https://github.com/jerrykid480/comicforge/actions/runs/51898132129).

**PR #320** is merged as `3b1f6f8b0b4639e05c2347acb45e121f55a2ac29`. Auto Run status labels in Selected Files are cleared when leaving the Auto Run workspace; the selection and Activity Center history are preserved. The Playwright regression and all seven pre-merge and post-merge Application CI jobs passed. Post-merge run [#51892951969](https://github.com/jerrykid480/comicforge/actions/runs/51892951969) passed repository integrity, backend/frontend tests, configuration validation, and Docker build/publish.

**PR #319** is merged as `8f592d7a6c25c56b3ed542972aec3e563e0af930`. Application preferences now use the dedicated `/config/settings.sqlite3` database, seeded with the approved defaults. The former runtime JSON file is neither imported nor modified, and cache cleanup remains independent. Pre-merge Application CI run #1477 passed all seven jobs.

**PR #318** is merged as `481107c7c572d8b50b9c6d94656b3a03ca3d820e`. Successful moves now remove source entries from Selected Files while retaining completed Moved results and expandable session Activity details. Post-merge Application CI run #1471 passed all seven jobs.

**PR #315** is merged as `2d52af86babd94ea7b8d84094654444320e1079f`. Deselecting a comic now clears its manual Move destination override, and reselecting restores the saved-Series/remembered-destination result. The Clear override / Use saved destination row action is removed. The new Playwright regression passed. PR Application CI run [#51883985868](https://github.com/jerrykid480/comicforge/actions/runs/51883985868), run #1460, passed all seven jobs. Post-merge Application CI run [#51884269467](https://github.com/jerrykid480/comicforge/actions/runs/51884269467), run #1461, passed all seven jobs; the Docker image was built and published, and the push-event smoke test was skipped by design.

**PR #314** is merged as `1df9e352554b57f77d800c95b22b6c1671a3b367`. Replace Cover image paste now works anywhere in the open modal through a temporary document-level listener.

**PR #311** is merged as `8a789a0b96e120f57e35cb0b70aa8baa23c05a03`. Open Files now requests a fresh browse snapshot when reopened, when Refresh is pressed, and when Comics root is selected, while pagination retains its current snapshot. The Playwright regression verifies reopen and refresh against changing root-directory contents. PR Application CI run [#51875499150](https://github.com/jerrykid480/comicforge/actions/runs/51875499150), run #1446, passed all seven jobs. Post-merge Application CI run [#51876884430](https://github.com/jerrykid480/comicforge/actions/runs/51876884430), run #1447, is still running at this documentation update; its backend, Compose, repository-integrity, change-detection, and branding jobs have passed, while the frontend job is installing Chromium. Nested-folder behavior follows the same path-independent frontend logic but has not been field-tested.

**PR #310** is merged as `548b2b5f26bde1680e4358858821c19727e2e83f`. It refreshes `PROJECT_STATUS.md`, `CODE_REVIEW.md`, and `ROADMAP.md` after PR #309.

**PR #309** is merged as `19bd54a5c7a8716943dcaa47f590168afad9e29a`. It fixes the false unsaved-metadata warning after a successful XML + cover save by suppressing stale draft synchronization and installing the authoritative returned inspection before awaiting IndexedDB work. The Playwright regression edits metadata, replaces the cover, saves, and opens a second comic without an unsaved-changes prompt. PR Application CI run [#51873655532](https://github.com/jerrykid480/comicforge/actions/runs/51873655532), run #1440, passed all seven jobs, including backend tests, frontend identification/browser tests and build, repository integrity, Compose/branding validation, and Docker build/smoke test. Post-merge Application CI run [#51873890946](https://github.com/jerrykid480/comicforge/actions/runs/51873890946), run #1441, completed successfully. All six application/repository validation jobs passed, and the Docker image built and published successfully. The push-event Docker smoke-test step was skipped by workflow design.

**PR #308** is merged as `461c05a7afcf41654083aad997bbf5ac12b7477f`. Series-based Move is complete: it uses saved ComicInfo.xml Series identity, persistent per-series destination history, per-comic folder overrides, validated no-overwrite archive moves, batch rollback, and page-name metadata migration. PR Application CI run [#51872956337](https://github.com/jerrykid480/comicforge/actions/runs/51872956337), run #1438, passed all seven jobs, including backend tests, frontend identification/browser tests and build, repository integrity, Compose and branding validation, and Docker build/smoke test.

# ComicForge Project Status

**Completed:** ComicVine matching uses only transformations of the ComicInfo-aware local front cover against ComicVine's primary issue image. Interior-page hashing and inaccessible issue-gallery expansion are not used. The local fingerprint cache is implemented in PR #406. Existing contrast normalization and matching thresholds are preserved. See merged PRs #405 and #406.


**Completed:** Persistent ComicVine request scheduling merged in PR [#403](https://github.com/jerrykid480/comicforge/pull/403), commit `5cf4d20dad6807226c97347c946c2e8b13adab22`. It stores endpoint-scoped rolling request history in `/config/settings.sqlite3`, applies 10/10-second and 200/hour windows per resource, exposes active waits to Manual Identify, and reports waits through Auto Run activity. PR Application CI run #1932 passed all seven jobs, including 554 backend tests, 33 browser tests, frontend identification tests/build, repository integrity, Compose/branding validation, Docker build, and Docker smoke test. Post-merge Application CI run [#52113993517](https://github.com/jerrykid480/comicforge/actions/runs/52113993517), run #1933, passed all seven jobs and built/published the Docker image. The push-event Docker smoke test was skipped by workflow design.

**Last verified:** 2026-12-27 (America/Phoenix), `main` at `94a86543517d8efb99c4cfc143cd5d598b19aafc`, after merged PR #411.  
**Repository:** `jerrykid480/comicforge`  
**Default branch:** `main`  
**Latest merged PR:** [#411, Remove redundant Bulk Edit Done button](https://github.com/jerrykid480/comicforge/pull/411)  
**Latest post-merge Application CI:** run [#52133929780](https://github.com/jerrykid480/comicforge/actions/runs/52133929780), completed successfully on the exact `main` head; all 12 jobs passed.  
**Open PRs:** none at the time of verification. Recheck live GitHub state before the next task.

PR #307 is merged as `42b787435e323e3b7f19dd65c943ff67f19bdd33`. Its green Front cover pending state and successful-save thumbnail refresh are verified by post-merge Application CI run [#51870269694](https://github.com/jerrykid480/comicforge/actions/runs/51870269694), run #1429, with a successful conclusion. PR #305 is merged as `6cfd6a267b6d065d559446239b9316010d1c1ff0`. Optional cover replacement is part of the individual ComicInfo metadata-save transaction. The default metadata-only save path remains unchanged; replacement retains the existing cover member path and natural-sort slot, and is refused for duplicate archive paths or images spread across multiple folders. PR Application CI run [#51863532201](https://github.com/jerrykid480/comicforge/actions/runs/51863532201) and post-merge run [#51864141435](https://github.com/jerrykid480/comicforge/actions/runs/51864141435) completed successfully. PR #306 is merged as `f0efcd0062e9a7f068dbdec5addb74781ace0299`. Its dedicated Replace Cover modal supports browse, drag-and-drop, and paste, preserves the pending image when closed, and uses the existing metadata-save transaction. PR Application CI and post-merge Application CI run [#51865391509](https://github.com/jerrykid480/comicforge/actions/runs/51865391509) completed successfully. The current follow-up shades the Front cover row green while a replacement is pending, matching the green metadata-suggestion cue, and restores its normal styling when the replacement is removed. After a successful save, the workspace cover preview reloads with a revisioned URL so the newly written archive cover is shown instead of a cached image. The browser workflow now waits for the selected-image preview and enabled save action before saving. A subsequent CI failure exposed a test selector issue: the desktop layout intentionally hides the editor footer and provides Save in the detail header action menu. The regression test now clicks that visible desktop Save action.

PR #291 is merged. When a saved ComicVine series resolves but fails automatic identity verification, it appears separately at the top of manual series choices, labeled Previously tagged and Failed verification, with its cover, saved IDs, and verification reason. It is excluded from ordinary ranked candidates and automatic selection but remains manually selectable. PR Application CI run [#51776790433](https://github.com/jerrykid480/comicforge/actions/runs/51776790433), run #1349, and post-merge Application CI run [#51777079901](https://github.com/jerrykid480/comicforge/actions/runs/51777079901), run #1350, completed successfully with all seven jobs successful. The post-merge Docker runtime smoke test is skipped on the push event by design; it passed in the PR workflow.

PR #289 is also merged. Completed Activity Center results report whether ComicInfo.xml was created, updated, or deleted, identify the affected comic, and show the archive write or conversion method when known. The reporting covers CBZ copy-and-patch, streamed ZIP rebuilds for legacy migration, CBR-to-CBZ conversion through bsdtar or the 7-Zip fallback, and the direct 7-Zip-backed deletion path. Bulk Edit summarizes XML actions and method counts. Post-merge Application CI run #1342 passed all seven jobs.

PR #293 is merged as `986db9b23c0f553c454d3e412bbc9af458170cdc`. Archive method identifiers remain stable and priority is returned separately; Activity Center and Bulk Edit compose the Preferred/Fallback display labels. Post-merge Application CI run [#51783092033](https://github.com/jerrykid480/comicforge/actions/runs/51783092033), run #1369, completed successfully with all seven jobs successful, including backend tests, frontend identification tests/build, repository integrity, Compose validation, branding validation, and Docker build/publish.

PR #295 is merged as `f2140e119fcaa78c8397aa225c3cf0d21017b859`. It switches mapped-folder query spaces to `%20`, improves non-JSON API response errors, surfaces folder-discovery failures inside the picker, and adds backend coverage for browsing/discovering `Y The Last Man`. PR Application CI run #1374 passed all seven jobs, including the Docker smoke test. The exact production intermediary response was not captured; the subsequent PR #297 Docker field test confirmed that a folder containing spaces opens.

PR #297 is merged as `0484b0d474a48c29c241494622723da24c7f9ee6`. It isolates and logs unexpected per-comic failures in `POST /api/comics/inspect-mapped`, validates non-JSON inspection responses, and adds backend and Playwright regression coverage. Post-merge Application CI run #1382 passed all seven jobs. The owner field-tested the deployed Docker build and confirmed `comix/Y The Last Man` opens. The exact original production trigger remains uncaptured.

Current branch verification before the Replace Cover modal follow-up: `main` is at `6cfd6a267b6d065d559446239b9316010d1c1ff0`. PRs #301, #302, #303, and #305 are merged; no PRs were open before this follow-up.

This document is the current operational snapshot. Refresh it from GitHub and the code whenever project work is resumed or a material change is merged.

## Repository state

- PR #301 merged as `fbd92ff0fc9c55bc2bf3bf8dd564a2a81cae5b26`; individual Metadata Editor save/delete Activity Center results now include archive method priority.

- PR #298 merged as `8bb42bd4cf860eebe2eee95408b7015dfdbe8f0b`, initially adding a per-file error popover. PR #300 removes that popup at the owner's direction. Failed rows remain unselectable and show only a static red X. PR #298 CI run #1389 and post-merge run #1390 passed all seven jobs; PR #300 verification is tracked in its pull request.
- PR #297 merged as `0484b0d474a48c29c241494622723da24c7f9ee6`. Post-merge Application CI run #1382 passed all seven jobs. The owner confirmed the deployed Docker folder-open flow works for `comix/Y The Last Man`; the exact original production trigger remains unconfirmed.
- PR #296 merged as `2c31c8b3f53f33451cf1b0c2da0bbb6b8639cdfd`, refreshing records after PR #295.
- PR #295 merged as `f2140e119fcaa78c8397aa225c3cf0d21017b859`. Mapped-folder browse and discovery requests encode spaces as `%20`; non-JSON responses now produce actionable errors, and folder-discovery errors are shown inside the picker. Added backend coverage for `Y The Last Man`. PR Application CI run #1374 passed all seven jobs, including backend tests, frontend browser tests/build, repository integrity, Compose/branding validation, and Docker smoke test. Post-merge Application CI run #1375 passed all seven jobs. The subsequent PR #297 Docker field test confirmed that a directory containing spaces opens.

- PR #291 merged as `e3de83445b2ad721422d9d0a3479e1a9003493ca`. Previously tagged saved ComicVine series are displayed first in manual choices after failed verification, with cover and reason, and are excluded from automatic selection and ordinary ranked candidates. PR run #1349 and post-merge run #1350 passed all seven jobs.
- PR #289 merged as `d5e9c949ee8ddcd85b59c5e7890e11efc25942fe`. Activity Center XML create/update/delete reporting, affected comic paths, archive write/conversion methods, migration method details, and Bulk Edit method summaries are complete. Post-merge Application CI run #1342 passed all seven jobs.
- PR #293 merged as `986db9b23c0f553c454d3e412bbc9af458170cdc`. Backend responses expose archive method and priority independently; Activity Center and Bulk Edit compose the Preferred/Fallback display labels. Post-merge Application CI run #1369 passed all seven jobs.
- PR #288 refreshed project records after PR #287.
- PR #287 merged as `8caf4f57927dc22888f4a1fe533a94a3658fa8ba`; CR-010 browser regression coverage is complete. Post-merge Application CI run #1322 passed all seven jobs.
- PR #286 merged as `8d8b62678b536729f02d96f556e4bcefa9935817`; it records the automatic migration Activity Center reporting fix as complete.
- PR #285 merged as `c718b7774e289a8dbdde88c1506ae8f54240c257`. Automatic migrations during selected-file and folder inspection now create Activity Center results with affected comic names and migration types. The PR updated the code-review report, decisions register, project status, and roadmap, and all seven PR Application CI jobs passed.

- PR #279 merged as `dcb3f591b5ea3ffb814b0e9b97c6fd0fd415551b`. The metadata migration popup now uses three equal-width icon-over-label actions matching mobile navigation.
- PR #283 merged as `30a48d28c300b64ce85fdeeb1048894291851d72`. CR-007 is resolved. All seven PR Application CI jobs passed, including backend tests, frontend tests/build, repository integrity, and Docker smoke test.
- PR #281 updates the inspection completion notice from “Metadata repair completed” to “Metadata migration completed” so the success message uses the approved feature terminology.

- CR-005 was completed by merged PR #277 (`4fadae625bf55f2f127431be1b8f7d92022e4209`). The Off-by-default Auto Migration setting, read-only inspection previews, explicit migration actions, and migration reporting are on `main`.

- PR #266 unified the maximum size of bulk comic operations at 500. Its squash merge commit is `77b377072bb7f57a448c97ab27e169ee71f4651d`; later merged work is included in the verified baseline above.
- PR #260 refreshed the project records after the optimization. It changed documentation only. PR #265 refreshed the accepted CR-002 decision before PR #266.
- PR #266's Application CI run [#51742742839](https://github.com/jerrykid480/comicforge/actions/runs/51742742839) passed all required checks, including the Docker build and PR runtime smoke test. The post-merge run [#51742976728](https://github.com/jerrykid480/comicforge/actions/runs/51742976728) also passed. Docker publishing and the Docker Hub description update succeeded; the post-merge smoke test was skipped on the push event by design.
- The repository no longer contains Unraid-specific template generation, scripts, tests, or setup documentation. ComicForge is delivered as a Docker application.
- The active `Protect Main` ruleset (ID `30473577`) requires all six Application CI checks, requires pull requests, and prevents non-fast-forward updates. It currently requires zero approving reviews and does not require review-thread resolution.

## Application overview

ComicForge is a self-hosted web application for browsing and inspecting comic archives, reviewing comic identification, and editing embedded ComicInfo metadata.

Verified implementation areas include:

- Python backend built with FastAPI, with a React and TypeScript frontend.
- Mapped-folder browsing and recursive folder discovery for comic files.
- CBZ and CBR archive inspection and cover previews.
- Separate high-resolution cover retrieval for the lightbox.
- Grouping likely related comics using filename, folder, and metadata evidence.
- ComicVine series and issue search, candidate review, issue metadata retrieval, and local/provider cover comparison.
- Individual and bulk ComicInfo metadata editing.
- ComicInfo deletion, archive renaming with preview, and legacy metadata migration/repair operations.
- Validated CBZ metadata saves and CBR-to-CBZ conversion.
- Persistent provider and cover caching, cache statistics, cleanup, and category-level cache management. Cache payload bytes and actual SQLite disk usage are reported separately.
- Archive-aware HTTP revalidation for thumbnail and high-resolution cover images.
- Background Auto Run jobs, interrupted-job recovery, per-item retry, incremental event/item polling (CR-004 resolved by PR #268), and bounded finished-job history. Per-file Auto Run status labels in Selected Files are cleared when leaving the Auto Run workspace. All bulk comic operations, including inspection, Bulk Edit, rename, and Auto Run, use a shared maximum of 500 selected comics. Folder inspection reports when more than 500 comics are present. Directory browsing remains separately paginated, with up to 1,000 entries per page.
- Activity Center reporting for active operations, recent session notifications (including automatic metadata migration results), and durable Auto Run history, including per-outcome counts and expandable per-comic results. Running Auto Run jobs remain in Active operations with their live message, elapsed time, and progress percentage/bar. Finished Auto Run history displays only the most recent finished run while keeping all active/queued jobs visible. The one-finished-job limit is implemented in PR #273.
- Persistent application preferences are stored in the dedicated SQLite settings database, separate from cache and job data.
- Docker packaging with CI build, runtime smoke testing on pull requests, and image publishing.

Supported archive scope remains CBZ and CBR. CB7 and other archive formats are not currently supported. ComicVine identification is user-directed and review-based, not unattended whole-library automatic tagging.

See [README.md](README.md) for installation and user-facing instructions. See [ARCHITECTURE.md](ARCHITECTURE.md) for the current technical map and [CODE_REVIEW.md](CODE_REVIEW.md) for findings and risks. These project records are intentionally not linked from README.

## Recent verified development

- PR #298 initially added a per-comic error popover. PR #300 removes the popover at the owner's direction, retaining the red X and disabled failed rows.
- PR #297 completed mapped-folder batch inspection resilience and non-JSON response diagnostics. Post-merge CI passed all seven jobs, and the owner field-tested a directory containing spaces in Docker.
- PR #295 fixed mapped-folder browse/discovery requests for paths containing spaces, improved error reporting, and added API regression coverage. PR CI run #1374 passed all seven jobs, including Docker smoke testing. Post-merge Application CI run #1375 passed all seven jobs; the subsequent PR #297 Docker field test confirmed that a folder containing spaces opens.

- PR #293 separated stable archive method identifiers from priority metadata. Activity Center and Bulk Edit compose display labels from the separate fields. Post-merge Application CI run #1369 passed all seven jobs.
- PR #291 completed the previously tagged manual series candidate behavior. Failed saved IDs remain visible at the top of manual choices with their cover and verification reason, but cannot be auto-selected. PR and post-merge Application CI runs #1349 and #1350 passed all seven jobs.
- PR #289 completed Activity Center XML write/conversion method reporting. Post-merge Application CI run #1342 passed all seven jobs.
- PR #287 completed CR-010 with deterministic Playwright coverage for five critical React workflows and CI execution. Post-merge Application CI run #1322 passed all seven jobs.
- PR #285 closed the Auto Migration Activity Center reporting gap for selected-file and folder inspection. Successful changes are summarized with affected comic names and migration types; no-op and failed inspections are omitted. The PR and all seven required PR CI jobs passed.

- PR #283 resolved CR-007: Auto Run uses device/inode/size/mtime/ctime fingerprints at queue, retry, processing-start, and pre-save checks. A regression test covers same-size replacement with preserved modification time. The lightweight checks do not read or hash archive contents.


- PR #281: changed the inspection success heading to “Metadata migration completed” to align with the approved Auto Migration terminology. All seven Application CI jobs passed.

- PR #279: aligned the metadata migration popup actions as three equal-width icon-over-label buttons (Migrate, Open, Auto Migration). All seven PR Application CI jobs passed, including frontend tests/build and repository integrity. Merged as `dcb3f591b5ea3ffb814b0e9b97c6fd0fd415551b`.

- PR #278: removed the redundant Settings modal footer Close button, retaining the top-right X and existing backdrop/Escape dismissal. Merged as `23d6030800db6dec9458ed8d928f5b340ddf1226`; all seven PR CI jobs passed.

- PR #277: explicit inspection metadata migration controls, Off-by-default Auto Migration setting, read-only inspection previews, explicit migration actions, and migration reporting. Merged as `4fadae625bf55f2f127431be1b8f7d92022e4209`; all seven required PR CI jobs passed.

- PR #273 limits durable and displayed Auto Run history to the most recent finished run, while retaining all active/queued jobs.
- Historical behavior: PR #275 added a latest-finished-job lookup for the startup popup. The endpoint, query, popup, and related tests were later removed in PR #511. Activity Center history and active-run reconnection remain.
- PR #270 aligned XML save and deletion activity displays, with post-merge CI passing.
- PR #269 fixed outside-image lightbox dismissal.
- PR #268 completed CR-004 incremental Auto Run polling and bounded event responses.
- PR #266 implemented the universal 500-comic cap, including shared backend validation, frontend selection enforcement, explicit folder truncation reporting, and regression tests. The PR and post-merge CI passed, and the Docker image was published.
- PR #263 added one-pass `bsdtar` CBR-to-CBZ conversion, temporary-CBZ ComicInfo patching, full validation, and the existing `rarfile`/7-Zip fallback. Docker build and smoke test passed in CI. Performance on the user's largest real-world CBR files and RAR3/RAR4 compatibility remain to be benchmarked.
- PR #262 skips Docker publishing for documentation-only changes while retaining the other validation jobs.
- PR #260 refreshed the project records to mark the CBZ optimization complete.
- PR #259 optimized CBZ ComicInfo writes, duplicate repair, and deletion using copy-and-patch ZIP record compaction. PR #258 streamed legacy archive migration and removed the full rollback copy.
- PR #256 limited Auto Run jobs to 500 comics per job, with backend validation, matching frontend enforcement, tests, and updated decision/review records.
- PR #255 reconciled project documentation with the verified repository state.
- PR #254 removed Unraid-specific template generation, tests, scripts, and setup documentation while retaining Docker build and publishing.
- PR #253 added the architecture and code-review records.
- PR #252 verified project status and audit baseline.
- PR #251 replaced outdated project documentation with the current baseline records.
- PR #250 originally reduced finished Auto Run history retention to 30 days and a maximum of 20 finished jobs. PR #273 supersedes that count with a maximum of one finished job.
- PR #249 polished the missed Auto Run completion notice.
- PR #248 kept the Auto Run screen focused on the current run.
- PR #247 added separate cache payload and database disk-size reporting, plus archive-aware cover ETags and revalidation.
- PR #246 normalized Windows-style archive member paths.
- PR #245 added repository-integrity checks and CI release gates.

## Review findings and accepted decisions

Tracked code-review findings are resolved or have an explicitly accepted owner decision. CR-002's 2026-12-24 Notes decision was explicitly superseded by the owner on 2026-12-26 and resolved by merged PR #334. The remaining validation opportunities in [CODE_REVIEW.md](CODE_REVIEW.md) are not implementation commitments:

- CR-001: Resolved by merged PR #258, which streams retained archive members in bounded 1 MiB chunks and uses rename-based rollback.
- CR-002: Resolved by merged PR #334. Manual and Auto Run now use the same backend selection, metadata proposal, and archive-save rules. On a successful save, the complete Notes value is replaced by one new ComicForge provenance record; unmatched results and Dry Run do not write. All seven pre-merge and post-merge Application CI jobs passed in runs #1586 and #1588.
- CR-003: Resolved by merged PR #266. All bulk comic operations use the shared 500-item limit, with frontend enforcement and explicit folder truncation reporting.
- CR-004: Resolved by merged PR #268. Auto Run uses incremental changed-item updates, bounded 200-event pages with cursor recovery, and per-write enforcement of the 2,000-event per-job retention cap.
- CR-005: Resolved by merged PR #277. The owner-approved Auto Migration behavior is implemented, including read-only inspection when Off, explicit migration choices, preservation of legacy metadata information, duplicate normalization, and reporting when automatic migration is On.
- CR-007: Resolved by merged PR #283. Device/inode/size/mtime/ctime fingerprints protect Auto Run against same-size replacements that preserve modification time; regression coverage verifies rejection before inspection or writing.
- CR-009: The original startup-recovery behavior was superseded and removed in PR #511. No latest-finished endpoint or browser-closed completion popup remains.
- CR-010: Resolved by merged PR #287. Playwright browser tests cover Auto Migration setting persistence, unsaved-metadata selection protection, Bulk Edit clear-field confirmation, and rename preview/confirmation. The former latest-finished startup-recovery assertion was removed with the feature in PR #511.

Resolved findings are also recorded in CODE_REVIEW.md: CR-006 (required main-branch CI checks), CR-008 (cache disk-size reporting), and CR-011 (stale browser cover images).

CR-001 is resolved. The approved CBZ copy-and-patch optimization is implemented by PR #259. CR-003 was resolved by merged PR #266. CR-010 was resolved by merged PR #287. Remaining validation opportunities are not approved implementation commitments.

## Current follow-up

- The shared ComicVine identification refactor is complete in merged PR #334. The main-branch post-merge workflow passed all seven jobs and published the Docker image.
- The three previously failing `Y: The Last Man` volumes remain undiagnosed. Their archive compatibility issue can be investigated separately if the owner returns to it; no error popup is retained in the file list.

## Verification required when resuming work

Before development:

1. Fetch the current `main` commit.
2. Review open pull requests, open issues, and their CI status.
3. Review recent merged PRs and relevant changed files.
4. Check this document and [DECISIONS.md](DECISIONS.md) against current repository state and user-approved direction.
5. Confirm prerequisites are merged before starting dependent work.

Update this file in the same PR whenever the verified project status materially changes.



## Move feature implementation

Series-based Move is implemented and merged in PR #308 (`461c05a7afcf41654083aad997bbf5ac12b7477f`). This follow-up changes only the frontend lifecycle of per-comic manual destination overrides: deselection clears an override, re-selection restores the destination derived from saved ComicInfo.xml Series and remembered history, and the redundant row-level clear action is removed. PR #315 is merged and verified by successful pre-merge and post-merge Application CI runs #1460 and #1461.


## Move completion follow-up

The Move workspace now removes successfully moved comics from the active bulk selection while retaining their completed result rows in the workspace with a **Moved** status and final path. Completed rows are informational and do not expose Choose folder or another move action. Choose folder remains available on active rows as the manual destination fallback. Unchanged comics remain selected and continue to be eligible for another action. Regression coverage verifies the successful-move result state.


## Move selection list correction

The successful-move lifecycle follow-up now removes a moved comic from the inspected results that populate the Selected Files list, rather than having its row path rewritten to the new location. The Move workspace retains the completed result and final destination. This prevents selecting a stale source-path entry after a move.


## Move activity reporting

Successful Move operations now retain the moved comic names, final paths, and destination folders in their session activity entry. Activity Center displays a collapsed Move row with an expand/collapse arrow, and expanding it lists the moved comics and destinations, following the Auto Run result interaction. This does not add persistent move-history storage.

## CI performance follow-up

The latest verified baseline is `main` at `fbe81fccf7c519105c83a077cf4c0e277472b010`, merged PR #334. Post-merge Application CI run #51928009934 (#1588) completed successfully with all seven jobs successful; Docker image build and publish succeeded.

The approved CI optimization retains PR and push validation, backend/frontend/browser tests, repository integrity, configuration validation, and Docker checks. It caches Chromium browser binaries while retaining the known-working pinned Playwright runner installation and reinstalling system dependencies on each fresh runner. No change is made to the main-branch protection model or the post-merge validation trigger.


## Workspace operation navigation lock verification

Application CI run #1662 confirmed the Move operation still completed its navigation-lock regression with the second comic absent from the inspected result set. The fixture had only added a second file to the picker, while the shared `openComic` helper inspected just the first. The regression now explicitly selects and inspects both comics before moving one, so the post-operation Edit control remains a valid assertion of lock release. Fresh CI verification is pending.


## Official series search feature, PR #354

Merged in PR #354 as `4e6bc4f385465a58cb35e66c814b7e7e2d6c220a`. It adds the ComicForge-owned `OfficialSeries` XML extension and makes it the preferred ComicVine series-search value when populated, falling back to `Series`. The Copy Series action copies the current Series draft without saving. The feature includes removal of the legacy TMNT franchise alias from identification-history matching. The separate match-destination preference was subsequently implemented in PR #401.


The Official series search feature also removes the legacy franchise-specific `TMNT` to `Teenage Mutant Ninja Turtles` alias from identification-history matching. Series names now use the shared normalizer without acronym expansion; users can enter the official name explicitly in `OfficialSeries` when ComicVine requires it. A regression test verifies that `TMNT` no longer matches the full title automatically.


**PR #354 CI corrections:** Application CI run `52043971814` exposed a missing `re` import still required by `update_series_start_year` year validation after removal of the TMNT alias, plus an ambiguous browser-test label locator after the Series edit control was added. The fixes restore the standard-library import without restoring any acronym expansion and scope the Issue title geometry assertion to its first label. Backend and browser suites must be rerun, followed by the frontend build.


## Documentation-only CI gating

The Application CI workflow always runs repository integrity and change-classification jobs. Documentation and `mockups/`-only changes skip the backend/frontend test matrices and Docker image build, but lightweight branding and Compose checks still run. Required aggregate Backend tests, Frontend identification tests and build, and Docker gate jobs report success after verifying that their expensive matrix/build work was intentionally skipped. This keeps all six branch-protection status contexts successful for docs-only PRs. Other non-documentation changes enable the applicable full validation path. A separate Docker-image classifier limits image builds to files consumed by the Docker build: the Dockerfile and ignore file, entrypoint, branding, backend requirements and runtime package, and frontend production-build inputs. Frontend end-to-end tests, frontend unit tests, Playwright configuration, backend tests, Compose configuration, and CI workflow-only changes still run applicable validation but do not rebuild the image. Manual `workflow_dispatch` runs always enable full validation and image build. Executable classifier assertions cover representative image inputs and test/config-only paths.

## ComicVine cover matching and filename precedence

Implemented in PR #357 on branch `fix/comicvine-cover-verification`, based on `main` at `6a7507c7a639ff12570444ebb33b293b0d331d5e` after PR #356 merged.

The implementation adds contrast-normalized cover hash evidence, preserves existing match thresholds, and versions the provider hash cache. Saved cover results of `inconclusive` or `unavailable` no longer reject a saved issue identity when the issue and local archive path are available. Strong mismatch remains negative evidence. Valid metadata queries remain authoritative; filename parsing fills missing fields and only adds alternate series interpretations when the request itself is the filename fallback.

Application CI run #52050600762 on head `133efc337f8d37e953511a2e18bad1d0f9790133` passed all seven jobs: 516 backend tests, six frontend identification tests, 33 browser tests, production build, repository integrity, Compose/branding validation, and Docker build/smoke test. PR #356 post-merge Application CI run #52050305333 passed all seven jobs. PR #357 merged as `7e0e08fd882fa6665f3bff35dce9717cd014a2b9`; post-merge Application CI run #52051213934 passed all seven jobs.


**Phase 2, Archive-entry rules (complete):** The shared `backend/archive_manager/services/archive_entries.py` module centralizes archive member path normalization, `ComicInfo.xml` entry detection, root-level `__MACOSX` filtering, supported image-page detection, and natural-sort keys. Archive inspection, CBZ writing/conversion/cover replacement, legacy metadata migration, and metadata-save verification use these helpers. PR #371 is merged. PR Application CI run #1770 and post-merge Application CI run #1771 passed all seven jobs. The phase is complete; later phases remain unauthorized.\n
## ComicVine match-to-Series correction, 2026-12-27

Implemented in merged PR #401 (`1c68eaa1c0f4d8a2f64d1e1762deb1f7cd51a57c`). The persistent Settings → Inspection toggle `Use ComicVine name for Official Series` defaults OFF. OFF proposes the matched ComicVine volume name in `Series`; ON preserves the existing `Series` value and proposes the match in `OfficialSeries`. Manual Identify and Auto Run use the same setting and shared metadata builder. `OfficialSeries` remains first in subsequent ComicVine searches. Regression coverage includes both modes, Auto Run with the setting enabled, defaults, and settings persistence.


## Post-upgrade engineering review, 2026-12-27

Research completed against `main` at `7253463983e5ad625d40c625c31c1fed3fb407b2`, after confirming the open PR list was empty. Detailed findings, evidence, priorities, and recommendations are recorded in [CODE_REVIEW.md](CODE_REVIEW.md).

Initial findings (the owner subsequently approved items 1, 2, and 6 for implementation):
- Runtime alignment is complete: PR #512 narrowed backend CI to Python 3.15, matching Docker; frontend coverage remains on Node 22 and 26. The full-stack integration runs with the production Python/Node combination.
- The pHash DCT kernel has a promising precomputed-cosine optimization, but only an isolated synthetic microbenchmark has been run. End-to-end comic identification performance remains unmeasured.
- Cover transformation generation and SQLite cache access/cleanup deserve representative memory and concurrency benchmarks.
- Real CBR conversion coverage remains limited to a RAR5 parser fixture and mocked conversion tests; real RAR3/RAR4 fixtures and conversion benchmarks remain outstanding.
- Existing Playwright tests mock the API. A small full-stack browser workflow test would add cross-layer coverage.
- Backend dependency resolution uses version ranges without a committed lock or constraints file.
- One cover extraction docstring still describes the retired multi-page identification pass.

At the time of the initial research report, no application code or runtime behavior had been changed. The owner has since approved the selected follow-up work recorded below. The latest full Application CI run #52119454600 passed all seven jobs on PR #406 application changes. The latest main run #52119923408 was documentation-only, so application test and Docker jobs were skipped by design. The actual deployed image/runtime version cannot be verified from repository state alone.


## Approved post-upgrade improvements, 2026-12-27

The owner approved three focused changes from the post-upgrade engineering review:
- CI runtime matrices now include Python 3.11, 3.12, and 3.15, and Node 22 and 26.
- The pHash DCT cosine basis is precomputed with regression tests that compare hash bits against the prior calculation. Thresholds and identification behavior are unchanged.
- A real frontend/backend Playwright integration workflow uses a synthetic CBZ in isolated temporary storage, saves metadata, and verifies the persisted archive through the live API.

Implemented in PR #409. Application CI run #52124627079 passed all 10 jobs, including all three Python versions, both Node versions, the full-stack browser integration test, Docker image build, and Docker smoke test. No broad refactor or changes to ComicVine identity rules are included.


CI branch-protection compatibility is preserved: aggregate required checks keep the original `Backend tests` and `Frontend identification tests and build` names and fail if any corresponding matrix leg fails.


## Metadata save regression, 2026-12-27

A user-reported CBZ metadata save failed because a retained legacy `<writer>` element was case-insensitively recognized but not rewritten to the schema-required `<Writer>`. Merged PR #410 corrects the underlying design: the serializer reads normalized values and builds a fresh canonical XML tree, including normalized page elements and attributes. Regression coverage includes legacy field and page-attribute casing, source-only structure removal, and duplicate detection. The owner confirmed the reported error is fixed.



## Metadata save source-of-truth correction, 2026-12-29

The normal save path must use the complete metadata state already held by the website fields. The previous save service re-inspected the source archive and merged its embedded metadata with the submitted changes. The CBZ writer and CBR conversion paths also parsed the old ComicInfo.xml before constructing replacement XML. This could restore values that a user had deliberately cleared and allowed duplicate legacy fields to block an otherwise valid save.

The corrected design separates the lifecycle:
- Inspection and enabled legacy migration may read the original ComicInfo.xml and supported legacy metadata formats. Their normalized values populate the editor metadata state.
- Individual Edit, Save All, Auto Run, and Bulk Edit submit complete field state, including hidden fields and values in inactive tabs.
- The serializer accepts metadata values only. It does not accept source XML bytes, merge old values, or restore cleared fields.
- CBZ saves, CBR-to-CBZ conversion, and cover replacement all write from the same complete metadata state. Existing ComicInfo.xml entries are removed or replaced without reading their contents.
- Post-write verification may read the newly generated XML. This is output validation, not a source of metadata.

Regression coverage includes duplicate legacy Writer elements, clearing a previously populated field, hidden/unchanged field retention, and preserving inspection-time legacy migration. Implementation and CI verification are in progress in the current PR.

## Bulk Edit close control, 2026-12-27

The completed Bulk Edit footer no longer shows a redundant Done button. The existing header X remains the single close control after processing completes. A Playwright regression test verifies the completed state and closes the editor through the X.


## Owner-approved production redesign migration

The user approved moving the responsive ComicForge redesign into the production application. PRs #433 through #441 completed the production migration across navigation, Home/Edit, Identify, multi-file workspaces, Activity Center and Settings. The implementation reuses existing mapped-folder, metadata, ComicVine, Auto Run jobs, Bulk Edit, Rename, Move, Activity Center, Settings and cache APIs/services. No new database schema was introduced. Phase 6 final control audit is tracked in `docs/REDESIGN_CONTROL_AUDIT.md`.


## Edit navigation consolidation, 2026-12-27

PR #433 removed the duplicate Edit actions: the old detail-header toolbar and empty mount, MetadataEditor's footer Save button, the fixed mobile Save dock, and obsolete Actions dropdown styling. Save dispatches through the canonical Edit menu into MetadataEditor's existing save request and backend API path. The editor footer is passive unsaved-change status only. Playwright assertions cover absence of the retired controls. PR #433 is merged and its post-merge Application CI passed all 12 jobs.


PR #433 browser tests now align their setup with the approved shared Edit context on desktop and mobile. Multi-file tests load all target comics before exercising selection, and busy-state tests assert the controls actually present in the active navigation context. The final CI run passed all required jobs.


The next CI run isolated two remaining mobile test setup errors: both tests redundantly clicked Edit after the shared `openComic()` helper had already entered Edit context. The tests now assert the active Identify control and exercise the existing Edit menu. Product behavior and navigation-lock assertions are unchanged; rerun CI.


The latest CI failure was isolated to the live-browser metadata-save integration test using the removed `.desktop-edit-action-menu-top` selector. The test now invokes Save through `.desktop-workspace-nav`, preserving the end-to-end assertion that the live API updates ComicInfo.xml in the archive. CI rerun required.


## Production redesign migration, Phases 1 through 6 complete, 2026-12-28

PRs #433 through #443 are merged. PR #443's post-merge Application CI run #2119 passed all 12 jobs. The shared frontend menu option library and action registry, fixed-cap responsive More overflow, Home/file selection presentation, summary-first Edit workspace, inline Identify, shared desktop/mobile batch workspaces, five-tab Bulk Edit, Auto Run and Rename parity, Activity Center retry and Settings persistence are on `main`. The approved Move interaction and existing backend workflows remain intact. Post-merge Application CI run #2111 for PR #441 and run #2117 for PR #442 passed all 12 jobs.

Phase 2 Home/Edit is complete in PRs #434 through #436. Phase 6 control audit is recorded in `docs/REDESIGN_CONTROL_AUDIT.md`. PR #443 implements the generic prior-context Back stack shared by menu Back and mobile browser Back. The standalone prototype remains demo-only.

**PR #449 navigation correction:** The Edit action menu now uses the centralized Back option rather than the obsolete Home item. Menu-context history starts in Edit so the Tags submenu returns to Edit, and Back from Identify closes the Identify workspace before restoring Edit. The mobile drawer regression targets the backdrop separately from the persistent handle to avoid ambiguous accessible-name matches.


**PR #449 CI follow-up:** The Edit contextual menu intentionally exposes Back, Identify, Tags and Save, not a duplicate Edit entry. Browser coverage now verifies the restored Edit controls after leaving Identify and checks that the main-menu Edit entry is available without incorrectly requiring it to be marked as the active context. The desktop overflow test targets the semantic Desktop workspace navigation, not its hidden width-measurement clone.


**PR #449 live integration CI follow-up:** The full-stack metadata-save test now follows Edit-first startup. After opening a comic, it verifies the Edit contextual navigation and edits the already-visible metadata field directly, then saves through the canonical Save menu action. It continues to verify the persisted ComicInfo.xml metadata through the live API.


**Edit navigation and Tags selection rules:** Edit remains enabled as a navigation action in every workspace menu unless workspace navigation is globally locked by an active operation or save. Returning to Edit activates the only selected comic when exactly one is selected; with zero or multiple selected comics it activates the first file in the displayed list. An empty list returns to the clean Edit empty state. The selection is then cleared. Tags remains disabled until the active comic has a successful inspection, and the first-result fallback is not treated as an explicit selection. Desktop and mobile browser regressions cover the Tags guard, and desktop regressions cover all four Edit return cases. Frontend-only; no API, database, or archive behavior changes.


**Explicit More menu boundary:** The shared menu library supports a structural More marker. Workspace-specific menus place it after their primary controls: Start and Edit for Auto Run/Bulk Edit, and Start, Refresh Preview and Edit for Rename/Move. Options after the marker always render inside More; preceding options retain measured responsive overflow. The marker itself is not rendered or actionable. Unit and desktop browser regressions cover forced More placement and legacy responsive behavior. Frontend-only; no API, database, or archive changes.


**File selection status labels:** Auto Run status badges in the shared file list no longer use a fixed maximum width or ellipsis clipping. Labels such as Unchanged remain fully readable at desktop and mobile widths. The Auto Run file-list browser regression asserts the status text and non-clipping styles. Frontend presentation only.


## Auto Run workspace menu placement, 2026-12-28

The Auto Run workspace menu now keeps Start as its only primary action. Edit, Bulk Edit, Rename and Move are placed after the structural More marker and always appear under More in that order. This is a frontend presentation-only change; action IDs, handlers, selection behavior and backend operations are unchanged. A focused unit regression verifies the explicit boundary and resulting visible/overflow groups.


## Phase 4, archive lifecycle and filesystem hygiene, owner-approved 2026-12-29

Phase 4 is approved with expanded scope. It will audit temporary, staged, rollback, backup, conversion, and destination-file lifecycles across Metadata Editor saves/deletes, Bulk Edit, Auto Run, Rename, Move, cover replacement, legacy metadata migration, and duplicate ComicInfo repair. Bulk Edit and Auto Run are traced through their shared metadata-save path.

The implementation may introduce a shared single-archive install/rollback helper only where the same safety contract genuinely applies. Existing archive-write locking, operation-specific validation, database boundaries, Move's multi-file hard-link rollback, and Rename's path-rename rollback remain separate. The goal is to avoid unnecessary full-archive copies and ensure successful or ordinarily failed operations do not leave orphaned temporary files.

Recovery data must remain if restoration fails, with its exact location reported. No blanket deletion of hidden or temporary-looking files is allowed. Any audit of existing mapped-folder leftovers must distinguish active operations, safe-to-delete artifacts, and ambiguous recovery files. Failure-injection tests must verify original-byte preservation, cleanup, and recovery-artifact retention. Implementation and regression tests remain pending; no application code has changed in the scope-approval update.


## Phase 4 implementation, archive lifecycle and filesystem hygiene

Initial Phase 4 implementation merged in PR #508. The source-level stale-artifact audit and practical filesystem scope are complete in PR #510. Phase 4 is Complete.

- Added a shared single-archive staged installer. It uses a same-directory hard link to retain the original without copying its bytes, with a same-directory rename fallback for filesystems that do not support hard links.
- Metadata Editor save/delete, Bulk Edit, Auto Run, and cover replacement continue to use their existing shared metadata-save paths. CBZ metadata save and delete now use the shared installer for rollback preservation and final-path validation. CBR-to-CBZ conversion remains a distinct path: install the new CBZ, validate it, then delete the source CBR.
- Legacy metadata migration and duplicate ComicInfo repair now use the shared installer and validate the installed destination before discarding the original.
- Move remains a multi-file hard-link transaction. Rename remains a path-only rename transaction. Neither copies complete archive contents.
- Added failure-injection tests for successful cleanup, validation rollback, hard-link fallback, install failure, restoration failure and retained recovery data, plus metadata-save and duplicate-repair final-path validation.
- Conversion and CBZ staging backends remain responsible for their own temporary files. Existing cleanup tests are retained.

PR #508 merged as commit 22580b128300ddee8207a6b1d0360bd957ab790e. Application CI run #2518 passed all jobs, including 567 backend tests on Python 3.11, backend matrices on Python 3.12 and 3.15, frontend/browser tests on Node 22 and 26, repository integrity, Compose, branding, Docker build and smoke test. The post-merge Application CI run #2519 completed successfully. No existing mapped-folder files were scanned or automatically deleted. The unused safe_files.replace_file_atomically utility and its isolated tests were removed after the production call-graph audit. The source-level stale-artifact audit and practical filesystem review are complete in PR #510. Phase 4 does not require a matrix of every host or network filesystem.


### Unused full-copy replacement utility removed

The repository call-graph audit checked all 49 backend production Python modules. No production module referenced safe_files.replace_file_atomically or sha256_file; the only references were the utility's own isolated test file. Both the unused utility and those isolated tests are removed in the Phase 4 PR. Active archive workflows use their existing staging code and the shared rollback-safe installer instead.


### Phase 4 completion, 2026-12-29

**Status: Complete.** PR #508 delivered the shared rollback-safe single-archive installer and regression tests. PR #510 completed the source-level stale-artifact audit and corrected the phase acceptance criteria to the practical Docker application scope.

- Archive staging, install, final-path validation, ordinary rollback, and recovery-artifact retention are covered by regression tests.
- Metadata save/delete, legacy migration, and duplicate ComicInfo repair use the shared installer. Bulk Edit, Auto Run, and cover replacement use the existing metadata-save path.
- Move retains its separate multi-file hard-link transaction. Rename retains its path-only rollback.
- App-owned staging and rollback prefixes were inventoried. Normal cleanup paths were traced. No startup sweeper or age-based deletion was introduced because ambiguous rollback data must be preserved.
- No mapped comic folders were scanned, cleaned, or modified.
- The shared installer uses same-directory operations and has a rename fallback when hard-link preservation is unavailable. Move continues to require source and destination on the same filesystem with hard-link support, as documented.
- Validation passed: PR #508 Application CI #2518, including 567 Python 3.11 backend tests, Python 3.12/3.15 backend jobs, Node 22/26 frontend/browser jobs, repository integrity, Compose, branding, Docker build, and Docker smoke test. Post-merge Application CI #2519 and #2521 passed. PR #510 documentation CI #2522 passed.

No exhaustive host/network filesystem compatibility matrix is required for this application. Unusual network or mounted filesystems remain subject to their own hard-link and rename guarantees. Phase 4 is complete within this documented scope.


## Phase 5, service/API layering, 2026-12-29

**Status: Complete in merged PR #514.** Implementation was developed on branch `refactor/phase-5-service-boundaries`, based on main commit `0efa7c248842e2bc4403bcd543841ab5df461c95`.

Approved scope: extract ComicVine orchestration into `services/identification_engine.py`; move mapped-comic inspection, Rename, and Move operations into service modules; remove API/FastAPI dependencies from affected services using framework-independent application errors; keep API request validation, routes, and response mapping in `api/providers.py` and `api/files.py`; and add regression tests plus architecture documentation.

Preserved behavior: Manual Identify and Auto Run remain distinct execution lifecycles and share the existing identification workflow decisions. Rename's path rollback, Move's multi-file no-overwrite hard-link transaction, and the Phase 4 single-archive transaction remain separate. API response contracts, ComicVine thresholds and saved-ID verification, cache/rate-limit behavior, job persistence/retry, and database schema are unchanged by design.

**Verification:** Application CI #2540 passed all 10 jobs. Backend suite: 567 passed on Python 3.15. Frontend identification/unit and browser workflows passed on Node 22 and 26; full-stack browser integration passed on Node 26. Repository integrity, Compose configuration, branding validation, Docker image build, and Docker smoke test passed.


## Shared application contract

**Status: Implemented in the Phase 6 PR.** The backend exposes `GET /api/app-contract` as the source of truth for the 500-comic bulk limit, rename defaults and allowed padding values, and Auto Run job/item lifecycle states. The frontend consumes it through a typed loader with an offline fallback. Rename settings and rename requests now share the same padding validator. Cover preview ETags and local cover-hash cache keys reuse the existing lightweight file fingerprint service. Workspace action IDs remain frontend-owned. No database schema or existing API response shape was changed.


## Phase 6, shared application contract, 2026-12-29

**Status: Complete in merged PR #515.** The backend owns the shared application contract exposed by GET /api/app-contract: the 500-item operation limit, Rename filename defaults and padding choices, and Auto Run job/item lifecycle states. The frontend loads the contract with a startup fallback and uses typed item statuses. Rename settings, request validation, and service execution share one padding validator. Cover-preview ETags and local cover-hash cache keys reuse the common lightweight file fingerprint function. Workspace action IDs remain frontend-owned.

No database schema, dependency, generated API client, full-archive hash, or existing API response-shape changes were introduced. Regression tests cover contract values, padding validation, defaults, cache fingerprint reuse, and service/API boundaries.

**Verification:** PR Application CI #2551 passed all 10 jobs, including 579 backend tests on Python 3.15, frontend identification/build and Playwright workflows on Node 22 and 26, full-stack integration, repository integrity, Compose, branding, Docker build, and Docker smoke test. Post-merge Application CI #2552 passed all jobs; Docker image build/publish passed, and the post-merge smoke-test step was skipped by workflow design. The Phase 7 status-only correction in PR #516 passed documentation CI #2553 and post-merge CI #2554.


## Unified pending metadata changes

Manual Edit drafts and selected Auto Run Dry Run proposals share the same path-keyed pending metadata map. Dry Run proposals are registered as pending as soon as their results are restored, so the comic row is highlighted immediately on return without requiring another click. Existing manual edits on the same comic are preserved unless a proposed field explicitly replaces them. Green and amber field colors continue to reflect whether the original value was empty or already populated. Reject Changes clears both the shared pending record and selected proposal fields, so discarded proposals stay cleared after switching comics. The Auto Run `Changes` label remains workspace-only.


## Official Series pending-change visibility

The pencil control beside Series now reflects the hidden Official Series field's pending state. It uses the same field comparison as the input, green for newly populated values and amber for replacements, so a pending change remains discoverable while the field is collapsed. Browser regression coverage checks the neutral and green states, plus amber replacement on an existing Official Series value.


## Settings reload hydration correction, 2026-12-30

The post-merge Application CI run for PR #531 exposed a second Settings reload regression. The settings API returned the saved filename format and padding, but a competing frontend initialization effect could reset the displayed values to application-contract defaults. The follow-up removes that duplicate state initialization and keeps the settings endpoint authoritative for persisted preferences. The browser regression now checks both the completed API response and the rendered Settings values. Verification is pending in the follow-up PR.


## Unified comic record migration planning, 2026-12-30

A source review identified overlapping frontend metadata ownership: inspection results in `results`, path-keyed `pendingMetadataChanges`, a separate `identifiedMatches` context store, MetadataEditor-local drafts, and separate complete-payload builders for Edit, Save All, and Bulk Edit. The backend save service, archive transaction, serializer, and verifier are already shared across workspaces from PRs #530 and #531. The remaining consolidation is frontend record ownership, canonical normalization, duplicate payload construction, and save orchestration, not backend save implementation.

The approved direction is one stable per-comic record containing immutable normalized inspection baseline and mutable current metadata. Every workspace updates that current value through one edit operation. Field colors are derived from baseline/current comparison. The baseline is display/comparison-only and never supplies save values.

Pages must remain absent when inspection found no ComicInfo page metadata. Archive image names are not a source for generated ComicInfo Page records. Existing page lists are replaced as a whole when edited, explicit clearing stays empty, and PageCount remains independent.

**Migration implementation:** The detailed phased migration and deletion inventory is in `docs/UNIFIED_COMIC_RECORD_MIGRATION_PLAN.md`. The initial Phase 1 Pages normalization slice is implemented on branch `unified-comic-record-phase-1-pages` and awaits CI verification. PR #533 was closed without merging; its empty-Type verification correction is included in the new canonical implementation.


## Unified comic record migration, Phase 1 Pages implementation

The first implementation slice is in branch `unified-comic-record-phase-1-pages`, based on main commit `f46d9f18527f55baa22158a26d341b66612ca142`.

- Added `normalize_comicinfo_pages` as the backend canonical Pages representation. XML inspection, fresh serialization, and post-write verification use it.
- Canonicalization collapses whitespace in Type, applies the pinned v2.0 defaults (Story, false, 0, and -1 dimensions), omits blank Key and Bookmark attributes, and preserves false and zero values.
- Removed the frontend's duplicate page normalizer and its fallback that fabricated Story records from archive image filenames. Missing Pages now display no page metadata rows and remain `null` on unrelated saves.
- Added backend unit/API regressions and a browser regression for absent Pages.
- At the time of this initial Pages slice, scalar normalization and the frontend record migration were still outstanding. Scalar normalization was subsequently completed in merged PR #536, and the unified record/workspace migration was completed in merged PR #537. The full migration and post-merge verification are complete.


## Unified comic record migration, Phase 1 scalar normalization

Merged PR #536 adds one backend `normalize_comicinfo_metadata()` boundary on top of the Pages canonicalizer. XML inspection, fresh XML serialization, and post-write verification use the same scalar normalization. Constrained integer formatting is canonicalized, blank values become null, enum and decimal constraints are validated, Issue Number remains text, and meaningful zero values are preserved. PR CI run #52717832435 and post-merge Application CI run #52718760114 passed. The per-comic record/workspace implementation was subsequently completed in merged PR #537 and verified by post-merge Application CI run #2674.


**PR #536 CI failure review:** The first backend run reported 584 passed and one failure. The failing archive-inspector test showed that inspection must return invalid embedded enum values so the separate XSD check can report `metadata_schema_valid=False`. The normalizer now preserves invalid scalar text in inspection mode and enforces the same scalar constraints strictly for serialization and save verification. A focused regression covers both sides of this contract. The corrected PR CI and post-merge Application CI both passed.


## Unified comic record implementation, merged PR #537

The per-comic record and shared workspace actions are implemented in merged PR #537 (`6e4c829573c551bddb22f85d8c49f9769d6f2cc8`), based on main merge commit `d475115412f08513543c2373c107eee6f98c6303`. PR Application CI run #2671 passed the reviewed application changes. Post-merge Application CI run [#2674](https://github.com/jerrykid480/comicforge/actions/runs/52728443644) passed all nine jobs on the exact merge commit, including backend tests, frontend build/unit/browser/full-stack integration, repository integrity, branding, Compose, and Docker build/publish.

- Each successful inspection creates a stable-ID record with immutable baseline, mutable current metadata, metadata-free inspection context, series year, and staged cover replacement. The old inspected metadata object is not retained as a second editable source.
- `MetadataEditor` is controlled by the record. Manual field edits, explicit clears, and Pages list replacements use `applyComicEdit()`.
- Auto Run Dry Run accepted proposals and Bulk Edit use the same record edit action. Auto Run normal jobs continue using the existing shared backend save service.
- Individual save, Save All, save-before-select, and Bulk Edit use `saveComicRecordById()` and `buildComicSavePayload()`. The complete payload is built from current record values only.
- The path-keyed `pendingMetadataChanges` map, `PendingMetadataDraft`, editor draft synchronization, and duplicate Edit/Save All/Bulk payload builders are removed.
- Pending state and green/amber status are derived from baseline/current comparison. Successful save rebases the baseline; failed save retains current edits. Rename and CBR-to-CBZ path changes preserve record identity.
- Unit tests cover record lifecycle and payload semantics. Playwright adds a Save All regression; existing cross-workspace Auto Run/Edit, Bulk Edit, cover, and save-before-select workflows exercise the migrated state.

**Path-lookup audit resolved:** Active selection, filesystem/API operations, and view-only lookups legitimately use the current archive path as a location identifier. Auto Run completion callbacks resolve the path to the current ComicRecord before applying edits. Edit and save mutations use stable record IDs. These path references are not a second metadata state store and do not need to be replaced.


**PR #537 first CI review:** The first Application CI run passed backend tests and repository integrity but failed frontend tests/build. Root cause was removal of `dependencies` and `devDependencies` from `frontend/package.json` while the lockfile remained unchanged, so `npm ci` did not install React or the frontend toolchain. Restored the dependency declarations from main. TypeScript also rejected the stable record ID during rebase because the default UUID parameter inferred a narrower template-literal type; explicitly typed the parameter as `string`. Fresh CI is required to verify both corrections.


**PR #537 second CI correction:** With dependencies restored, TypeScript identified an unknown-valued series-year fallback in the Auto Run snapshot and an incomplete ComicRecord object constructed inside MetadataEditor. The fallback is explicitly stringified, and comparison/status helpers now accept a narrow record-comparison view rather than requiring inspection context. MetadataEditor no longer fabricates a partial full record or accepts an unused record ID. Rerun CI is pending.


**PR #537 third CI correction:** The comparison-view refactor removed the unused `recordId` prop from the type and call site but left it in the component's destructured parameters. The latest TypeScript build caught the stale reference, which is now removed. Full CI rerun is required.


**PR #537 shared save side-effect correction:** Successful cover replacement now invalidates the cover preview inside `saveComicRecordById()`, so individual Save, Save All, and save-before-select share the same refresh behavior. A Playwright regression covers Save All with a staged cover replacement.


**PR #537 source-of-truth correction:** Save requests now use only `record.seriesYear`. The former fallback to `identifiedMatches.volume.start_year` was removed because accepted proposals already update the record, and consulting match state during save could restore a cleared value. Both JSON and cover-save routes use the same record value.


**PR #537 record-ID edit routing:** The duplicate path-based edit wrapper is removed. MetadataEditor changes bind to the active record ID, Bulk Edit already supplies record IDs, and Auto Run resolves its path callback to a record ID before applying accepted proposals. The shared App mutation action now accepts one record ID and one change object.


**PR #537 browser regression correction:** The first Save All cover-preview test timed out because it created only one pending comic, while the product exposes Save All only for two or more pending records. The test now uses two comics, with a cover replacement on the active second comic, and invokes Save All (2). This is a test-fixture correction; the save implementation was not changed for this failure.

## Auto Run uses the inspected ComicRecord snapshot, 2026-12-30

**Approved behavior:** Archive metadata inspection occurs when a comic is opened or added to the file list. After that, Edit, Auto Run, and Bulk Edit use the same ComicRecord current metadata. Auto Run must not inspect the archive again to establish a metadata baseline, including at job submission, worker execution, or retry.

**Implementation:** Initial inspection captures a lightweight archive fingerprint alongside its metadata and inspection context. Auto Run submission persists the current record metadata, series year, metadata source, filename-derived field list, and inspection-time fingerprint. The API checks the fingerprint under the archive write lock and rejects a stale record instead of replacing its snapshot. The worker uses that persisted snapshot for identification, comparisons, and the complete save payload. It checks the fingerprint before processing and again before writing, but never reads archive metadata to rebuild the record. Retry reuses the original snapshot and fingerprint. If the archive changed, retry is rejected and the comic must be reopened or re-added to establish a new record.

**Post-save behavior remains intentional:** The shared save service verifies the newly written XML and archive, then returns the updated inspection and fingerprint. The frontend rebases the existing ComicRecord from that verified saved result while preserving its stable ID. This is output verification and rebase, not a second inspection of the old metadata source.

**Regression coverage:** Auto Run processor tests reject any archive inspection and verify record metadata is used. Job API tests verify submission and retry preserve the same snapshot, validate fingerprints under the archive write lock, and reject changed archives without reinspection. The initial inspection fingerprint and post-save fingerprint keep subsequent Auto Run operations tied to the current verified archive.


## Browser compatibility: ComicRecord ID generation, 2026-12-30

**Root cause:** Opening files or directories creates a ComicRecord. Its default ID argument called `globalThis.crypto.randomUUID()` directly. That method is unavailable in some browser contexts, notably contexts that do not meet the Secure Context requirements, so the call threw before the inspection results could be added to the workspace.

**Correction:** Prefer `crypto.randomUUID()` when available, otherwise generate a UUID-shaped ID with `crypto.getRandomValues()`. Retain a timestamp/counter/random fallback for environments without the Web Crypto API. Record identity remains frontend-only and does not change the metadata or save contracts.

**Regression coverage:** Exercise record creation with `randomUUID` absent but `getRandomValues` available, and with the Web Crypto API unavailable. Verify IDs are valid and distinct. The fix does not alter file or directory browsing behavior.


## Auto Run recovery applies proposals to restored records, 2026-12-30

**Root cause:** When Auto Run recovered a job while the Edit workspace had no inspected records, `onRestoreFiles` scheduled the newly inspected records with React state and returned. Auto Run immediately replayed saved Dry Run proposals. The App-level path lookup still saw the previous render's empty `results` array, so the proposal was silently dropped even though the Auto Run item could show `Changes`.

**Correction:** Keep a synchronous ref to the current inspection results alongside React state. The restore callback publishes freshly inspected records to that ref before scheduling the state update, and shared record lookup/edit actions read the ref. This preserves the single ComicRecord source of truth and avoids timing delays or duplicate metadata state.

**Verification status:** The existing browser test covers ordinary Dry Run proposal application and editor indicators. A dedicated recovered-job browser regression remains to be added; do not treat the recovery path as independently test-verified until that coverage and CI pass.


## ComicTagger-compatible Pages workspace, 2026-12-30

**Implementation status:** Implemented and verified in PR #562. Application CI run #52899012790 completed successfully, including repository integrity, backend tests, frontend build/unit/browser workflows, full-stack browser integration, branding and Compose validation, Docker build, and Docker smoke test.

The Technical & Pages tab opens a dedicated workspace with horizontal page rows, on-demand thumbnail previews, inline Type, Bookmark, and DoublePage controls, drag-and-drop reordering, and up/down controls. The top Back to Edit control returns to the regular editor. There is no bottom navigation action and no separate Pages save operation.

Inspection now builds the default Page list from naturally sorted archive image entries, preserving existing Page records in archive-image order while appending defaults for missing archive images. If no FrontCover exists, the first displayed page receives that type. Only archive directory metadata is read; page image payloads are not extracted. The resulting Pages list is initialized as both current and original ComicRecord metadata to avoid inspection-only pending changes. Page rows are displayed by their Image value, which represents display order; the underlying Page record order retains archive-image identity. A default display-index collision is resolved with the next unused index to preserve unique Image values.

Page rows now request small 160×220 maximum thumbnails when the workspace opens. Clicking a thumbnail requests a larger 900×1200 maximum preview in the existing cover-style lightbox. The page-preview endpoints return `Cache-Control: no-store` and do not use the persistent application cache. The larger image is not requested until clicked. No persistent page-thumbnail cache or cleanup system is included. Double-page detection remains a separate optional future operation.

## Shared ComicRecord comparison, implemented, 2026-12-30

**Status: Implemented in the shared comparison follow-up PR.** App now calculates one structured comparison from each ComicRecord and the canonical metadata contract. MetadataEditor receives that result and no longer maintains separate dirty-state calculations for fields, Pages, Series Year, or staged cover state.

The comparison includes serialized ComicInfo scalar fields and complete Pages state. It excludes Series Year and read-only legacy extensions, includes serialized read-only PageCount and OfficialSeries, and includes publication Year. Staged cover replacement is tracked separately as an archive modification that contributes to overall pending state.

All pending-state surfaces use the shared result: file-row highlighting, pending counts, Save/Save All eligibility, editor field colors, tab indicators, change counts, and Rename/Move guards. Rename and Move retain the save-or-reject gate, including for cover-only changes. Bulk Edit can select and open with pending Edit changes without a pre-save gate; it applies updates to the current ComicRecord and saves through the shared complete payload. Auto Run's backend proposal/no-op comparison remains separate.

Regression tests cover the comparison contract and Bulk Edit selection with pending changes. CI verification is recorded in the PR and updated after the required workflows complete.


## Cover replacement tab indicator, 2026-12-30

The **Technical & Pages** tab now shows its green pending-change dot when a cover replacement is staged. This is a deliberate exception to the XML-persisted-field rule because the Replace Cover control is located on that tab. The dot uses OR semantics with existing XML/Pages changes, so removing or saving the cover clears only the cover contribution and does not hide a remaining XML-driven change. Cover replacement remains outside ComicInfo.xml metadata comparison and inside overall pending archive state. Regression coverage verifies cover-only activation, removal, and coexistence with an XML-driven Technical & Pages change.


## Desktop landscape workspace height

Removed the conflicting viewport-derived minimum height from desktop `.workspace-columns`. The columns now shrink within the fixed-height desktop workspace and use their existing flex sizing, leaving scrolling to the file list and metadata panel. A browser regression covers rotation from mobile portrait to desktop landscape and back, and verifies the columns remain inside the visible workspace.


## Galaxy landscape viewport follow-up

The prior desktop height change removed the columns' minimum-height floor but did not guarantee that the app shell matched the browser's visible viewport. The new follow-up uses `window.visualViewport.height` to size the desktop shell and listens for viewport and orientation changes. Browser regression now verifies both full visible-height coverage and the columns' bottom alignment, including a simulated browser-chrome viewport reduction. CI verification pending.


## Galaxy S25 mobile rotation investigation

The user reports that the workspace panels remain clipped after rotating the Galaxy S25 to landscape, while desktop browser resizing switches layouts correctly. PRs #550 and #551 did not resolve the physical-device issue. Review found that the prior rotation regression used Playwright's default desktop Chromium context and only changed its viewport size. It did not enable mobile device emulation, touch input, an Android user agent, or screen orientation changes. A new Android mobile-device emulation regression is being added to exercise portrait-to-landscape-to-portrait transitions and assert that the shared workspace panels fit within the visible viewport. This is test coverage and investigation only, not yet a confirmed fix. Keep the existing single responsive application; do not create a separate mobile implementation.


## Android desktop-site zoom investigation

The Galaxy S25 report includes a second reproduction clue: enabling the browser's Desktop site mode and zooming causes the dark page background to appear over the lighter workspace panels. The Android desktop-site zoom regression reproduced the cause: at 1.5x page scale, `visualViewport.height` was smaller than `window.innerHeight`, and the desktop `.app-shell` followed the smaller visual viewport, shrinking the workspace. The correction now uses `window.innerHeight` while the visual viewport scale differs from 1, and uses `visualViewport.height` at scale 1 so browser-chrome resizing remains supported. This keeps the desktop workspace tied to the layout viewport during pinch zoom without adding a separate mobile implementation. The user confirmed the merged short-landscape correction on the physical Galaxy S25: both work panels now fill the available landscape browser window. The pinch-zoom behavior remains covered by Android desktop-site emulation. Post-merge Application CI #2731 passed all nine jobs on the PR #553 merge commit.


## Short landscape workspace sizing follow-up, 2026-12-30

Review of the Galaxy S25 report identified that the desktop-width layout retained full desktop vertical spacing on short landscape screens: 48px content padding above and below, a 36px header bottom margin, and a 58px workspace navigation row plus its 14px margin. This consumed a substantial portion of the available landscape height before the work areas began. The previous Android rotation regression also checked panel containment but did not require the selected-files and metadata panels to fill the workspace columns.

The follow-up adds a short-landscape density rule for desktop-width viewports at 600 CSS pixels high or less, reducing only vertical chrome spacing. The Android rotation regression now checks both panels' top and bottom alignment with the workspace columns and asserts the compact spacing is active. Preserve the single responsive application. The user has confirmed that the merged correction works on the physical Galaxy S25. PR #553 CI and post-merge Application CI #2731 both passed all nine jobs.


## File and directory inspection activity indicator

The mapped file picker now displays an animated, accessible activity indicator in its listing area while selected comics or a directory are being inspected. When a comic is opened by double-click, the same indicator appears in the workspace while the picker is closed. It uses the existing `inspecting` operation state, so file selection and directory discovery/inspection stay synchronized with the existing request lifecycle. The indicator reports activity without inventing a percentage or item count because the inspection API does not currently expose incremental progress. Reduced-motion preferences disable the animations while retaining a clear static busy state. Browser regression coverage delays the inspection endpoints and verifies the indicator appears for both workflows and clears when inspection completes.


## Legacy metadata migration source notice

PR #558 adds source-aware wording to the successful legacy metadata migration notice. CI verification is pending. The notice identifies the source format or formats. When MetronInfo is one of the sources, the notice additionally states that the MetronInfo file was retained in the archive. Backend migration results expose a dedicated ordered `source_formats` list, separate from `removed_formats`; this preserves the distinction between imported and removed formats. Regression coverage includes individual formats, mixed sources, MetronInfo retention, and non-MetronInfo wording.


## Official Series and Official Issue identity fields

OfficialIssue mirrors the established OfficialSeries behavior. It is a ComicForge-owned XML extension, appears under Issue number through the same collapsed pencil and expanded editor pattern, and has the matching copy action from the current Issue number draft. Both extension fields participate in normal save, comparison, pending indicators, and Bulk Edit. Manual Identify and Auto Run prefer OfficialIssue for publication-number searches when populated. The existing ComicVine match-destination preference controls both extensions, preserving standard Series and Number when enabled and placing matched values in the corresponding Official fields. The pinned upstream ComicInfo v2.0 XSD remains unchanged.


## Pages workspace automatic double-page detection

**Implementation status: Implemented in PR #564.** Application CI run #2772 passed all nine jobs on implementation commit `8b7ad4f806203e20f0316bf40f90d7f207041d61`. The Pages toolbar now includes **Auto Detect Double Pages**. Clicking it scans archive images in natural order, updates DoublePage plus the computed ImageSize/ImageWidth/ImageHeight attributes for readable images, preserves existing true flags, and reports scanned/skipped totals. It uses a mapped-file POST endpoint, processes one image at a time, applies results to the existing ComicRecord, and relies on the standard save workflow. It does not run during inspection or workspace opening and does not create extracted files or a persistent cache. CBZ/CBR service tests, API coverage, and an end-to-end Pages workflow regression have been added.


## Page-list finalization after legacy metadata, 2026-12-31

**Implementation status:** Implemented in the inspection follow-up PR, pending Application CI. Mapped-file inspection now defers default Page-list generation until after legacy migration or preview metadata selection. The final pass uses the naturally ordered archive image count, preserves existing XML or converted Page records, appends missing defaults, and assigns FrontCover under the existing rule. No page image payloads are read. Direct archive-inspector callers retain their existing default behavior.


## Pages workspace double-page count feedback

The Pages header now shows the current count of `double_page: true` records from the ComicRecord. The Auto Detect result reports only newly detected spreads, not the total number of scanned candidates. Existing true flags remain preserved. This is a presentation-only correction and does not change comparison, ComicRecord, or save behavior. A browser regression covers an already-marked page that is also detected and a second page newly detected.


## Pages workspace header summary, 2026-12-31

The Pages header shows only the ComicRecord page count and current DoublePage count, for example `221 pages · 4 double-page spreads`. Do not show archive-image count because it duplicates the page count. After Auto Detect, show a concise separate result such as `Auto Detect: 2 new`; during scanning show `Auto Detect: scanning...`. Preserve skipped-image feedback when applicable. This is presentation-only and does not change detection, ComicRecord ownership, comparison, or saving.


## Auto Run Dry Run preserves Page records, 2026-12-31

Auto Run returns a complete proposed writer payload, which includes the structured `pages` list from the ComicRecord. The frontend excludes `pages` from editable Dry Run proposals because Page records are not scalar ComicVine metadata fields. Applying a Dry Run proposal preserves `ComicRecord.metadata.pages` as an array. Normal Auto Run explicitly copies the baseline Page list into its complete save payload. Regression coverage verifies the Dry Run Pages workspace remains enabled and that a normal Auto Run save payload preserves existing Page records and their `DoublePage` flags.


## OfficialSeries filename token

The Settings filename formatter and per-rename formatter both offer `{officialseries}`. It resolves from the saved ComicInfo `OfficialSeries` extension (`official_series` in the metadata record) and uses the shared backend filename formatter, preview, sanitization, and rename validation. The default filename format is unchanged. Backend regression coverage verifies the token against an archive containing an OfficialSeries value.


## Mobile Rename formatter layout regression

On narrow screens, the additional `{officialseries}` token wraps the filename-field chips, placing the Done button within the mobile navigation's hit area. The mobile navigation uses z-index 55 while generic dialogs use z-index 20. Give the nested Rename formatter backdrop z-index 60 so the dialog correctly overlays the navigation. The mobile browser regression verifies the OfficialSeries token and closes the formatter through Done. CI verification is pending.
