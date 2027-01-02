# ComicForge Project Status

**Verified baseline:** `main` at `f858a328f71a1f1018214e7f0dd76fc2d5cad3e8` (2027-01-02).
**Latest verification:** PR #599 merged as `f858a328f71a1f1018214e7f0dd76fc2d5cad3e8`; post-merge Application CI run #53272288671 passed.

**In progress:** PR #600, [Integrate primary workspace into existing frontend structure](https://github.com/jerrykid480/comicforge/pull/600), consolidates navigation and styling into the existing application files, removes the redesign-specific source directory and compatibility route, and updates regression coverage.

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

- Make the primary workspace the sole primary interface at `/`. Keep the hamburger limited to top-level workspaces, preserve directory-based file opening and existing file-list interactions, and keep Pages as an Edit sub-workspace. Use the narrow file-drawer layout on short landscape viewports. Redirect legacy `/primary/` bookmarks to `/`.

## Recently completed and verified

| Area | Current behavior | Verification |
|---|---|---|
| Unified ComicRecord lifecycle | Current metadata, baseline comparison, edit operations, save payloads, and workspace state use the shared record model. | PR #537 and follow-ups; post-merge CI passed. |
| Pages workspace | ComicTagger-compatible Page fields, automatic default Page-list finalization after legacy migration, on-demand thumbnails/lightbox, and explicit double-page detection. | PRs #562 through #567; current Application CI passed. |
| Auto Run Dry Run | Applying scalar proposals preserves the structured Page list in the ComicRecord and normal save payload. | PR #568; current Application CI passed. |
| Rename filename tokens | Settings and per-file formatter support `{officialseries}`, using the saved OfficialSeries value and shared backend formatter. | PR #569; current Application CI passed. |
| Selected Files pending-change indicator | Replaced the green pending-save row highlight with a `Changes` label, preserving Auto Run status precedence. | PR #576; post-merge Application CI #53069940174 passed. |
| Primary header | The hamburger is icon-only at the left, Activity Center is centered, and app identity plus API connection status sit at the right on desktop and mobile. | PR #592; Application CI run #53238959135 passed. |
| Primary batch workspace surfaces | Auto Run, Bulk Edit, Rename, and Move render directly in the root workspace without an outer modal card or workspace close X. Task-specific formatter, folder-picker, and confirmation dialogs remain dialogs. | PR #599; CI pending. |
| Primary desktop Auto Run scrolling | The primary desktop Auto Run content region is the full-width scroll container, with configuration and activity content expanding naturally. | Merged PR #595; post-merge Application CI run #53250644923 passed. |
| Primary Activity Center ComicVine usage | Shows separate rolling-hour Volume and Issue usage bars, replacing them with a timer-only countdown while Auto Run is rate-limited. | Merged PR #597; pull-request and post-merge Application CI runs #53264780728 and #53265218838 passed. |
| Primary mobile Auto Run scrolling | Auto Run now follows Edit's responsive model on mobile: the metadata panel owns vertical scrolling, and its two internal columns stack naturally without nested configuration or activity scroll regions. | Merged PR #596; post-merge Application CI run #53263209587 passed. |
| Primary Move workspace | Move renders directly in the workspace without a nested modal card or workspace close X; the destination list scrolls inside the available workspace height. The separate folder picker retains its close button. | Browser regression coverage verifies the non-modal workspace has no close control. |
| Mobile Rename formatter | Formatter dialog overlays mobile navigation so its Done action remains clickable when token chips wrap. | PR #569 browser regression; current Application CI passed. |
| OfficialSeries identification | OfficialSeries remains a ComicForge extension, with explicit match-destination preference and separate standard Series behavior. | PR #354 and follow-ups; retained in current implementation. |
| ComicVine request scheduling | Persistent per-resource rate reservations enforce local request budgets across workers and restarts. | PR #403 and current scheduler implementation. |
| Backend dependency management | `pyproject.toml` is authoritative, `uv.lock` resolves the universal Python 3.15+ dependency graph, and Docker/CI use pinned locked installs. | PR #571; post-merge Application CI #53043439689 passed. |

## Outstanding work

The primary workspace is now the primary application presentation. This promotion removes the legacy workspace navigation, alternate layout conditions, and route-specific frontend entry point. Shared application state, APIs, archive operations, and persisted data remain unchanged.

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
