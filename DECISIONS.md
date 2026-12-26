# ComicForge Decisions

This is the current register of project decisions that should guide future work. It is deliberately limited to decisions that are supported by the current implementation or clearly recorded project-owner direction. Historical technical proposals are not automatically decisions.

## Current product and deployment decisions

| Topic | Decision | Status |
|---|---|---|
| Product identity | The user-facing product identity is configured through root `branding.json`. | Implemented |
| Persistent configuration | The canonical container configuration mount is `/config`. | Implemented |
| Comic library | The canonical comic-library mount is `/comics`. | Implemented |
| Deployment | The application is delivered as a Docker container. The project does not generate or maintain platform-specific deployment templates. | Current direction |
| Identification workflow | ComicVine identification is user-directed and requires review. Do not describe it as unattended whole-library automatic tagging. | Current product behavior |
| Archive formats | CBZ and CBR are supported. CB7 and other archive formats are not currently supported. | Current product scope |

## Explicit project-owner direction

| Topic | Direction | Status |
|---|---|---|
| Authentication | Do not require a login for the current single-user LAN deployment. Optional authentication may be considered separately, but must not become mandatory without approval. | Current direction |
| Unknown XML metadata | Do not add preservation of unknown XML metadata as part of the metadata save behavior. This suggestion was explicitly rejected. | Rejected |
| Auto Run history | Do not put Auto Run history or history/review controls on the Auto Run screen. The Activity Center is the place for activity and history. | Current direction |
| Auto Run file fingerprint (CR-007) | Use device, inode, size, modification time, and change time as a lightweight fingerprint at queue/retry capture, processing start, and immediately before save. Do not hash entire CBZ/CBR archives for this check because the extra full-file I/O is disproportionate for potentially multi-gigabyte files. Treat missing or unreliable filesystem identity fields as a documented limitation, not a cryptographic guarantee. | Implemented and merged in PR #283 |
| Bulk comic operation size | Use one universal maximum of 500 comics for inspection, Bulk Edit selection, rename preview/apply, and Auto Run. Enforce the same limit in the frontend and backend. Do not split rename into batches, so conflicts are checked across the complete selection. Folder inspection must clearly report when more than 500 comics are present. Directory browsing remains independently paginated, with up to 1,000 entries per page. | Implemented by merged PR #266 |
| CBR conversion performance | Prefer one-pass `bsdtar`/libarchive conversion into a disposable CBZ, patch ComicInfo there, and retain the existing `rarfile`/7-Zip conversion as fallback. Keep 7-Zip installed for inspection and compatibility until broader RAR support is separately proven. | Implemented in PR #263; real-world benchmarking remains outstanding |
| CBZ metadata patching | Use bounded copy-and-patch ZIP record compaction for ComicInfo updates and deletion. Preserve comic page payload records without decompression/recompression; append replacement ComicInfo last. Avoid full CRC scans for metadata-only patches while retaining full CRC validation for conversions and explicit integrity checks. | Implemented in PR #259 |
| Optional cover replacement | Make cover replacement an opt-in part of the individual ComicInfo save transaction. The default path must remain unchanged. Retain the existing cover's exact archive path and natural-sort position, stage the replacement and metadata together, validate before installation, and preserve the original for rollback. Refuse duplicate archive paths and images spread across multiple folders with an actionable explanation. Keep replacement logic isolated so it can be removed without changing ordinary metadata saves. The Technical & Pages tab exposes a **Replace Cover** button that opens a dedicated modal with browse, drag-and-drop, and a focusable paste target that does not open the file picker when clicked, plus a separate Browse Image button; closing the modal preserves the pending image. | Archive transaction implemented in merged PR #305; modal interaction implemented in merged PR #306. The Front cover action row uses a green-tinted selected state while a replacement is pending, matching metadata suggestion styling. After a successful save, the workspace cover preview URL is revisioned to bypass stale browser cache and display the saved cover. Modal-wide paste behavior is implemented in PR #314 after the focus-dependent paste target introduced a usability regression in PR #313. |
| Series-based Move | Reuse the shared Auto Run/Bulk Edit/Rename selection workflow and add a separate Move work area with one row per selected comic. Use only the saved `Series` value in embedded ComicInfo.xml as the identity. Never use filename-derived Series values. Normalize conservatively by trimming, collapsing whitespace, and case-folding while retaining punctuation and words. Look up the last successful destination by that identity, allow a per-comic override to any existing folder inside the mapped library, and require a manual folder when saved XML Series or history is absent. Reuse the existing save-before-selection warning for pending metadata. Moving changes only the archive filesystem path, not ComicInfo.xml. Keep page-name IndexedDB data in sync. Validate the complete selection, refuse overwrite and duplicate targets, and roll back earlier moves if a later filesystem move fails. Update a remembered destination only after a successful move. If one operation sends the same normalized Series to multiple destinations, retain its previous mapping instead of choosing arbitrarily. | Approved 2026-12-25; implementation in progress on `feature/series-based-move`. |
| Auto Run completion | Keep the polished missed-completion notice behavior. Do not revert to the old-looking popup. | Current direction |
| Auto Run progress delivery | Load one consistent full job snapshot, then poll incremental item changes with cursor-based event pages capped at 200 events per response. Retain no more than 2,000 events per job and enforce that cap when events are written. If retained history no longer covers a client cursor, require a full snapshot resync. | Implemented and merged in PR #268 |
| Missed Auto Run results | The notice should report saved, unchanged, unmatched, and failed results. Unmatched comics can be clicked to restore file selection. If a path no longer exists, show it as unavailable rather than restoring a valid selection. | Current direction |
| Auto Run unsaved changes | The unsaved metadata warning must not interfere with Auto Run. | Current direction |
| Auto Run completion actions | Do not add the previously discussed bottom Close or Review Results buttons to the completion notice. Keep the X close control. | Current direction |
| Mapped-file inspection errors | Failed comic rows remain unselectable and show a static red X indicator only. Do not open a hover, focus, or tap popup from the indicator. | Current direction, restored by PR #300 |
| ComicInfo deletion activity | Do not display the comic path while deletion is in progress. Avoid a redundant progress message in the activity window. | Current direction |
| ComicInfo XML write activity | In completed Activity Center results, identify whether ComicInfo.xml was created, updated, or deleted, name the affected comic, and report the archive write/conversion method when known. For bulk edits, summarize the number of XML files created/updated and counts by method. Include automatic and manual legacy-metadata migration and duplicate normalization. Distinguish streamed ZIP rebuilds, CBZ copy-and-patch, CBR-to-CBZ conversion through bsdtar, the 7-Zip fallback, and the direct 7-Zip-backed deletion path. Do not change archive-writing behavior merely to add reporting. Display each method with its role: CBZ copy-and-patch is the preferred path, bsdtar is the preferred CBR conversion path, 7-Zip conversion is the fallback, and streamed ZIP rebuild/direct 7-Zip deletion are their preferred methods. Keep the method identifier and priority as separate backend fields; do not append presentation labels to method identifiers. The Activity Center and Bulk Edit compose the display text from those fields. | Implemented in merged PR #289; separate method-priority fields and display labels implemented in PR #293. PR #301 adds the missing priority display to individual Metadata Editor save/delete Activity Center results; archive method selection remains unchanged. |
| Previously tagged series candidate | When a saved ComicVine series resolves but fails automatic identity verification, show it first in the manual series choices with its cover and the verification failure reason. Label it Previously tagged and Failed verification. Keep it separate from ranked candidates and exclude it from automatic selection. The user may still select it manually after comparing covers. | Implemented in merged PR #291 |
| Cover lightbox | Use a separately retrieved and cached high-resolution cover for the lightbox. Do not simply enlarge the editor thumbnail. | Implemented |
| Inspection/repair proposal | A previously proposed step 3 was explicitly rejected. That historical rejection is retained, but the project owner approved a new, clarified CR-005 policy on 2026-12-25 that supersedes it for the specific legacy-metadata migration and duplicate ComicInfo repair behavior described below. | Historical rejection superseded for the clarified CR-005 scope |

## Newly approved product behavior

| Topic | Direction | Status |
|---|---|---|
| Inspection-triggered metadata migration (CR-005) | Add a persistent Auto Migration On/Off toggle, Off by default. With it Off, inspection is read-only and a popup offers Migrate, Open, and Auto Migration. Migration moves existing embedded metadata into the current ComicInfo.xml standard while preserving the information. Duplicate ComicInfo normalization keeps the newest copy at the root-level ComicInfo.xml path. Open leaves the archive unchanged. Enabling Auto Migration affects future inspections only. With it On, supported migrations run during inspection and are reported both on the comic inspection result and in the Activity Center, including affected comic names and migration types. The popup actions use three equal-width icon-over-label buttons matching the mobile bottom navigation. The inspection success notice uses the heading “Metadata migration completed”, not “Metadata repair completed”. | Core behavior implemented by merged PR #277; Activity Center reporting completed in merged PR #285 (`c718b7774e289a8dbdde88c1506ae8f54240c257`); popup layout merged in PR #279 (`dcb3f591b5ea3ffb814b0e9b97c6fd0fd415551b`). |

## Accepted behavior and tradeoffs

| Topic | Decision | Status |
|---|---|---|
| Manual identification Notes proposal (CR-002) | Retain the current behavior: when the user accepts the generated ComicForge provenance proposal during manual identification, it may replace the existing Notes value. Do not change this to merge or preserve existing Notes unless the project owner explicitly revisits the decision. | Accepted current behavior, 2026-12-24 |

## Current workflow behavior to preserve

- Bulk Edit changes only the fields selected in the bulk editor. A selected blank value clears that field after confirmation; unselected fields remain unchanged.
- Auto Run continues in the backend if the browser is closed. The missed-completion notice is separate from the Activity Center's persistent job history.
- Frontend CI includes deterministic Playwright browser regression tests for Auto Migration settings persistence, unsaved metadata selection protection, Bulk Edit clear-field confirmation, rename preview/confirmation, and latest-finished Auto Run startup recovery. API responses are mocked to keep these tests independent of ComicVine and an external comic library. This test foundation was merged in PR #287.

## Engineering quality and implementation review

The project uses the repository-level [AGENTS.md](AGENTS.md) as the implementation and review standard. Apply it before code changes and through completion: understand the existing workflow and architecture, establish the actual cause, inspect tests and prior decisions (including rejected proposals), compare reasonable approaches, choose the simplest robust solution, add focused regression coverage, review the complete diff, update project records in the same PR, and verify CI, repository integrity, and post-merge workflows. Passing CI is necessary but does not by itself establish that an implementation is architecturally or operationally optimal. State uncertainty and unverified performance or compatibility claims explicitly.

## How to record decisions

- Record the decision, date, relevant PR or discussion, and whether it is approved, rejected, or deferred.
- Preserve rejected decisions. Do not reintroduce them as new suggestions without explaining the prior rejection and asking whether the direction has changed.
- Distinguish implemented behavior from desired future behavior.
- When a decision changes, record the new decision and why the previous one was superseded. Do not erase the historical record.
- Update this file in the same PR as any code change that materially implements or changes a project decision.
