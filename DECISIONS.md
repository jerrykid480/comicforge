# ComicForge Decisions

Use this file for accepted behavior and explicit owner direction. Current implementation detail belongs in [ARCHITECTURE.md](ARCHITECTURE.md); current status and work belong in [PROJECT_STATUS.md](PROJECT_STATUS.md) and [ROADMAP.md](ROADMAP.md). Historical proposals are not automatically approved decisions. The current data ownership summary is in [docs/DATA_MODEL.md](docs/DATA_MODEL.md).

This is the current register of project decisions that should guide future work. It is deliberately limited to decisions that are supported by the current implementation or clearly recorded project-owner direction. Historical technical proposals are not automatically decisions.

## Current product and deployment decisions

| Topic | Decision | Status |
|---|---|---|
| Archive lifecycle and filesystem hygiene | Phase 4 audits staged, temporary, rollback, backup, and conversion artifacts across metadata save/delete, Bulk Edit, Auto Run, Rename, Move, cover replacement, legacy migration, and duplicate ComicInfo repair. Avoid unnecessary full-archive copies. Successful and ordinary failed operations clean owned temporary artifacts; preserve and report recovery data when rollback fails. Keep Move's multi-file rollback and Rename's path rollback separate unless a demonstrated defect requires change. Never automatically delete ambiguous hidden/recovery files. Remove unused full-copy replacement helpers only after a full production call-graph audit. | Complete in merged PRs #508 and #510; acceptance is the documented standard CI/Docker and source-level artifact audit scope |
| Service/API layering | Keep FastAPI request/response handling in API modules. Service modules must not import FastAPI or API route modules; use framework-independent application errors mapped at the API boundary. Auto Run calls identification and inspection services directly. Keep Manual Identify and Auto Run lifecycles distinct while sharing identification decisions. Keep Rename path rollback, Move multi-file hard-link rollback, and single-archive installation separate. | Complete in merged PR #514; Application CI #2540 passed |
| Identify workspace dismissal | Use the shared icon-only X control used by other workspace and modal headers. Preserve the accessible name and existing close handler; do not add a text Close label or footer Cancel action. | Approved and implemented in this follow-up |
| Selected Files row layout | Keep the filename/details column flexible, reserve natural width for Auto Run status labels, and keep the inspection checkmark separate. Status text must remain fully visible. Do not change selection controls, row activation, paging, the mobile drawer, or swipe navigation as part of layout fixes. | Approved and regression-tested in the Selected Files layout follow-up |
| ComicVine request scheduling | Apply a persistent, endpoint-scoped rolling budget of 10 requests per 10 seconds and 200 requests per hour per normalized resource, matching the behavior observed in ComicTagger for a personal API key. Store request timestamps and a non-reversible API-key identity in the durable application database, not the disposable response cache. Count every outbound attempt, but not cache hits or coalesced requests. Keep adaptive provider backoff because the 10/10-second burst value is not an official ComicVine guarantee and other clients may share the key. | Approved and implemented in merged PR #403 |

| CI dependency maintenance | Use weekly Dependabot updates for GitHub Actions, backend Python dependencies, frontend npm dependencies, and Docker base images. Group minor/patch updates, leave major updates individually reviewable, pin workflow actions to verified commit SHAs, and retain explicit project review before merging dependency updates. | Implemented in merged PR #384 |
| TypeScript 7 focused test compilation | File-list `tsc` invocations in isolated frontend tests must use `--ignoreConfig` when supplying their own compiler options. Keep the production project build using `tsc -b` and its project configuration. | Verified in merged PR #398 and post-merge CI run #1852 |
| Frontend React and TypeScript major upgrades | Upgrade React, React DOM, `@types/react`, and `@types/react-dom` as one coordinated set. TypeScript major upgrades must pass the production TypeScript build, including explicit declarations for Vite CSS side-effect imports. Do not merge partial React-family upgrades. | Implemented and verified in merged PR #398 |
| Docker image build classification | Keep application tests driven by non-documentation changes, but rebuild and publish the image only when a file consumed by the Docker build changes. Exclude frontend/backend test assets, Playwright configuration, Compose configuration, and CI-only files from image-change classification. Preserve one Docker build per eligible run, PR smoke tests, and main-only publishing. | Approved 2026-12-27; implementation in current CI follow-up PR |
| Product identity | The user-facing product identity is configured through root `branding.json`. | Implemented |
| Open Files selection | In the Open Files picker, double-clicking one comic file immediately inspects that single file and closes the picker. Keep checkbox selection and **Open selected files** for multi-file selection. | Implemented in the current follow-up |
| Persistent configuration | The canonical container configuration mount is `/config`. | Implemented |
| Fresh database rollout | The database ownership redesign will be tested from a newly created Docker `/config`. Existing user data does not need to be preserved or migrated. Do not build a copy-forward migration solely for old cache-resident ComicVine or Move history. Preserve current behavior for newly created data and verify schema initialization. | Approved by owner 2026-12-27; implementation in PR #373 |
| Application preferences | Store rename format, issue and volume padding, identification result layout, and Auto Migration toggle in the dedicated `/config/settings.sqlite3` database. Seed the database with the current application defaults. Do not import, read, or modify the former `settings.json` runtime file. Keep preferences separate from cache storage and cleanup. | Approved, implemented in PR #319 |
| ComicVine initial search Title preference | Keep one persistent SQLite preference, default ON. For manual identification, apply it while constructing the initial `query` before sending the backend request: Series plus Issue title when ON, Series only when OFF. Show that selected query in Stage 1. Keep Title as separate metadata for candidate matching. Pass a provider-query override based on the selected query so backend query construction cannot re-add Title when OFF; preserve the existing Year rule. Apply the same persisted preference to Auto Run using its queued snapshot, without changing its existing Series ranking input. Expose the preference through a compact magnifying-glass control immediately after the Issue title label, with a popover that stays open while the pointer moves from the icon into the popover, uses hover/focus on desktop and tap-to-toggle on touch devices, and closes on outside interaction, Escape, or selection. Size the icon to the label text, not the input field or Identify action buttons. Do not provide a Year toggle. | Approved, implemented in merged PR #331 |
| Official series and issue identity | Keep editable ComicForge-owned `<OfficialSeries>` and `<OfficialIssue>` XML extensions. Manual Identify and Auto Run prefer trimmed OfficialSeries for series searches and OfficialIssue for publication issue-number searches, falling back to Series and Number respectively. The existing persistent Inspection setting (same stored preference, default OFF) controls both destination fields. OFF proposes the matched ComicVine volume name in Series and publication number in Number; ON preserves both standard fields and proposes the matched values in OfficialSeries and OfficialIssue. Use the shared metadata proposal builder for Manual Identify and Auto Run. Display each extension with the same collapsed pencil, expanded copy icon, editable input, pending-value color, and copy-from-current-draft behavior. Copy controls are visible only while their respective editor is expanded and never save automatically. Keep both extensions separate from the standard ComicInfo v2.0 schema, removing only these recognized elements from the validation copy. | OfficialSeries implemented in PR #354 and PR #401; OfficialIssue implementation in this PR |
| Rename preview editing | Generate each proposed filename from the saved format by default, then allow a per-comic manual filename-stem override in the preview. Preserve the source archive extension automatically. Carry overrides through refresh and apply, and have the backend revalidate unsafe names, duplicate destinations, and existing-file conflicts before any filesystem change. Manual edits are preview-local and do not alter the saved filename format. | Implemented in merged PR #402 |
| Series-name matching aliases | Normalize the supplied series text consistently, but do not apply franchise-specific abbreviation expansion (for example, do not equate `TMNT` with `Teenage Mutant Ninja Turtles`). Use the separate `OfficialSeries` field when an official ComicVine search name is needed. | Approved, implemented in PR #354 |
| Auto Run selection labels | Per-file Auto Run status labels in the Selected Files list are temporary workspace indicators and are cleared when leaving the Auto Run workspace. Durable run results remain in Activity Center history. | Approved, implemented in PR #320 |
| Replace Cover modal | Do not show a Done action in the Replace Cover modal. Keep the header close control, Escape, and backdrop dismissal; closing the modal must preserve the pending replacement image until it is removed or saved. | Implemented in PR #347 |
| Identify modal dismissal | Do not show a footer Cancel action in the Identify modal. The header X, Escape, and backdrop already dismiss the modal; retain the stage-specific Back controls because they navigate between identification steps rather than cancel the workflow. | Approved, implemented in merged PR #348 |
| Comic library | The canonical comic-library mount is `/comics`. | Implemented |
| Deployment | The application is delivered as a Docker container. The project does not generate or maintain platform-specific deployment templates. | Current direction |
| Identification workflow | ComicVine identification is user-directed and requires review. Do not describe it as unattended whole-library automatic tagging. | Current product behavior |
| Shared ComicVine workflow | Keep manual review and Auto Run as separate execution experiences, but use one backend implementation for series/issue selection, cross-volume qualification and orchestration, identified metadata proposals, provenance, and metadata change comparison. The frontend may calculate immediate pending-field indicators locally, but those indicators are presentation-only and must follow backend normalization rules. Before a manual metadata save, the Editor uses the backend comparison endpoint to determine the final write set. Keep the existing review screens; Auto Run retains its durable queue, snapshots, retries, progress, and history. | Implemented and merged in PRs #334 and #336 |
| Manual Identify confirmation history | When the user clicks **Use this match** in Stage 3, persist the explicitly selected ComicVine volume to durable series history after validating the selected issue/volume IDs. Do this independently of ComicInfo.xml save. Do not persist automatic candidates, series browsing selections, or generic issue metadata lookups. Keep archive metadata saving and provenance writing separate. | Approved 2026-12-27; implementation in PR #374 |
| Provider cache auto-vacuum | Configure incremental auto-vacuum before enabling WAL when creating the provider cache database. Do not run an automatic VACUUM upgrade for existing databases. The single existing installation was upgraded and verified in PR #378 before the upgrade path was removed. Keep the current TTLs, 1 GiB cap, LRU/expiry cleanup, and disposable-cache ownership unchanged. | Approved 2026-12-27; fresh-database setup in PR #378, migration cleanup in this follow-up |

| Rename formatting example | Keep one backend filename formatter for Settings examples, rename previews, and actual renames. Support `{officialseries}` from the saved `official_series` metadata value alongside the standard filename fields. Do not duplicate token validation, number padding, or filename sanitization in the frontend. | Implemented in merged PR #338; OfficialSeries token added in this follow-up |
| Rename issue-range padding | Apply configured issue padding to the first number of a numeric issue range only, preserving the range endpoint (for example, `7-14` becomes `007-14`). Keep existing single-issue and zero-padding behavior. | Approved and implemented in this change |
| ComicInfo XML save source of truth | Inspection reads legacy ComicInfo.xml and performs any enabled legacy-format conversion before populating the editor metadata fields. Those normalized fields become the source of truth. Every normal save serializes the complete current editor state, including hidden fields and values in inactive tabs, without reading, merging, or falling back to the source ComicInfo.xml. Blank and cleared fields are omitted. Apply this rule to individual Edit saves, Save All, Auto Run, Bulk Edit, CBZ/CBR conversion, and cover replacement. Edit, Bulk Edit, and pending saves use the normal JSON save endpoint, which invokes the same `save_comic_metadata` service used directly by Auto Run. Edit must not call a save-time metadata-comparison endpoint or use a separate progress-streaming save path. Auto Run may compare its new proposal with freshly inspected normalized fields to decide whether a write is needed, but it passes complete metadata to the shared save service. Legacy migration remains an inspection-time operation: it may read existing XML and legacy formats, merge their normalized values, then serialize the migrated field state before inspection completes. Validate all newly serialized output against the pinned ComicInfo v2.0 XSD and retain the supported ComicForge `OfficialSeries` extension. | Implemented in merged PRs #530 and #531 |

| Metadata field contract | Keep one backend-owned definition of supported metadata fields, labels, XML mappings, editor groups, control types, enumerations, and scalar validation. Both metadata editors consume the same API contract; ComicInfo serialization uses the same field mappings and scalar rules. Keep the pinned ComicInfo XSD authoritative for XML structure. Computed PageCount is read-only, and recognized draft extensions remain readable but are not editable or serialized. | Implemented in merged PR #340 |
| ComicInfo schema updates | Do not run scheduled upstream schema monitoring or automatically open schema-update PRs. Keep the production XSD pinned and require deliberate manual review before changing it. Runtime validation against the pinned schema remains enabled. | Approved by owner 2026-12-27; monitoring automation removed in follow-up PR |
| Bulk Edit completion dismissal | Use the existing header X as the sole close control for Bulk Edit, including after processing completes. Do not show a separate Done button in the footer. Keep the X disabled while archive writes are active. | Implemented in merged PR #411 |
| Archive formats | CBZ and CBR are supported. CB7 and other archive formats are not currently supported. | Current product scope |

## Explicit project-owner direction

| Topic | Direction | Status |
|---|---|---|
| Authentication | Do not require a login for the current single-user LAN deployment. Optional authentication may be considered separately, but must not become mandatory without approval. | Current direction |
| Unknown XML metadata | Do not add preservation of unknown XML metadata as part of the metadata save behavior. This suggestion was explicitly rejected. | Rejected |
| Auto Run history | Do not put Auto Run history or history/review controls on the Auto Run screen. The Activity Center is the place for activity and history. | Current direction |
| Auto Run Activity Center results | In expanded Auto Run history, display each comic outcome with the same compact status-label design used in the Auto Run workspace. Make outcome count cards clickable filters scoped to that run; selecting the active count again or choosing **Show all** restores the full result list. Keep history in the Activity Center and use the existing durable job snapshot API. | Implemented in merged PR #326 |
| Auto Run file fingerprint (CR-007) | Use device, inode, size, modification time, and change time as a lightweight fingerprint at queue/retry capture, processing start, and immediately before save. Do not hash entire CBZ/CBR archives for this check because the extra full-file I/O is disproportionate for potentially multi-gigabyte files. Treat missing or unreliable filesystem identity fields as a documented limitation, not a cryptographic guarantee. | Implemented and merged in PR #283 |
| Bulk comic operation size | Use one universal maximum of 500 comics for inspection, Bulk Edit selection, rename preview/apply, and Auto Run. Enforce the same limit in the frontend and backend. Do not split rename into batches, so conflicts are checked across the complete selection. Folder inspection must clearly report when more than 500 comics are present. Directory browsing remains independently paginated, with up to 1,000 entries per page. | Implemented by merged PR #266 |
| CBR conversion performance | Prefer one-pass `bsdtar`/libarchive conversion into a disposable CBZ, patch ComicInfo there, and retain the existing `rarfile`/7-Zip conversion as fallback. Keep 7-Zip installed for inspection and compatibility until broader RAR support is separately proven. Validate each conversion attempt with exactly one full ZIP CRC scan and one CBZ inspection, including page names, reading order, metadata, and page count. | Original conversion strategy implemented in PR #263; redundant second validation pass removed and both paths regression-tested in this change. Representative real-archive benchmarking remains outstanding |
| CBZ metadata patching | Use bounded copy-and-patch ZIP record compaction for ComicInfo updates and deletion. Preserve comic page payload records without decompression/recompression; append replacement ComicInfo last. Avoid full CRC scans for metadata-only patches while retaining full CRC validation for conversions and explicit integrity checks. | Implemented in PR #259 |
| Optional cover replacement | Make cover replacement an opt-in part of the individual ComicInfo save transaction. The default path must remain unchanged. Retain the existing cover's exact archive path and natural-sort position, stage the replacement and metadata together, validate before installation, and preserve the original for rollback. Refuse duplicate archive paths and images spread across multiple folders with an actionable explanation. Keep replacement logic isolated so it can be removed without changing ordinary metadata saves. The Technical & Pages tab exposes a **Replace Cover** button that opens a dedicated modal with browse, drag-and-drop, and a focusable paste target that does not open the file picker when clicked, plus a separate Browse Image button; closing the modal preserves the pending image. | Archive transaction implemented in merged PR #305; modal interaction implemented in merged PR #306. The Front cover action row uses a green-tinted selected state while a replacement is pending, matching metadata suggestion styling. After a successful save, the workspace cover preview URL is revisioned to bypass stale browser cache and display the saved cover. Modal-wide paste behavior is implemented in PR #314 after the focus-dependent paste target introduced a usability regression in PR #313. |
| Series-based Move | Reuse the shared Auto Run/Bulk Edit/Rename selection workflow and add a separate Move work area with one row per selected comic. Use only the saved `Series` value in embedded ComicInfo.xml as the identity. Never use filename-derived Series values. Normalize conservatively by trimming, collapsing whitespace, and case-folding while retaining punctuation and words. Look up the last successful destination by that identity, allow a per-comic override to any existing folder inside the mapped library, and require a manual folder when saved XML Series or history is absent. Reuse the existing save-before-selection warning for pending metadata. Deselecting a comic clears its per-comic manual destination override; reselecting it rebuilds the destination from saved Series and remembered history. After a successful move, remove the moved comic from both the active selection and the underlying Selected Files list, rather than rewriting its row to the new path, while retaining a completed result row labeled Moved in the Move workspace; completed rows have no folder-choice action. Keep Choose folder available for active rows as the fallback when saved Series or remembered history is absent. Do not provide a separate Clear override or Use saved destination action. Moving changes only the archive filesystem path, not ComicInfo.xml. Keep page-name IndexedDB data in sync. Validate the complete selection, refuse overwrite and duplicate targets, and roll back earlier moves if a later filesystem move fails. Update a remembered destination only after a successful move. If one operation sends the same normalized Series to multiple destinations, retain its previous mapping instead of choosing arbitrarily. | Core workflow implemented in merged PR #308; selection-based override reset implemented and merged in PR #315; successful-move completion results and active-selection removal are implemented in the current follow-up; the Selected Files list removal is implemented in PR #318. |
| Auto Run completion | Do not show a popup when Auto Run completes while the browser is closed. Keep durable job history in Activity Center, active-run reconnection, and in-session completion UI. | Implemented in merged PR #511 |
| Auto Run progress delivery | Load one consistent full job snapshot, then poll incremental item changes with cursor-based event pages capped at 200 events per response. Retain no more than 2,000 events per job and enforce that cap when events are written. If retained history no longer covers a client cursor, require a full snapshot resync. | Implemented and merged in PR #268 |
| Missed Auto Run results | The notice should report saved, unchanged, unmatched, and failed results. Unmatched comics can be clicked to restore file selection. If a path no longer exists, show it as unavailable rather than restoring a valid selection. | Current direction |
| Auto Run unsaved changes | The unsaved metadata warning must not interfere with Auto Run. | Current direction |
| Auto Run completion actions | No browser-closed completion notice or related Close/Review Results controls exist. Preserve the existing in-session completion experience. | Implemented in merged PR #511 |
| Mapped-file inspection errors | Failed comic rows remain unselectable and show a static red X indicator only. Do not open a hover, focus, or tap popup from the indicator. | Current direction, restored by PR #300 |
| ComicInfo deletion activity | Do not display the comic path while deletion is in progress. Avoid a redundant progress message in the activity window. | Current direction |
| ComicInfo XML write activity | In completed Activity Center results, identify whether ComicInfo.xml was created, updated, or deleted, name the affected comic, and report the archive write/conversion method when known. For bulk edits, summarize the number of XML files created/updated and counts by method. Include automatic and manual legacy-metadata migration and duplicate normalization. Distinguish streamed ZIP rebuilds, CBZ copy-and-patch, CBR-to-CBZ conversion through bsdtar, the 7-Zip fallback, and the direct 7-Zip-backed deletion path. Do not change archive-writing behavior merely to add reporting. Display each method with its role: CBZ copy-and-patch is the preferred path, bsdtar is the preferred CBR conversion path, 7-Zip conversion is the fallback, and streamed ZIP rebuild/direct 7-Zip deletion are their preferred methods. Keep the method identifier and priority as separate backend fields; do not append presentation labels to method identifiers. The Activity Center and Bulk Edit compose the display text from those fields. | Implemented in merged PR #289; separate method-priority fields and display labels implemented in PR #293. PR #301 adds the missing priority display to individual Metadata Editor save/delete Activity Center results; archive method selection remains unchanged. |
| Previously tagged series candidate | When a saved ComicVine series resolves but fails automatic identity verification, show it first in the manual series choices with its cover and the verification failure reason. Label it Previously tagged and Failed verification. Keep it separate from ranked candidates and exclude it from automatic selection. The user may still select it manually after comparing covers. | Implemented in merged PR #291 |
| ComicVine suggested-series ordering | Sort every ordinary suggested series candidate by its displayed ranking score, highest first, regardless of which search interpretation found it. Filename provenance must not override the visible score. Preserve filename candidate IDs for the existing deep-search automatic-selection rules. Keep a failed previously tagged ID separate and first, outside the ranked list and automatic selection. | Implemented in PR #322; CI passed |
| Stage 1 ComicVine result filtering | Keep the existing Re-search action as a new ComicVine request. Add a separate funnel icon that opens a local filter popover. Filter the loaded ordinary series suggestions live while typing, without provider requests or changes to candidate scores/order. Keep the previously tagged failed-verification candidate separate and visible regardless of the filter. Dismissing the filter clears its query. | Implemented in PR #323 |
| Stage 1 filter layout | Keep the local filter in its own left-aligned control row above the result cards. The funnel remains at the left edge and the filter input expands immediately to its right. Keep the ComicVine Series search and Re-search form separate so the two search behaviors do not compete for space or overlap results. | Approved, implementation in progress |
| Cover lightbox | Use a separately retrieved and cached high-resolution cover for the lightbox. Do not simply enlarge the editor thumbnail. | Implemented |
| Inspection/repair proposal | A previously proposed step 3 was explicitly rejected. That historical rejection is retained, but the project owner approved a new, clarified CR-005 policy on 2026-12-25 that supersedes it for the specific legacy-metadata migration and duplicate ComicInfo repair behavior described below. | Historical rejection superseded for the clarified CR-005 scope |

## Newly approved product behavior

| Topic | Direction | Status |
|---|---|---|
| Inspection-triggered metadata migration (CR-005) | Add a persistent Auto Migration On/Off toggle, Off by default. With it Off, inspection is read-only and a popup offers Migrate, Open, and Auto Migration. Migration moves existing embedded metadata into the current ComicInfo.xml standard while preserving the information. Duplicate ComicInfo normalization keeps the newest copy at the root-level ComicInfo.xml path. Open leaves the archive unchanged. Enabling Auto Migration affects future inspections only. With it On, supported migrations run during inspection and are reported both on the comic inspection result and in the Activity Center, including affected comic names and migration types. The popup actions use three equal-width icon-over-label buttons matching the mobile bottom navigation. The inspection success notice uses the heading “Metadata migration completed”, not “Metadata repair completed”. | Core behavior implemented by merged PR #277; Activity Center reporting completed in merged PR #285 (`c718b7774e289a8dbdde88c1506ae8f54240c257`); popup layout merged in PR #279 (`dcb3f591b5ea3ffb814b0e9b97c6fd0fd415551b`). |

## Accepted behavior and tradeoffs

| Topic | Decision | Status |
|---|---|---|
| Manual identification Notes proposal (CR-002) | Historical decision from 2026-12-24: manual identification could replace existing Notes when the user accepted the proposal. | Superseded by explicit owner direction on 2026-12-26 |
| Identification Notes policy | On a successful manual identification save or successful Auto Run save, replace the entire existing Notes value, including user text, scraper provenance, and prior ComicForge records, with exactly one newly generated ComicForge provenance record. Manual review still controls whether the Notes proposal is accepted. Auto Run applies it only when it actually saves an identified match. Failed/unmatched identification and Dry Run do not write Notes. | Implemented and merged in PR #334 |

| Series title article matching | For search/matching, reposition a trailing article such as "Batman, The" to the front so it matches "The Batman". Preserve meaningful leading articles, so "The Batman" remains distinct from "Batman". Apply this only to search/matching keys, not Move's conservative stored identity. | Approved and implemented in PR #352, merged 2026-12-27 |

## Current workflow behavior to preserve

- Bulk Edit changes only the fields selected in the bulk editor. A selected blank value clears that field after confirmation; unselected fields remain unchanged.
- Auto Run continues in the backend if the browser is closed. No startup popup or missed-completion request is shown; durable results remain in Activity Center history.
- Frontend CI includes deterministic Playwright browser regression tests for Auto Migration settings persistence, unsaved metadata selection protection, Bulk Edit clear-field confirmation, and rename preview/confirmation. The former latest-finished startup-recovery assertion was removed with that feature in PR #511; its replacement verifies startup does not request the removed endpoint or display the browser-closed completion popup. API responses are mocked to keep these tests independent of ComicVine and an external comic library. This test foundation was merged in PR #287.

## Engineering quality and implementation review

The project uses the repository-level [AGENTS.md](AGENTS.md) as the implementation and review standard. Apply it before code changes and through completion: understand the existing workflow and architecture, establish the actual cause, inspect tests and prior decisions (including rejected proposals), compare reasonable approaches, choose the simplest robust solution, add focused regression coverage, review the complete diff, update project records in the same PR, and verify CI, repository integrity, and post-merge workflows. Passing CI is necessary but does not by itself establish that an implementation is architecturally or operationally optimal. State uncertainty and unverified performance or compatibility claims explicitly.

## How to record decisions

- Record the decision, date, relevant PR or discussion, and whether it is approved, rejected, or deferred.
- Preserve rejected decisions. Do not reintroduce them as new suggestions without explaining the prior rejection and asking whether the direction has changed.
- Distinguish implemented behavior from desired future behavior.
- When a decision changes, record the new decision and why the previous one was superseded. Do not erase the historical record.
- Update this file in the same PR as any code change that materially implements or changes a project decision.


### Move results in Activity Center

Accepted: successful Move activity is shown as a compact disclosure row in Activity Center, following Auto Run's expandable result pattern. Expanding the row lists each moved comic and its final destination. The detail payload remains session-only with the existing operation notification lifecycle; no separate persistent move-history system is introduced.

## CI performance and coverage

Keep the full backend, frontend identification, Playwright browser, build, repository-integrity, configuration, and Docker validation coverage on pull requests. Keep the post-merge push workflow and Docker publishing gated on the same successful validation jobs; do not remove push validation or assume every main-branch update came through a validated pull request.

Keep the pinned Playwright test runner installation separate from the frontend lockfile until its dependency graph can be generated and verified by npm itself. Cache the Playwright Chromium browser binaries by runner OS and pinned Playwright version. Always install Chromium's operating-system dependencies on fresh runners, even when the browser binary cache hits. A cache miss installs the pinned Chromium browser. Keep browser tests and Docker PR smoke testing enabled.


| Mobile Edit navigation | The former mobile bottom-navigation Home action is superseded. The primary application opens in Edit, file selection remains in the persistent Selected Files workspace, and the hamburger contains only Edit, Auto Run, Bulk Edit, Rename, and Move. Do not reintroduce a Home workspace or Home menu action. Pages remains an Edit sub-workspace. | Superseded by the primary workspace navigation decision, 2027-01-02 |


| Workspace navigation during archive writes | Prevent switching workspace tabs, opening another workspace, changing the selected comic, or leaving the active workspace while an archive-writing operation is running. Cover individual metadata save and ComicInfo.xml deletion, Save All and pending-selection saves, Bulk Edit, Rename, and Move. Keep previews, destination selection, and other setup available until the write begins. Release the lock only after the operation has applied returned path/inspection changes. Auto Run retains its existing lock. Clear an Identify proposal only after a successful save for that same comic, never after a failed save. Preserve the active comic when returning from a tool workspace if it still exists. | Approved 2026-12-26, implemented and merged in PR #349; post-merge Application CI run #52019974908 passed |
| Identify proposals across unsaved comics | Keep one pending Identify proposal per inspected comic, keyed by comic path, including its selected field set. Switching to another comic must not discard the proposal or reset its checked/unchecked Use match choices. Re-identifying or cancelling affects only the active comic. Clear a proposal after a successful save for that comic, remap it when Rename changes its path, discard it when Move removes the comic from current results, and reset all proposals when a new inspection replaces the result set. | Implemented in PR #350; Application CI run #1673 passed all seven jobs |

## ComicVine identification evidence and filename precedence

Approved implementation direction, 2026-12-27, revised by owner approval:

- Hash only the ComicInfo-aware local front cover. Do not inspect or hash interior archive pages for ComicVine matching.
- Compare only against the ComicVine issue's primary cover image. The issue `associated_images` gallery is not available through the API and must not be treated as an alternate-cover source. `original_url`, `medium_url`, and `small_url` are resolutions of that same primary image; try a lower resolution only when downloading the preferred resolution fails, never because the comparison is weak.
- Preserve the existing original and contrast-normalized hash representations, image transformations of the one local front cover, strong/probable thresholds, and match/inconclusive/strong-mismatch outcomes. A strong mismatch remains negative evidence; inconclusive or unavailable cover evidence remains neutral under the existing saved-ID rules.
- Compare the original local front-cover hash against ComicVine's original primary image first. Generate local border, spread, and contrast transformations only when the original comparison does not meet the existing strong-match threshold. Hash each transformed image immediately and release it before creating the next one. Cache original-only and complete fingerprints distinctly, and expand a partial cache entry only when a weak primary comparison requires it.
- Keep the existing strongest-qualifying-comparison selection rule within transformations of the single front cover. Aggregate distance must not override per-hash thresholds. The lazy path must not stop on a transformed probable or strong result before the complete expanded comparison and confidence margin are calculated.
- Valid ComicInfo XML metadata, including OfficialSeries for the ComicVine query, remains authoritative. Filename parsing fills missing metadata fields. Alternate filename interpretations are searched only when the request query is recognizably derived from the filename because the series metadata is absent.
- Do not use filename disagreement to override a valid XML series, even when a saved cover comparison is inconclusive or mismatched.

Historical note: PRs #357 and #369 implemented contrast-normalized evidence and strongest-tier comparison across the then-expanded candidate set. This revised scope supersedes the multi-page and gallery-image expansion while preserving the threshold and identity-safety decisions.

Status: Front-cover-only matching implemented in merged PR #405 (`9c86ced33044b649f291b682d1eaf85debee9529`). Local fingerprint caching implemented in merged PR #406 (`9a9e0c3493df61c5b15c584c9507b04fbef84b35`), using the bounded SQLite cache, metadata-based invalidation, and 30-day retention. Sequential transform hashing and lazy original-first expansion are implemented in the current follow-up; representative real-cover performance measurement remains outstanding.


**Documentation and mockups CI/Docker exclusion:** Implemented. Documentation and `mockups/`-only changes retain repository-integrity checks while application tests, configuration validation, and Docker builds are skipped. `.dockerignore` excludes `mockups/` from the build context.



## Phase 2, shared archive-entry rules (approved 2026-12-27)

Consolidate archive member interpretation in `backend/archive_manager/services/archive_entries.py`. The shared module owns slash normalization, root-level macOS `__MACOSX` detection, case-insensitive `ComicInfo.xml` basename detection, supported image-page detection, and the public natural-sort key.

Preserve the existing behavior exactly: accept either slash style when interpreting member paths; match ComicInfo basename case-insensitively, including nested entries; exclude only the existing root-level, case-sensitive `__MACOSX/` prefix from image pages; retain the existing image extension set; preserve case-folded natural sorting and stable ordering for equal keys; honor explicit `is_file` predicates and both `is_dir`/`isdir` directory protocols when provided. Do not change archive extraction, safety limits, write transactions, duplicate-resolution policy, or filesystem behavior.

This phase was a code consolidation, not a product behavior change. It was completed in PR #371 (`112601ceb6f0ed83dc78a516e0e70ddc15ea0927`). PR Application CI run #1770 and post-merge Application CI run #1771 passed all seven jobs. Status: Complete.


## Database ownership redesign (approved 2026-12-27, implementation in PR #373)

The approved target is recorded in [docs/DATA_MODEL.md](docs/DATA_MODEL.md). Keep four backend SQLite files and browser IndexedDB. Move durable `comicvine_series` and `series_move_destinations` ownership from `/config/cache/application.sqlite3` to `/config/settings.sqlite3`; leave only provider cache tables in the cache database. Keep Jobs and Discovery isolated. Keep current file paths and table behavior.

The owner has explicitly chosen a fresh Docker `/config` for this rollout. Existing data does not need to be copied or migrated. PR #373 implements the application database schema owner and redirects both history services to it. This does not authorize changes to retention, normalization, transaction, or API behavior.

## Phase 3, shared SQLite connection setup (approved 2026-12-27)

Use a small `services/database.py` helper to centralize only the connection setup that is identical across the backend SQLite stores:

- Open the existing database path with `sqlite3.connect(path, timeout=30)`.
- Set `row_factory` to `sqlite3.Row`.
- Apply `PRAGMA busy_timeout=30000`.

Keep path selection, directory creation, schema initialization, WAL, foreign keys, synchronous mode, auto-vacuum, cache policy, locks, connection lifetime, and transaction boundaries in each owning store. The helper must not create directories, run schema DDL, apply database-specific PRAGMAs, or own commits/rollbacks.

The application database continues to enable WAL during its explicit initializer. Provider cache configures incremental auto-vacuum before enabling WAL. PR #378 corrected the earlier initialization order and added fresh/existing-database regression coverage; the owner verified the deployed cache database reports `PRAGMA auto_vacuum=2`. Discovery continues to enable WAL and foreign keys. Jobs continues to enable WAL, foreign keys, and `synchronous=FULL`. Existing per-store connection methods and callers retain responsibility for transaction scopes and closing connections.

Rejected alternatives: do not create a configurable universal database framework, connection pool, ORM, unified migration runner, or shared transaction abstraction. Do not merge databases or change paths, schemas, retention, recovery, or API behavior.

Approved by the owner on 2026-12-27. Implemented in merged PR #375 (`48075daa1bec0d557bf66ebabd9c67cc83662691`). PR and post-merge Application CI runs #1808 and #1809 passed all seven jobs.


## Post-upgrade review implementation decisions, 2026-12-27

| Topic | Decision | Status |
|---|---|---|
| Runtime test coverage | Run backend CI on Python 3.15, matching the Docker runtime. Keep frontend unit/browser coverage on Node 22 and 26, and full-stack browser integration on Node 26 with the Python 3.15 backend. `requires-python >=3.11` remains package metadata, not a claim that older Python versions are CI-tested. | Owner-approved; Python CI narrowed to 3.15 in PR #512. Current application CI verified in PR #515 and post-merge run #2552 |
| Perceptual-hash DCT optimization | Precompute the fixed 32 by 32 DCT cosine basis. Preserve the existing coefficient multiplication and accumulation order and prove exact 64-bit hash equivalence against the previous implementation. Do not alter image selection, transformations, thresholds, or identification decisions as part of this optimization. | Owner-approved, implemented in PR #409 and verified by CI run #52124627079 |
| Full-stack browser regression | Keep the existing fast API-mocked Playwright suite. Add a separate integration test using the real FastAPI backend, production frontend preview, an isolated synthetic CBZ, and temporary config storage. Verify a metadata edit by re-inspecting the saved archive through the real API. | Owner-approved, implemented in PR #409 and verified by CI run #52124627079 |


The runtime matrices must retain the repository's pre-existing required status-check names. Aggregate jobs named `Backend tests` and `Frontend identification tests and build` gate the Python and Node matrix jobs respectively, preserving branch protection without weakening the matrix.


## ComicInfo XML inspection and save boundaries

Inspection and legacy migration accept known legacy ComicInfo field and page-attribute names case-insensitively. Inspection normalizes those values into the metadata fields used by the website. Once those fields are populated, normal saving must not read or merge the old ComicInfo.xml. The serializer accepts metadata values only, writes a new canonical document, and omits blank or cleared fields. Duplicate legacy elements are resolved by the inspection reader and must not block a later save. Cover replacement and CBR-to-CBZ conversion follow the same complete-editor-state rule. Legacy migration is the explicit inspection-time exception: it may read the source XML and legacy formats to build normalized migrated values before the editor state is populated.


## Bulk Edit completion dismissal

Use the existing header X as the sole close control for Bulk Edit, including after processing completes. Do not show a separate Done button in the footer. Keep the X disabled while archive writes are active.


## Approved responsive navigation and redesign migration

- The shared Main menu order is Home, Edit, Auto Run, Bulk Edit, Rename, Move.
- Desktop and mobile display as many Main options as fit the actual navigation area. Remaining options are placed under More, which shows its icon and visible text label. More indicates when the active destination is in overflow.
- Desktop and mobile use one canonical frontend option library and action IDs, and render the same active Main, Edit or Edit Tags context. Only placement and responsive capacity differ.
- The obsolete Actions context, file-toolbar Actions dropdown and separate Start button are removed. Multi-file tools are direct Main options and use the existing file list as the only selection source.
- The frontend owns presentation and dispatches stable action IDs to existing handlers. The backend owns domain rules and operations. Do not move menu definitions to the backend.
- Reuse existing backend APIs and database ownership. Do not add database tables or new stores merely to match the redesign.
- The owner-approved full visual migration is tracked in `docs/REDESIGN_MIGRATION.md` and is delivered in independently testable phases.


## Single Edit action surface, 2026-12-27

The shared Edit navigation is the sole action surface for Home, Identify, Tags and Save. Do not reintroduce a detail-header toolbar, duplicate Save button in the metadata editor, fixed mobile Save dock, or legacy Actions dropdown. The metadata editor may show passive save state and errors, but operation triggers belong to the canonical menu and dispatch through the existing handlers.


## Explicit More menu boundary

This earlier responsive-overflow rule is superseded by the primary workspace navigation model recorded below. The primary interface uses a hamburger drawer for top-level workspaces and a compact action bar containing only the active workspace's actions. There is no More/overflow navigation or width-measurement rail.


## Phase 4 archive lifecycle and cleanup policy, 2026-12-29

- Use the shared single-archive installer for staged archive replacement where its rollback contract applies. Preserve operation-specific staging, validation, locking, and database responsibilities.
- Keep Move's multi-file hard-link transaction and Rename's path-only rollback separate.
- Remove operation-owned staging files on success and ordinary failure. If restoration fails, retain the recovery artifact and report its exact path.
- Do not add startup or age-based deletion of hidden artifacts. A rollback artifact may contain the only recoverable original, and a staged file may belong to an active operation.
- Keep Move's documented requirement that source and destination share a filesystem supporting hard links.
- Phase 4 acceptance is based on regression coverage and the standard CI/Docker validation path. An exhaustive host/network filesystem compatibility matrix is not required; do not claim unverified compatibility with unusual mounts.
- Phase 4 was completed in PRs #508 and #510 after the implementation, cleanup inventory, and CI verification passed.


## Auto Run completion after browser closure

Do not open a blocking or modal completion notice when the user returns after an Auto Run finished while the browser was closed. Auto Run results remain available in Activity Center under Auto Run history. Keep the active-run reconnection behavior and the in-session Auto Run completion experience unchanged.


## Backend CI Python runtime

Run the full backend test suite only on Python 3.15, matching the Docker runtime. Use Python 3.15 for lightweight Python-based CI validation as well. Keep the existing Node 22/26 frontend matrix. Do not add older Python test jobs unless support for those runtimes becomes an explicit project requirement. The package metadata declaration `requires-python >=3.11` remains unchanged and is not a statement that CI tests every permitted version.


## Phase 5 service/API layering, 2026-12-29

**Status: Complete in merged PR #514.** Application CI #2540 passed all 10 jobs, including 567 backend tests on Python 3.15, frontend/browser coverage on Node 22/26, the full-stack integration test, repository integrity, Compose, branding, Docker build, and smoke test.

- Keep `api/providers.py` and `api/files.py` as HTTP route modules. They are not obsolete and must not be deleted as part of the refactor.
- Put ComicVine orchestration, mapped-comic inspection, Rename, and Move operations in service modules. Services must not import API route modules or FastAPI.
- Use framework-independent application errors in services and translate them to the existing HTTP status codes and response bodies at the API boundary.
- Auto Run calls service functions directly. Manual Identify continues to use the HTTP API. Both continue to share the existing identification decision and metadata-proposal rules without collapsing their different execution lifecycles.
- Preserve Rename's reverse-rename rollback, Move's no-overwrite hard-link transaction and rollback, and Phase 4's single-archive installation as separate operation-specific mechanisms.
- Preserve ComicVine ranking, thresholds, saved-ID and cover verification, history writes, rate limiting, cache semantics, Auto Run job persistence/retry, API response shapes, and database schema.


## Phase 6 shared application contract

- Keep the backend as the source of truth for the 500-comic bulk limit, rename defaults, allowed padding values, and Auto Run job/item lifecycle statuses. Expose these through additive `GET /api/app-contract`.
- The frontend consumes the contract through a typed loader and retains a safe static fallback so loading the contract is not required for the UI to start.
- Keep issue and volume padding defaults at 3 and 2 digits. Allowed values remain 0, 2, 3, 4, and 5. Reject 1 consistently at Settings, rename preview/example, and rename apply boundaries.
- Keep workspace action IDs in the frontend menu library. They describe frontend navigation actions and do not belong in a backend API contract.
- Reuse `services/file_fingerprint.py` for both cover-preview HTTP cache identity and local cover-hash cache identity. Do not hash archive contents. Advance the local cover-cache algorithm version when its key representation changes.
- Do not add OpenAPI code generation, dependencies, database migrations, or unrelated API/schema changes.


## Auto Run Dry Run proposals in Edit, approved 2026-12-30

- When a Dry Run item completes with outcome Changes, make its proposed metadata available in Edit through the existing per-comic Identify proposal state. Keep the Changes status label as a transient Auto Run workspace indicator, cleared when leaving that workspace.
- Enter the Auto Run workspace in Dry Run mode by default. Normal Run remains available only after the user explicitly selects it.
- Reuse the Metadata Editor's existing **Use match** controls and path-keyed field-selection behavior. Switching between workspaces or comics must not discard proposals or field choices.
- Apply selected proposal fields over an existing unsaved Edit draft without discarding other draft values.
- Keep Dry Run read-only. Do not add a new database table, API endpoint, or second proposal store. The durable job result remains in Auto Run history; the Edit proposal uses the existing in-session state.
- A successful save continues to clear only the matching comic's proposal under the existing save behavior.

**Status:** Implementation and regression coverage in #524.


## Unified pending metadata changes, 2026-12-30

- Manual Edit changes and selected Auto Run Dry Run proposals share the same path-keyed pending metadata record. Do not track or display the origin of a field change.
- Restore selected Dry Run values into that record immediately, preserving unrelated manual edits and existing page/cover state. The Selected Files highlight reads this shared record before the comic is opened in Edit.
- Keep the Auto Run `Changes` text label scoped to Auto Run. Field-level color compares the current value with the original inspected value: green when the original field was empty, amber when an existing value is replaced.
- Retain Identify match details only for the existing per-field review controls. They are not a second pending-change indicator or save queue. Reject Changes clears the shared pending record and the selected proposal fields, so discarded proposals do not return after switching comics.


## Official Series field status indicator

- The pencil control that opens the hidden Official Series field must reflect that field's pending metadata status, using the same `valueClass` comparison as the field input.
- Use green for a value added to an originally empty Official Series field and amber when replacing an existing value. Keep the normal icon appearance when no change is pending.


## Settings preference initialization

- Use the /api/settings response as the source of truth for persisted user preferences, including filename format and padding.
- The application contract supplies defaults, validation limits, and allowed values, but must not overwrite preference state after the settings load begins or completes.
- Settings hydration must not trigger an autosave. Only subsequent user changes may issue the debounced settings PUT.


## Unified per-comic metadata record, approved direction 2026-12-30

- Replace the overlapping inspection result, path-keyed pending draft, and workspace-specific complete-payload builders with one per-comic working record.
- Each record has a stable identity, mutable archive path, immutable normalized inspection baseline, and one mutable current metadata value. The baseline is used only for field-status comparison; it is never a save fallback.
- Green/amber/normal status is derived from baseline versus current values. Do not store per-field colors, change origins, or a parallel dirty map.
- Edit, accepted Auto Run proposals, Bulk Edit, and Save All apply changes through one shared record edit operation. Auto Run may retain its separate proposal/no-op decision logic, but accepted changes flow through the common edit operation.
- Pages are a complete list. Absent inspection Pages remain absent/null and must never be fabricated from archive image names. Existing pages are retained; explicit page edits replace the whole list; explicit clear remains empty. PageCount remains independent of Pages length.
- Use one canonical scalar/page normalization contract for inspection, record initialization, workspace edits, serialization, and verification. Preserve meaningful false, zero, and Unknown values; omit empty optional page Key/Bookmark attributes; canonicalize Type tokens and whitespace.
- The backend save service, archive transaction, serializer, and verifier are already shared across Edit, Save All, Bulk Edit, and Auto Run (PRs #530 and #531). Retain and reuse them; do not create another backend save service. The remaining work is one shared frontend save orchestrator that accepts a record ID, resolves current metadata, and calls the existing save endpoint. The backend continues receiving complete metadata, not a React-only ID. Do not add a backend session database.
- After successful save, rebase the immutable baseline to the returned saved inspection and clear pending operation state. On failure, retain the original baseline and current changes.
- This is a replacement migration. Remove the old path-keyed pending metadata store, parallel PendingMetadataDraft working model, duplicate complete-payload builders, duplicate page normalizers, and obsolete synchronization code after all consumers migrate. Do not retain fallback wrappers or parallel stores.
- Preserve Identify match details required by Use match, Auto Run proposal comparison, archive page-name storage for UI/cover behavior, inspection-time legacy conversion, the shared backend save service, and the Auto Run-only Changes label.

**Implementation record:** The migration is complete. Current implementation is summarized in `ARCHITECTURE.md` and `docs/DATA_MODEL.md`; current verification is recorded in `PROJECT_STATUS.md`.


## Unified comic record migration, Phase 1 Pages rules

- ComicInfo Pages are metadata, not an inferred representation of archive image inventory. When inspection finds no Pages element, the editor must keep Pages absent and an unrelated save must send `pages: null`. Archive image names remain available for UI ordering, previews, and cover selection only.
- Use one backend canonical Pages function for XML inspection, serialization, and post-write verification. Canonicalize whitespace in Type, omit blank Key and Bookmark attributes, and preserve meaningful `false` and zero values.
- The frontend must not implement a competing semantic Pages normalizer. It retains the canonical inspected list and uses an empty UI list when Pages are absent, without treating that UI list as an explicit clear.
- PR #533 was closed without merging. Its empty-Type verification correction is included in the canonical implementation, with regression coverage extended to canonical Type, Key, Bookmark, false, and zero.

- Canonical page records reflect ComicInfo v2.0 XSD defaults: Type=Story, DoublePage=false, ImageSize=0, and ImageWidth/ImageHeight=-1. Empty Key and Bookmark remain omitted. The serializer omits default-valued attributes while the reader restores their semantic values, so verification compares canonical records rather than XML attribute presence.


## ComicInfo scalar and Pages canonicalization boundary

The backend `normalize_comicinfo_metadata()` function is the single semantic normalization boundary for writable ComicInfo scalar values and Pages. Inspection, fresh XML serialization, and post-write save verification must all use it. Do not add parallel frontend semantic normalizers. Issue Number remains text and preserves formatting such as leading zeros; constrained integer fields are canonical decimal integer strings; blank scalar values are null; meaningful false and zero values are retained. The pinned v2.0 XSD and the metadata contract remain authoritative for constraints.


## Unified comic record implementation, 2026-12-30

- Each successful inspection creates one application-level ComicRecord with a stable generated ID, metadata-free inspection context, immutable original metadata baseline, mutable current metadata, series year, and staged cover replacement. The archive path is mutable and is not identity.
- The record is the sole metadata working state. Inspection context does not retain a second editable metadata copy. Archive image names remain in the separate UI page-name store and never become ComicInfo Pages.
- `applyComicEdit()` is the shared update operation for manual Edit, Pages, accepted Auto Run Dry Run proposals, and Bulk Edit. Auto Run's comparison/proposal logic remains separate.
- `buildComicSavePayload()` and `saveComicRecordById()` are the only frontend record-to-payload adapter and save orchestrator. Individual save, Save All, save-before-select, and Bulk Edit use them. The existing backend save service and archive transaction remain unchanged; Auto Run normal jobs continue using the same backend service.
- Pending state, green/amber field status, pencil status, and row highlights derive from baseline/current comparison. No change-origin state is stored.
- This supersedes the earlier path-keyed pending metadata implementation. PR #537 removes `pendingMetadataChanges`, `PendingMetadataDraft`, MetadataEditor draft synchronization, and separate Edit/Save All/Bulk payload builders.
- The record remains application state only. Do not introduce a backend session store or database table without a demonstrated lifecycle requirement.

**Implementation status: Complete.** PR #537 merged as `6e4c829573c551bddb22f85d8c49f9769d6f2cc8`. Post-merge Application CI run [#2674](https://github.com/jerrykid480/comicforge/actions/runs/52728443644) passed all nine jobs on that exact `main` commit. Phases 0 through 6 are complete. The detailed migration diary was retired after its accepted behavior and completion status were consolidated into the current project records.


The frontend save orchestrator must serialize the record's current `seriesYear` only. It must not fall back to `identifiedMatches.volume.start_year` during saving. Match context may supply a proposed value before acceptance, but accepted values must first be applied to the ComicRecord; after that, the record is the only source of truth.


All workspace edit mutations must resolve and update ComicRecords by stable record ID. A path may be used at an external boundary (for example, an Auto Run job callback or filesystem API), but it must be resolved to a record ID before applying metadata changes. The shared `applyComicEditById` action is the App-level mutation entry point.


The final path-locator audit confirmed that remaining archive paths are used only for selection, filesystem/API boundaries, and view-only lookup. Auto Run callbacks resolve the path to a record ID before applying metadata changes. No path-keyed metadata state or duplicate metadata edit path remains.

## Auto Run uses the inspected ComicRecord snapshot, 2026-12-30

**Approved behavior:** Archive metadata inspection occurs when a comic is opened or added to the file list. After that, Edit, Auto Run, and Bulk Edit use the same ComicRecord current metadata. Auto Run must not inspect the archive again to establish a metadata baseline, including at job submission, worker execution, or retry.

**Implementation:** Initial inspection captures a lightweight archive fingerprint alongside its metadata and inspection context. Auto Run submission persists the current record metadata, series year, metadata source, filename-derived field list, and inspection-time fingerprint. The API checks the fingerprint under the archive write lock and rejects a stale record instead of replacing its snapshot. The worker uses that persisted snapshot for identification, comparisons, and the complete save payload. It checks the fingerprint before processing and again before writing, but never reads archive metadata to rebuild the record. Retry reuses the original snapshot and fingerprint. If the archive changed, retry is rejected and the comic must be reopened or re-added to establish a new record.

**Post-save behavior remains intentional:** The shared save service verifies the newly written XML and archive, then returns the updated inspection and fingerprint. The frontend rebases the existing ComicRecord from that verified saved result while preserving its stable ID. This is output verification and rebase, not a second inspection of the old metadata source.

**Regression coverage:** Auto Run processor tests reject any archive inspection and verify record metadata is used. Job API tests verify submission and retry preserve the same snapshot, validate fingerprints under the archive write lock, and reject changed archives without reinspection. The initial inspection fingerprint and post-save fingerprint keep subsequent Auto Run operations tied to the current verified archive.


## Browser compatibility: ComicRecord ID generation, 2026-12-30

**Root cause:** Opening files or directories creates a ComicRecord. Its default ID argument called `globalThis.crypto.randomUUID()` directly. That method is unavailable in some browser contexts, notably contexts that do not meet the Secure Context requirements, so the call threw before the inspection results could be added to the workspace.

**Correction:** Prefer `crypto.randomUUID()` when available, otherwise generate a UUID-shaped ID with `crypto.getRandomValues()`. Retain a timestamp/counter/random fallback for environments without the Web Crypto API. Record identity remains frontend-only and does not change the metadata or save contracts.

**Regression coverage:** Exercise record creation with `randomUUID` absent but `getRandomValues` available, and with the Web Crypto API unavailable. Verify IDs are valid and distinct. The fix does not alter file or directory browsing behavior.


## Auto Run recovery must publish restored records before replaying proposals, 2026-12-30

When recovery inspects comics for a saved Auto Run job, the restored ComicRecords must be available to the shared record-ID edit action before any saved Dry Run proposals are replayed. React state scheduling alone is not a synchronization boundary. Keep a synchronous reference to the current inspection results, update it before scheduling the restore state update, and use it for record lookup. Do not add a second metadata store or delay proposal application with timers.


## Pages workspace: ComicTagger-compatible page management, 2026-12-30

**Supersedes the earlier decision that archive image names must never create ComicInfo Page records.** Users are not required to manage Page tags during normal metadata editing. Page management is an optional dedicated workspace opened from Technical & Pages and closed with the top Back to Edit control.

The workspace follows ComicTagger's Page List Editor behavior: display the full Page list, reorder it by dragging rows or using up/down controls, and edit Type, DoublePage, and Bookmark. Page previews are generated on demand when the workspace opens, with a larger preview requested only when clicked. Inspection automatically builds the default Page list from naturally sorted archive image entries, preserves existing Page records in archive-image order, appends records for missing archive images, and marks the first displayed page FrontCover only when no existing FrontCover is present. If a partial reordered list causes a default display-index collision, the new record uses the next unused display index. Generated Pages are part of the inspected ComicRecord baseline, not an inspection-time edit.

**Data and UI boundaries:**
- ComicInfo Page element order identifies archive-image order. The Image attribute is display order. The workspace displays rows sorted by Image and reassigns Image values when reordered, while keeping the Page records in their original archive-image order.
- Default Page-list creation during inspection uses archive directory records only. Page image payloads are not read during normal inspection. The Pages workspace generates small previews on demand when opened, bounded to 160×220 while preserving aspect ratio. Clicking a thumbnail generates a larger preview bounded to 900×1200 in the existing lightbox style. Preview responses use `Cache-Control: no-store` and are not written to the persistent application cache. No persistent thumbnail cache or cleanup mechanism is introduced. Larger previews are requested only on click. Thumbnail generation remains separate from optional double-page detection.
- Do not add manual Page creation/removal controls, a manual image-index editor, or editable ImageSize/ImageWidth/ImageHeight fields.
- Do not add a separate Pages save action. All edits use the existing ComicRecord and complete metadata save pipeline.
- Page management remains optional and must not become a prerequisite for ordinary metadata editing.

## Shared ComicRecord comparison, 2026-12-30

**Status: Implemented in the shared comparison follow-up PR.** The frontend now has one structured comparison result in `frontend/src/shared/comicRecord.ts`. App calculates it from each ComicRecord and the canonical metadata field contract, and MetadataEditor consumes that result instead of independently comparing fields, Pages, Series Year, or cover state.

**Comparison contract:**
- Compare only fields in the canonical metadata contract that are serialized to ComicInfo.xml. The contract's `read_only_extension` flag excludes legacy `gtin` and `story_arc_number`; read-only `PageCount` remains included because it is serialized. `OfficialSeries` and publication Year are included.
- Series Year is not a ComicInfo.xml field and is excluded from XML metadata comparison.
- Compare Pages as a complete list. Missing and empty Pages retain their established canonical equality and serialization behavior.
- Track staged cover replacement separately from XML metadata changes. It contributes to overall pending archive state.
- Field colors, tab indicators, change counts, file-row highlighting, pending counts, Save/Save All eligibility, and Rename/Move guards consume the shared comparison result.

**Workflow boundaries:**
- Rename and Move retain their save-or-reject gate. Any pending archive change, including cover-only replacement, must be saved or rejected before either filesystem operation. Do not auto-save.
- There is no save-before-switch workflow.
- Bulk Edit is allowed to select and open with pending Edit changes. It does not require a pre-save or reject step. Bulk Edit applies its update to the current ComicRecord and uses the shared complete save payload, so existing current values remain part of the saved record.
- Auto Run's backend proposal/no-op comparison remains separate. Accepted proposals update the existing ComicRecord, and the frontend shared comparison determines pending state.

Regression coverage verifies serialized fields, explicit clears, Pages, read-only extensions, PageCount, OfficialSeries, Series Year exclusion, publication Year, cover-only pending state, Bulk Edit selection with pending changes, and the retained Rename/Move guard.


## Cover replacement tab indicator exception, 2026-12-30

A staged cover replacement must also show the green pending-change dot on the existing **Technical & Pages** tab, where the Replace Cover control lives. This is an explicit presentation exception to the XML-only metadata tab indicator rule. The exception is combined with the existing XML/Pages tab result using OR logic: either a changed XML-persisted field or Pages state, or a staged cover replacement, activates the same dot. Removing or saving the cover clears only the cover contribution; an XML-driven dot remains until those metadata changes are saved or rejected. Cover replacement remains separate from XML metadata comparison and continues to count as a pending archive modification.


## Desktop landscape viewport sizing, 2026-12-30

The desktop workspace must use the height remaining after its header and workspace navigation, including on short landscape viewports. Do not impose a viewport-derived minimum height on `.workspace-columns`: the desktop shell and workspace content already constrain the available height, and the columns use flex growth with `min-height: 0` so their internal panels can scroll. Preserve the 681px desktop breakpoint and the mobile layout.


## Visible viewport sizing on landscape devices, 2026-12-30

Desktop workspace height follows the browser's visible viewport, not only the CSS dynamic viewport unit. The app records `window.visualViewport.height` in the `--app-visible-height` CSS variable and refreshes it on window resize, orientation change, and VisualViewport resize/scroll events. The desktop app shell uses that measured height with `100dvh` as its fallback. This handles mobile browsers where the visible viewport changes independently of the layout viewport during rotation or browser-chrome transitions. Regression coverage verifies the shell matches the visible viewport, the workspace columns fill the available content area, and a shorter VisualViewport measurement resizes the shell.


## Responsive device layouts remain one application, 2026-12-30

Mobile and desktop presentations must remain responsive layouts of the same ComicForge application, using the same React components, workflows, state, and APIs. Do not create a separate mobile site, duplicate page tree, or parallel application implementation to address device rotation. Device-specific handling is limited to shared responsive styling and viewport/orientation behavior.


## Pinch-zoom viewport sizing, 2026-12-30

The desktop app shell follows `visualViewport.height` when the visual viewport scale is effectively 1, preserving adjustments for browser chrome and visible-area changes. During pinch zoom, use `window.innerHeight` instead: zoom reduces `visualViewport.height` in CSS pixels without changing the layout viewport, and must not shrink the fixed desktop workspace. Keep this handling in the shared responsive application; do not introduce a separate mobile implementation. Android desktop-site emulation verifies the shell remains sized to the layout viewport while zoomed.


## Short landscape workspace density, 2026-12-30

On desktop-width viewports with a short height (600 CSS pixels or less), compact the shared workspace's vertical padding, header spacing, and desktop navigation height so the file-selection and metadata work areas receive the available screen height. Keep the existing 681px responsive breakpoint, shared React workspace, and independently scrollable panels. Do not solve short landscape layouts by imposing arbitrary panel minimum heights. Regression coverage must assert that both actual panels fill the workspace columns, not merely that they do not overflow the viewport.


## File and directory inspection activity feedback, 2026-12-30

When the user opens selected archives or a mapped directory, show an animated activity indicator in the file picker's listing area while inspection is in progress. When a file is opened directly by double-click and the picker closes, show the same indicator in the workspace. Use the existing `inspecting` state rather than adding parallel progress state. Use distinct wording for selected-file inspection and directory discovery/inspection. The indicator is indeterminate: do not invent percentages or counts because the current inspection API does not report incremental progress. Keep the existing picker button's Inspecting label, expose the activity with an accessible status and busy state, and honor reduced-motion preferences.


## Legacy metadata migration source notice and archive cleanup, 2027-01-02

Report the detected legacy source formats in the successful migration notice, independently of the removal inventory. Existing ComicInfo values take precedence, and missing values are filled from ComicBookInfo, MetronInfo, CoMet, then ACBF. Once the generated ComicInfo.xml has been staged and validated, remove every recognized legacy metadata member, including MetronInfo, plus the ComicBookInfo ZIP comment. Keep source provenance in `source_formats`; report the removed formats in `removed_formats`. Do not add a statement claiming that MetronInfo remains in the archive.


## Pages workspace automatic double-page detection, 2026-12-31

The Pages workspace includes an explicit **Auto Detect Double Pages** action. It runs only when requested and never during archive inspection or workspace opening. The scan follows ComicTagger's page-dimension rule: an image is a double-page spread when its width is greater than or equal to its height. Existing true DoublePage flags are preserved; users can still review and manually correct each result.

For each readable page, the scan also populates the non-editable ComicInfo Page attributes ImageSize, ImageWidth, and ImageHeight, matching ComicTagger's archive-info scan. These are computed metadata, not additional editable controls. Pages are processed one at a time in natural archive order for both CBZ and CBR. No image files are extracted to disk, no persistent cache is introduced, and no automatic scan occurs. Oversized, password-protected, unreadable, or images with unsafe dimensions are skipped and reported without blocking the remaining pages. Archives containing unsafe entries are rejected by archive validation. Results are applied to the existing ComicRecord and saved through the normal metadata pipeline; there is no separate Pages save action.


## Finalize automatic Page-list generation after legacy metadata selection, 2026-12-31

Keep automatic Page-list creation in inspection rather than moving it to the Pages workspace button. For mapped-file inspection, defer generation until after legacy conversion or preview metadata has been selected. The final pass uses the archive image count, preserves all existing Page records, appends defaults for missing archive images, and applies the existing FrontCover rule. This keeps the ComicRecord as the sole Page-list source and prevents a legacy preview from erasing generated records. Other direct archive-inspector callers retain the default immediate behavior unless they explicitly request deferral.


## Pages workspace double-page count feedback, 2026-12-30

Show the current marked DoublePage count in the Pages header, derived directly from the current ComicRecord Page list. When Auto Detect runs, report the number of newly marked pages by counting scanned true results whose corresponding ComicRecord Page was not already true. Do not add another comparison, state source, or save path. Existing detection and save behavior remain unchanged.


## Pages workspace header summary, 2026-12-31

The Pages header shows only the ComicRecord page count and current DoublePage count, for example `221 pages · 4 double-page spreads`. Do not show archive-image count because it duplicates the page count. After Auto Detect, show a concise separate result such as `Auto Detect: 2 new`; during scanning show `Auto Detect: scanning...`. Preserve skipped-image feedback when applicable. This is presentation-only and does not change detection, ComicRecord ownership, comparison, or saving.


## Auto Run Dry Run preserves Page records, 2026-12-31

Auto Run returns a complete proposed writer payload, which includes the structured `pages` list from the ComicRecord. The frontend excludes `pages` from editable Dry Run proposals because Page records are not scalar ComicVine metadata fields. Applying a Dry Run proposal preserves `ComicRecord.metadata.pages` as an array. Normal Auto Run explicitly copies the baseline Page list into its complete save payload. Regression coverage verifies the Dry Run Pages workspace remains enabled and that a normal Auto Run save payload preserves existing Page records and their `DoublePage` flags.


## Backend dependency management

- `backend/pyproject.toml` is the sole source of runtime and development dependency declarations.
- Python 3.15 is the minimum supported backend version, matching the existing Docker image and CI runtime. Do not lower this without explicit owner approval and a compatibility review.
- Commit one universal `backend/uv.lock` and use pinned uv 0.10.0 for both Docker production installs and CI development installs. Both paths must use locked synchronization.
- Production installs omit the `dev` extra; CI includes it. Do not maintain a second `requirements.txt` dependency list.
- Dependency updates change `pyproject.toml` and regenerate `uv.lock` together. Do not hand-edit the lockfile.

## Decimal and fractional issue matching, 2027-01-01

**Approved behavior:** Canonicalize equivalent decimal issue values by removing insignificant trailing decimal zeros, and match common finite fractional forms to their exact decimal equivalents. This includes vulgar fractions, slash fractions, and mixed fractions. Preserve the original filename issue text in parsed metadata while using the shared normalizer for matching.

**Provider boundary:** ComicVine issue-number filters are not used for decimal or fractional notation because provider-side string filtering can miss equivalent spellings. Keep volume and publication-year filters, then compare issue numbers locally using the shared canonical form. Integer provider filtering remains unchanged.

**Preserve:** Negative integer identity and compound issue-number semantics remain unchanged. Non-terminating fractions are not approximated to a decimal.

**Implementation:** PR #578.


## Superseded: Isolated workspace redesign, 2027-01-01

The initial isolation decision below was superseded by the owner-approved root-site promotion decision dated 2027-01-02. Its product constraints remain active, but keeping a separate default interface is no longer required.

- The redesign reuses the existing React application state, workspace handlers, and backend APIs. Do not duplicate or fork file browsing, archive editing, ComicVine, Auto Run, Bulk Edit, Rename, Move, or Pages workflows.
- The file list is a directory-based selection/opening surface, not a media library. Preserve existing file opening, selection, keyboard navigation, paging, and mobile drawer behavior. Do not add a search/filter to the file list.
- The hamburger menu is for top-level workspaces. Workflow actions belong inside the active workspace. Pages remains opened from Edit.
- Do not change backend APIs, persistence, archive operations, or domain rules for visual parity.

## Primary workspace navigation drawer, 2027-01-01

- Place Settings inside the hamburger navigation, not as a separate header button.
- The hamburger opens a fixed side drawer sized to the viewport height, with a full-screen backdrop. Render the overlay through a portal attached to `document.body` so transformed or constrained app containers cannot limit its fixed-position dimensions.
- Keep the workspace list independently scrollable and pin Settings in the drawer footer. Close the drawer after selecting a destination, on backdrop click, or on Escape.
- Keep the hamburger navigation drawer separate from the file-selection drawer.

## Primary short-landscape breakpoint, 2027-01-01

- Use the desktop side-by-side file-list layout only when the viewport is at least 681 CSS pixels wide and more than 500 CSS pixels tall. Short landscape viewports, including modern phones in landscape, remain in narrow mode with the file list in its existing slide-out drawer.
- Apply this breakpoint consistently at the root application URL. Keep the hamburger navigation drawer separate from the file-selection drawer.

## Primary batch workspace surfaces, 2027-01-01

- Auto Run, Bulk Edit, Rename, and Move render directly inside the active workspace, not inside an outer modal/detail card. Do not show a workspace-closing X; workspace navigation is the way to leave the tool.
- Preserve task-specific dialogs that are part of the workflow, including the Rename filename formatter, Move destination folder picker, and confirmation prompts.
- Reuse the same application state, handlers, and backend operations. This is a presentation-only change.

## Primary Activity Center ComicVine usage, 2027-01-02

- Show the ComicVine request budget in the primary Activity Center at the root URL.
- In normal operation, show separate rolling-hour progress bars for Volume and Issue requests, each against the 200-request hourly limit.
- The ComicVine limiter uses independent endpoint buckets. Group volume-search and volume-detail buckets under Volume, and issue-search and issue-detail buckets under Issue. Each bar represents the highest-used bucket in its family, not a sum of independent quotas.
- When Auto Run is actively waiting on the limiter, replace both bars with a live countdown timer. Other ComicVine operations must not trigger this paused display. The paused presentation contains only the timer, without resource names, request counts, or explanatory waiting text.
- Read counts and wait state from the existing persistent rate limiter. Never estimate usage from process-lifetime metrics.

## Primary workspace is the root application, 2027-01-02

- The completed redesigned workspace is the sole supported frontend presentation and is served directly at `/`. Do not retain a second legacy workspace navigation or layout.
- Do not retain a compatibility redirect for `/redesigned` or `/redesigned/`. PR #600 removed the legacy route entirely; requests to the former path return 404. The root `/` is the sole application entry point.
- Remove the old desktop and bottom navigation, responsive More/overflow menu, header Settings button, path-dependent presentation branches, and modal presentation variants that are no longer used.
- Preserve shared application state, file selection and directory browsing, workspace actions, task-specific dialogs, backend APIs, archive operations, and all persisted data. No database migration or domain workflow change is authorized by this presentation promotion.
- Keep the file list as a mapped-directory selection/opening surface. Do not add library search or filtering.


## Superseded: Batch workspace scroll ownership, 2027-01-02

PR #602 standardized the outer three-section layout but preserved different scroll owners for Auto Run, Bulk Edit, and Rename. That preservation decision did not satisfy the owner's intended interaction model and is superseded by the correction below.

## Batch workspace layout and shared scroll ownership, correction 2027-01-02

Use Edit as the template for Auto Run, Bulk Edit, and Rename. Keep the three regions in order: workspace action bar, information section, and main workspace content. The information section uses the orange label and an accessible information icon button that expands workspace-specific explanatory text. All three batch workspaces use the metadata panel as their single vertical scroll owner on desktop and narrow screens, matching Edit. The action bar, information section, and workspace content scroll together. Inner configuration, field-list, and filename-preview content expands naturally and must not create nested vertical scroll regions. Preserve Auto Run's two-column desktop layout and stacked narrow layout, Bulk Edit's field-group tabs, and Rename's filename formatter action. Keep each workspace's content, controls, and task behavior. Do not change file selection, navigation, APIs, metadata operations, or archive behavior. Move remains outside this change and keeps its existing destination-list scrolling.


## Batch workspace information section accessibility, 2027-01-02

The expandable information section is a non-landmark container inside the named workspace region. Do not expose it as a second named region, because duplicate accessible region names make workspace landmark selectors ambiguous. Keep the information toggle a labelled button with `aria-expanded` and `aria-controls`.
