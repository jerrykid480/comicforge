# ComicForge Project Status

**Verified baseline:** `main` at `c7b945e4b03a6524c9cb59925eed5fa44e1a85fb` (2027-01-02).
**Latest verification:** PR #602 merged as `c7b945e4b03a6524c9cb59925eed5fa44e1a85fb`; post-merge Application CI run #53283385489 passed all 9 jobs.

**In progress:** Follow-up correction to PR #602: make the metadata panel the single vertical scroll owner for Auto Run, Bulk Edit, and Rename, matching Edit on desktop and narrow screens. Preserve workspace-specific content and layouts, and leave Move unchanged.

## Current state

ComicForge is a self-hosted comic archive manager. It inspects mapped CBZ/CBR archives, reads and writes ComicInfo metadata, identifies issues through ComicVine, and provides Edit, Auto Run, Bulk Edit, Rename, Move, Pages, Activity Center, and Settings workspaces.

The current implementation uses:
- One canonical per-comic `ComicRecord` for current metadata and one inspection baseline.
- Shared metadata comparison and save orchestration. The backend owns canonicalization, XML serialization, archive transactions, and post-write verification.
- Durable SQLite application settings, ComicVine request history, job state, and provider cache data with separate ownership.
- Backend-enforced operation limits and archive safety checks.
- One responsive workspace navigation system across desktop and mobile.

See [ARCHITECTURE.md](ARCHITECTURE.md) for implementation details and [DECISIONS.md](DECISIONS.md) for behavior that must be preserved.

## Current approved implementation

- Make the primary workspace the sole primary interface at `/`. Keep the hamburger limited to top-level workspaces, preserve directory-based file opening and existing file-list interactions, and keep Pages as an Edit sub-workspace. Use the narrow file-drawer layout on short landscape viewports. The former `/redesigned` route is removed and is not a compatibility redirect.

## Recently completed and verified

| Area | Current behavior | Verification |
|---|---|---|
| Unified ComicRecord lifecycle | Current metadata, baseline comparison, edit operations, save payloads, and workspace state use the shared record model. | PR #537 and follow-ups; post-merge CI passed. |
| Pages workspace | ComicTagger-compatible Page fields, automatic default Page-list finalization after legacy migration, on-demand thumbnails/lightbox, and explicit double-page detection. | PRs #562 through #567; current Application CI passed. |
| Auto Run Dry Run | Applying scalar proposals preserves the structured Page list in the ComicRecord and normal save payload. | PR #568; current Application CI passed. |
| Rename filename tokens | Settings and per-file formatter support `{officialseries}`, using the saved OfficialSeries value and shared backend formatter. | PR #569; current Application CI passed. |
| Selected Files pending-change indicator | Replaced the green pending-save row highlight with a `Changes` label, preserving Auto Run status precedence. | PR #576; post-merge Application CI #53069940174 passed. |
| Primary header | The hamburger is icon-only at the left, Activity Center is centered, and app identity plus API connection status sit at the right on desktop and mobile. | PR #592; Application CI run #53238959135 passed. |
| Primary batch workspace surfaces | Auto Run, Bulk Edit, Rename, and Move render directly in the root workspace without an outer modal card or workspace close X. Task-specific formatter, folder-picker, and confirmation dialogs remain dialogs. | PR #600; post-merge Application CI #2956 passed. |
| Batch workspace layout and information section | Auto Run, Bulk Edit, and Rename share Edit's action bar, orange information heading with accessible disclosure, and three-section structure. Follow-up work makes the metadata panel the single vertical scroll owner across all three, with workspace content expanding naturally. Auto Run keeps its two-column desktop layout and stacked narrow layout; Bulk Edit keeps its tabs; Rename keeps its filename formatter action. Move remains unchanged. | PR #602 merged and post-merge Application CI #53283385489 passed 9/9. Follow-up scroll correction and real browser interaction tests are in progress. |
| Primary Activity Center ComicVine usage | Shows separate rolling-hour Volume and Issue usage bars, replacing them with a timer-only countdown while Auto Run is rate-limited. | Merged PR #597; pull-request and post-merge Application CI runs #53264780728 and #53265218838 passed. |
| Primary Auto Run layout | Auto Run follows Edit's shared scroll model on desktop and narrow screens: the metadata panel owns vertical scrolling, while the two content columns remain side by side on desktop and stack naturally on narrow screens. Configuration and activity content expand without nested scroll regions. | PR #596 established the mobile behavior; the current PR #603 follow-up unifies desktop and narrow scroll ownership. CI pending. |
| Primary Move workspace | Move renders directly in the workspace without a nested modal card or workspace close X; the destination list scrolls inside the available workspace height. The separate folder picker retains its close button. | Browser regression coverage verifies the non-modal workspace has no close control. |
| Mobile Rename formatter | Formatter dialog overlays mobile navigation so its Done action remains clickable when token chips wrap. | PR #569 browser regression; current Application CI passed. |
| OfficialSeries identification | OfficialSeries remains a ComicForge extension, with explicit match-destination preference and separate standard Series behavior. | PR #354 and follow-ups; retained in current implementation. |
| ComicVine request scheduling | Persistent per-resource rate reservations enforce local request budgets across workers and restarts. | PR #403 and current scheduler implementation. |
| Backend dependency management | `pyproject.toml` is authoritative, `uv.lock` resolves the universal Python 3.15+ dependency graph, and Docker/CI use pinned locked installs. | PR #571; post-merge Application CI #53043439689 passed. |

## Outstanding work

The primary workspace migration and post-migration cleanup are complete. PR #600 removed the redesign-specific source directory and compatibility route, and PR #601 removed verified-unused legacy presentation CSS, corrected stale naming, and added route regression coverage. PR #602 standardized the shared three-section layout and passed post-merge CI. Its choice to preserve different scroll owners was inconsistent with the intended common interaction model, so a follow-up is implementing the Edit-style metadata-panel scroll owner for Auto Run, Bulk Edit, and Rename.

The following are **optional engineering research**, not approved implementation commitments:
1. Benchmark cover hashing with representative real covers, including concurrent identification, to measure peak memory and elapsed time after sequential transformation hashing and lazy expansion.
2. Benchmark SQLite provider-cache cleanup and LRU write overhead at representative scale.
3. Add genuine RAR3/RAR4/RAR5 image-and-metadata fixtures and exercise real CBR conversion paths, including the actual fast path and fallback.
4. Benchmark CBR conversion with representative archives after removing the redundant second full validation pass.

Do not implement these without reviewing the evidence, preserving current behavior, and obtaining owner approval for the proposed scope. Details and limits are in [CODE_REVIEW.md](CODE_REVIEW.md).

## Verification when resuming work

1. Read the current `main` SHA, open PRs, recent commits, and relevant CI results.
2. Read the applicable sections of [DECISIONS.md](DECISIONS.md), [ARCHITECTURE.md](ARCHITECTURE.md), and [CODE_REVIEW.md](CODE_REVIEW.md).
3. Trace the real workflow and reproduce or identify the cause before changing code.
4. Update relevant project records in the same PR as code changes.
5. Inspect the complete diff, run focused tests, and verify CI and repository integrity.
6. Never merge someone else's PR without explicit authorization. Assistant-created PRs may be merged only under the conditions in [AGENTS.md](AGENTS.md).
