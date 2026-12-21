# ComicSmith Roadmap

This document is the persistent project tracker and source of truth for the intended direction, milestones, and important decisions. Update it as work is completed or the plan changes.

**Current phase:** Phase 4, single-comic identification and metadata editing  
**Overall status:** Identification, five-section metadata editing, validated CBZ saving, and CBR-to-CBZ conversion are merged. Bulk workflows and full runtime/compatibility verification remain outstanding.  
**Last updated:** 2026-12-21

## Current implementation snapshot (2026-12-21)

This section is the authoritative current-status summary. Older milestone notes and dated implementation entries below are retained as project history. Where an older status conflicts with this snapshot, this snapshot and the merged code on main take precedence.

**Current state:** ComicSmith has a working single-comic identification and metadata-editing path for mapped CBZ/CBR files. Metadata changes are explicit user actions. CBZ metadata writes validate staged ComicInfo v2.0 XML and the staged archive before replacement. Saving metadata for a CBR converts it to CBZ and removes the original CBR only after the new CBZ is validated and installed. The app is not yet a complete bulk scraping manager or production-verified deployment.

### Implemented and merged

- [x] Mapped local comic files and directories for inspection without browser uploads.
- [x] Read-only CBZ and CBR/RAR archive inspection, embedded ComicInfo reading, and bounded cover previews.
- [x] SQLite provider/cache lifecycle and cache-management UI.
- [x] ComicVine volume search foundation, bounded/paced requests, response caching, retries, saved-ID resolution, and request coalescing.
- [x] Auto Identify series and issue workflow with strict selected-volume issue filtering, parent-volume verification, explainable evidence, conservative auto-selection, manual review, and isolated/cancellable identification sessions.
- [x] ComicInfo v2.0 normalized metadata model and pinned-XSD validation on save.
- [x] Five-section metadata editor: Issue, Credits, Story & Content, Technical & Pages, and Notes & Sources.
- [x] ComicVine issue-credit mapping into ComicInfo fields, with per-field proposal checkboxes. Unchecking restores the original value; rechecking reapplies the loaded proposal without another provider search.
- [x] Summary HTML editing/rendering with sanitization of displayed markup.
- [x] Safe CBZ metadata save with staged validation and atomic replacement. No backup is created.
- [x] CBR-to-CBZ conversion during the explicit save action, with validation before installing the CBZ and deleting the source CBR.
- [x] Normalize legacy Page DoublePage boolean spellings to schema-valid lowercase values on save.
- [x] One-container Docker build and Docker Hub publish workflow are implemented.

Key merged implementation PRs: [#1](https://github.com/jerrykid480/comicsmith/pull/1), [#6](https://github.com/jerrykid480/comicsmith/pull/6), [#7](https://github.com/jerrykid480/comicsmith/pull/7), [#10](https://github.com/jerrykid480/comicsmith/pull/10), [#11](https://github.com/jerrykid480/comicsmith/pull/11), [#13](https://github.com/jerrykid480/comicsmith/pull/13), [#14](https://github.com/jerrykid480/comicsmith/pull/14), [#16](https://github.com/jerrykid480/comicsmith/pull/16), [#18](https://github.com/jerrykid480/comicsmith/pull/18), [#19](https://github.com/jerrykid480/comicsmith/pull/19), [#20](https://github.com/jerrykid480/comicsmith/pull/20), [#21](https://github.com/jerrykid480/comicsmith/pull/21), [#22](https://github.com/jerrykid480/comicsmith/pull/22), [#23](https://github.com/jerrykid480/comicsmith/pull/23), [#25](https://github.com/jerrykid480/comicsmith/pull/25), [#26](https://github.com/jerrykid480/comicsmith/pull/26), [#27](https://github.com/jerrykid480/comicsmith/pull/27), and [#28](https://github.com/jerrykid480/comicsmith/pull/28).

### Current priorities

1. Reconcile the XML preservation policy and test real-world ComicInfo files. The current writer targets supported stable v2.0 fields; unknown elements, root attributes, and unsupported extensions are not guaranteed to survive a save. See KNOWN_ISSUES.md.
2. Complete a systematic archive and metadata round-trip regression suite using representative CBZ, RAR3 CBR, and RAR5 CBR fixtures, including real Docker runtime tests.
3. Verify the complete mapped-file workflow in the published Docker image, including UI-to-API communication, read/write permissions, CBR conversion, and failure recovery.
4. Verify ComicVine behavior against live API responses with a configured key, including difficult titles, variants, one-shots, collected editions, and larger volumes.
5. Make ComicInfo editor coverage genuinely schema-driven or maintain a tested explicit field registry so newly approved schema fields cannot silently be omitted from the UI.
6. Add durable provider usage history and user-facing provider credential/configuration management.
7. Plan batch identification and review only after single-comic correctness and runtime verification are solid.

### Not yet complete

- Bulk identification/scraping and batch review.
- Automated cover-image similarity scoring and calibrated probability/confidence.
- Full dynamic schema-driven UI generation.
- Durable provider usage analytics across restarts.
- User-facing ComicVine API credential management.
- Complete live API and real-archive Docker verification.
- Confirmed Docker Hub publish and end-to-end deployment verification.

### Workflow rule

Every implementation PR must update the roadmap when status, scope, or priorities change. Material architectural/product decisions belong in DECISIONS.md. New defects and unverified compatibility gaps belong in KNOWN_ISSUES.md. User-visible merged changes belong in CHANGELOG.md. Never mark work complete solely because code was written; record whether automated CI, live provider tests, real-archive tests, and Docker runtime verification actually passed.

---

## Product goal

Build an independent, self-hosted comic metadata and scraping manager. ComicSmith identifies comics, retrieves and reviews metadata, and safely writes tags and covers. It is not a comic reader or a replacement for Kavita.

ComicSmith is not intended to be a cosmetic reskin or a fork that retains the existing Qt interface. It will have its own application architecture and UI.

## Product principles

- **Correct identification first:** prioritize matching accuracy over automatic tagging speed.
- **Explainable results:** show why a series or issue was suggested and what evidence supports the match.
- **Safe writes:** uncertain matches must be reviewed, never silently written.
- **Preserve metadata:** read existing ComicInfo.xml and other supported metadata, and make it available as useful evidence without blindly trusting potentially incorrect values.
- **Separate search workflows:** issue search and series search have different requirements and must both be designed and tested.
- **Responsive feedback:** show search progress, rate limits, cancellation, and errors clearly.
- **Batch capability:** support efficient review and tagging across mapped folders after single-file workflows are reliable.
- **No reader scope:** do not build page reading, reading progress, or a general-purpose comic browsing experience. Kavita remains the reader.
- **Compatibility:** preserve support for comic archive formats and metadata formats supported by the chosen libraries.
- **License compliance:** review upstream licenses, dependencies, and attribution obligations before copying or adapting code.

## Proposed technical direction

- **Backend:** Python service layer using FastAPI.
- **Frontend:** React with TypeScript, compiled to static assets for production.
- **Packaging:** one Docker image and one container. FastAPI serves both the API and compiled frontend.
- **Comic processing:** Python-only backend. Adapt selected ComicTagger search/provider techniques and reimplement useful InkTag archive, metadata, cover, security, and recovery behavior in ComicSmith-owned Python services. Do not add a .NET runtime or worker.
- **Persistence:** SQLite initially for settings, job state, and local search/cache data where appropriate.
- **Deployment:** Docker with persistent configuration and data volumes when those features are introduced.
- **External metadata:** retain ComicVine support where practical, with clear API rate-limit handling and caching.

Keep the core identification and archive services independent of the HTTP API and UI so they can be tested and reused.

## Adopted architecture decision: how ComicSmith uses ComicTagger

**Decision adopted:** ComicSmith is an independent application with selective reuse of ComicTagger's proven domain code. It is neither a wholesale import of the old application nor a ground-up rewrite of every capability.

- Prefer pinned package dependencies for stable archive and metadata functionality when compatibility checks pass.
- Wrap reused code behind ComicSmith-owned service interfaces.
- Adapt useful ComicTagger search and matching behavior into separate ComicSmith series-search and issue-search workflows.
- Build ComicSmith's API, web UI, job/progress/cancellation system, evidence ranking, review workflows, persistence orchestration, and safe-write policy independently.
- Do not bring Qt UI/window dependencies into the backend.
- Vendor only the smallest necessary upstream source subset when package reuse is impractical. Preserve notices and document its exact source commit, license, modifications, and tests.
- Treat embedded ComicInfo.xml and stored provider IDs as evidence, not unquestionable truth.
- Pin all adopted dependencies and protect behavior with compatibility and regression tests.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), section "Architecture decision: selective reuse, independent implementation", for the detailed policy and component-by-component decisions.

## Upstream adoption matrix: ComicTagger and InkTag

**Status:** Preliminary component review recorded 2026-12-20. This is an adoption plan, not a claim that upstream code has been integrated or tested in ComicSmith.

ComicSmith will selectively reuse/adapt capabilities from both projects. It will not combine their desktop applications or copy either project's full architecture.

| Capability | ComicTagger contribution | InkTag contribution | ComicSmith decision |
|---|---|---|---|
| CBZ/CBR archive access | comicapi archive abstraction and tag plugins | InkTag.Core ComicArchiveHandler, SharpCompress-based handling and optimized reads | Prefer one proven archive engine behind a ComicSmith adapter. Compare actual format coverage, performance, security controls, and .NET/Python integration before choosing. Avoid maintaining two engines. |
| ComicInfo metadata | GenericMetadata model and tag conversion | ComicInfo serialization/sanitization and metadata editor | Reuse/adapt the strongest parser, model, and validation behavior. Keep a single canonical ComicSmith metadata contract. |
| ComicVine | ComicTalker provider abstraction and ComicVine talker | ComicVineProvider and MetadataScraperService | Compare provider coverage and matching behavior. Reuse/adapt provider logic behind a ComicSmith-owned provider interface, with cache, rate limits, retries, and cancellation. |
| Series search | ComicTalker series search and title matching conventions | Metadata scraper/provider series lookup | Adapt proven retrieval and title normalization. Implement distinct ComicSmith series-search API and evidence ranking. |
| Issue search | ComicTalker issue lookup and QuickTag's metadata cross-checks | Issue scraping and metadata extraction | Adapt issue retrieval and matching. Keep issue number, year, series identity, publisher, and title evidence distinct and explainable. |
| Cover identification | QuickTag perceptual hash lookup, multiple hash types, Hamming-distance grouping, and metadata/name cross-check | PerceptualHashService for cover comparison | Reuse/adapt hashing as an optional signal. Do not require a remote hash service or let a hash alone authorize a metadata write. |
| Filename parsing | comicapi filename parser and issue normalization | ComicFilenameParser, including directory context and acronym handling | Compare against real regression cases, then use one parser or a unified adapter. Filename/folder values remain evidence, not truth. |
| Bulk scraping | Existing ComicTagger tagging workflows and provider caching | BulkScrapeQueueService and ScraperCacheService | Adapt queueing, batching, caching, and rate-limit handling. Implement ComicSmith-owned jobs, progress, cancellation, and review. |
| Safe archive writes | comicapi tag writing | MetadataEditor, AtomicFile, ArchiveSecurity, MetadataBackupService | Strongly reuse/adapt safe-write and backup patterns. Require staged output, validation, backup, and recoverable replacement. |
| Cover previews | comicapi page/archive access | Cover extraction and image processing | Reuse archive-level cover extraction. Store generated thumbnails/cache under persistent app data, not in the Docker image or comic archive unless explicitly writing metadata. |
| UI and orchestration | Qt desktop UI and signals | Avalonia desktop UI | Do not reuse either UI. Build the ComicSmith web UI and API workflows. |
| Reader / collection browser | Not required for this product | Not required for this product | Explicitly out of scope. Kavita remains the reader. |
| Komga integration | Not a core requirement | InkTag Komga sync | Not planned. Consider Kavita integration only later if a concrete metadata-refresh workflow warrants it. |

### Integration strategy decision (superseded)

This section is historical and is superseded by the adopted Python-only backend decision below. InkTag Core is C#/.NET 10, while ComicSmith uses Python/FastAPI. The comparison plan was:

1. A .NET worker/service with a narrow, versioned JSON contract versus a Python-only dependency approach.
2. Container size, startup/runtime overhead, deployment complexity, and operational reliability.
3. CBZ and CBR read/write behavior against the same real test fixtures.
4. ComicInfo parsing/serialization fidelity and safe-write/rollback behavior.
5. How provider calls, caching, rate limits, progress, and cancellation would cross the process boundary.

The target is one Docker image and one container from the user's perspective. An internal .NET worker is acceptable only if it materially improves reuse and reliability without creating a fragile two-runtime system. A full backend migration is also an option to evaluate, not a decision already made.

### Evidence and review limits

The InkTag review covered its Docker wrapper and upstream application, including archive handling, ComicInfo editing, ComicVine scraping, bulk queue/cache, filename parsing, perceptual hashing, archive security, atomic file operations, and backups. The ComicTagger review covered its archive/metadata/provider architecture and QuickTag cover-hash matching approach. Some source outputs were truncated, so this is a component-level review, not a line-by-line audit or proof of runtime compatibility. Verify exact upstream commits, file-level licenses, dependencies, and behavior before adopting code.

## Adopted deployment decision: one Docker image

**Decision adopted:** the normal self-hosted installation is one Docker image and one running container.

- The frontend is compiled during the Docker build.
- FastAPI serves the compiled frontend and the API from the same process.
- The published image is `DOCKERHUB_USERNAME/comicsmith`.
- A successful CI run after a push to `main` publishes the `develop` tag.
- Manually running the Docker publish workflow publishes the `latest` tag.
- Pull request checks do not publish images.
- Publishing requires the `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` GitHub Actions secrets.

## ComicInfo schema governance

- Production writes use an explicitly approved, repository-pinned XSD. The current target is stable v2.0.
- Every serialized ComicInfo.xml is validated against that local XSD before it can be staged into an archive. Builds do not download schemas.
- A weekly GitHub Actions workflow checks the Anansi Project for new stable schema versions and changes to the approved upstream schema.
- Detected changes produce candidate XSD files, a structural difference report, and a machine-readable field/enum proposal in schema_updates/.
- Candidate schemas never alter the production write version. Adoption requires reviewed model/serializer changes, regression tests, and an explicit manifest update.

## Milestones

### Phase 0: Foundation and technical review
**Status: In progress**

- [x] Create the ComicSmith repository.
- [x] Establish this roadmap and project direction.
- [x] Inspect the current ComicTagger development branch and relevant supporting libraries in detail.
- [ ] Review licenses, dependency compatibility, and attribution requirements.
- [x] Complete component-level comparison of ComicTagger provider/search logic and InkTag archive/editing logic.
- [x] Document the Python-only versus Python plus .NET worker proof-of-concept plan.
- [ ] Run same-fixture CBZ/CBR metadata and safe-write comparisons before choosing the final archive engine.
- [x] Identify reusable archive, metadata, search, and matching modules.
- [x] Define the backend/frontend boundary and initial data models.
- [x] Record the preliminary architecture decision before implementation.

**Review notes:** See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the source review, reuse recommendations, proposed service boundary, initial data concepts, and remaining validation questions. The design is preliminary. Dependency compatibility and exact reuse strategy have not yet been proven in a build.

**Exit criteria:** a documented, license-aware technical design, a clear list of reusable components, and measured integration results for the selected archive engine.

### Phase 1: Application skeleton
**Status: Single-container build and publish workflow added, runtime verification pending**

- [x] Create the initial Python backend package and FastAPI application.
- [x] Create the initial React/TypeScript frontend shell.
- [x] Add initial health/status endpoints and a basic application shell.
- [x] Add initial backend API test configuration and health/status tests.
- [x] Add GitHub Actions checks for backend tests and frontend production build.
- [x] Package the frontend production build and backend into one Docker image.
- [x] Serve the frontend and API from one FastAPI container.
- [x] Configure Docker Compose to run one ComicSmith container.
- [x] Add Docker Hub publishing workflow with manual `latest` and automatic `develop` tags.
- [ ] Add repository Docker Hub credentials and verify a successful published image.
- [ ] Verify Docker Compose startup and live UI-to-API communication.
- [ ] Add configuration handling and persistent storage.

**Exit criteria:** GitHub Actions backend tests and frontend production build pass. The one-container image builds, starts, serves the UI and API, and can be pulled from Docker Hub.

### Phase 2: Comic archive and metadata foundation
**Status: In progress**

- [x] Establish the initial CBZ inspection path.
- [x] Read CBZ archives without extracting or modifying originals.
- [x] Read and normalize a useful subset of existing ComicInfo.xml metadata.
- [x] Add read-only CBR/RAR archive inspection through rarfile.
- [x] Add the unar backend utility to the Docker image for compressed RAR member reads.- [x] Accept both CBZ and CBR uploads through the same inspection API.
- [x] Extend the frontend file picker and inspection details to show both formats.
- [x] Add focused CBR tests for page ordering, metadata parsing, password-protected metadata, and invalid archives.
- [ ] Verify the CBR path against real RAR3 and RAR5 comic samples in Docker.
- [x] Record real-world Teenage Mutant Ninja Turtles (TMNT) #023 CBZ and Teenage Mutant Ninja Turtles (TMNT) #024 RAR5 CBR reference cases without committing copyrighted archives.
- [x] Add optional real-archive integration tests driven by local fixture paths.
- [x] Ignore the local real-comics fixture directory so sample archives cannot be committed accidentally.
- [x] Display archive details and embedded metadata in tabbed inspection dialogs.
- [x] Extract a bounded cover thumbnail directly from CBZ/CBR archives for an on-demand preview, without writing image files to disk.
- [ ] Verify cover preview against real CBZ and RAR5 CBR samples in the running Docker image.
- [ ] Add metadata validation and safe write-to-copy behavior.
- [ ] Integrate and validate ComicTagger/comicapi archive handling before deciding whether the temporary ZIP path should be replaced.
- [ ] Add 7Z support.

**Security and compatibility notes:** CBR inspection reads archive headers and member data through rarfile. The project Docker image installs unar as the external decompression backend. The initial implementation does not extract the comic's page images to the application filesystem. Password-protected ComicInfo.xml is rejected. Synthetic CBR tests pass in CI, and a Docker image build passes. Real reference samples are documented in test-data/README.md and optional local fixture tests are available, but the real RAR5 file has not yet been run through the ComicSmith Docker image. RAR3 and multi-volume/encrypted archive compatibility remain unverified.

**Exit criteria:** complete read-only inspection for supported formats, cover preview, normalized metadata, and safe staged-write design. Current CBZ/CBR implementation is an initial slice, not full phase completion.

### Phase 3: Search and identification engine
**Status: In progress, ComicVine provider foundation and API-call safeguards strengthened**

- [ ] Implement issue-level search as its own workflow.
- [x] Add initial server-side ComicVine volume search API and provider client.
- [x] Add bounded offset pagination, SQLite response caching, request timeout, and conservative retry handling.
- [x] Resolve saved issue/volume identifiers before broad searches and skip broad search when a saved volume verifies, unless explicitly forced.
- [x] Coalesce concurrent identical provider requests and expose process-lifetime request/cache/retry/rate-limit counters.
- [x] Keep API calls paced across concurrent requests and reject oversized provider responses.
- [x] Add relevance-aware multi-page search termination with a five-page cap and stop when an entire page falls below the title-relevance threshold.
- [ ] Add durable usage history across container restarts.
- [x] Read and preserve ComicInfo Notes, including ComicTagger/Mylar ComicVine issue-ID formats.
- [x] Resolve a previously saved ComicVine issue ID and retrieve its associated volume as a candidate.
- [x] Add explainable initial volume ranking using series title/aliases, publisher, start year, and saved volume ID.
- [ ] Add issue-level search and issue metadata matching using issue number, title, cover date, and credits.
- [ ] Add user-facing provider configuration and credential storage instead of relying only on container environment configuration.
- [ ] Reuse and adapt proven ComicTagger matching logic where licensing permits.
- [ ] Use filename, existing metadata, issue number, year, publisher, volume, and title variants as evidence.
- [ ] Add result ranking and explainable match evidence.
- [ ] Handle annuals, one-shots, variants, reprints, collected editions, and ambiguous volumes.
- [ ] Preserve collected-edition numbering semantics: ComicInfo Number ranges such as 2-7 represent the original issues collected, while provider issue/volume numbers may identify the collected publication itself. Keep these values separate and never compare them as if they were the same field.
- [ ] Parse explicit collected issue ranges into structured start/end values while preserving the exact original ComicInfo Number string.
- [ ] Match collected-edition range coverage independently from the provider's own publication number and volume number.
- [x] Add initial caching and rate-limit-aware API access for ComicVine.
- [ ] Expand provider format normalization and explicit collection coverage when the provider actually supplies it.
- [ ] Support cancellation and visible progress.
- [ ] Build regression tests from known difficult matches, including Batman 2025 and Batman Daylight cases.
- [ ] Test cases where existing ComicInfo.xml points to the wrong series or issue.

**Exit criteria:** both search workflows return useful, ranked results and explain their matches. Low-confidence results are not automatically accepted.

### Phase 4: Modern tagging interface
**Status: Not started**

- [ ] Build the main navigation and library/workspace layout.
- [ ] Build comic file inspection and cover preview.
- [ ] Build issue search results with clear metadata and match explanations.
- [ ] Build series search results with year, publisher, issue count, and cover.
- [ ] Show existing metadata as a distinct candidate with provenance.
- [ ] Build a metadata review and editing screen.
- [ ] Add explicit confirmation before writing metadata.

**Exit criteria:** a user can inspect a comic, find the correct issue or series, review the metadata, and safely write it.

### Phase 5: Mapped-folder selection and batch metadata workflows
**Status: Manual mapped-folder browsing and file selection implemented in draft PR #1**

- [x] Browse folders beneath the configured read-only /comics mount.
- [x] Open a selected subfolder and list CBZ/CBR files.
- [x] Select individual CBZ/CBR files or select all files in the current folder.
- [x] Inspect selected files directly from the mapped mount without browser uploads.
- [x] Reject path traversal and do not follow symlinks while browsing or inspecting.
- [x] Inspect a selected folder recursively, with a 100-file per-request safety cap.
- [ ] Persist file inventory, fingerprints, scan status, and metadata state in ComicSmith's own SQLite database.
- [ ] Keep originals in mapped comic folders. Keep database, cache, thumbnails, jobs, and backups under persistent /config.
- [ ] Add a queue of files awaiting identification.
- [ ] Add batch search and progress reporting.
- [ ] Add confidence-based review queues.
- [ ] Support accept, edit, skip, and retry actions.
- [ ] Prevent accidental overwrites and provide clear write results.
- [ ] Add duplicate and already-tagged detection where reliable.

**Exit criteria:** users can process a collection efficiently while retaining control over uncertain matches.

### Phase 6: Hardening and release
**Status: Not started**

- [ ] Add comprehensive tests and regression fixtures.
- [ ] Review archive handling and security boundaries.
- [ ] Validate API failures, rate limits, and offline behavior.
- [ ] Improve logging and diagnostics.
- [ ] Document setup, configuration, backups, and upgrades.
- [ ] Run an end-to-end test against a representative comic collection.

**Exit criteria:** a documented, repeatable Docker release with reliable core workflows.

## Collected-edition numbering decision

ComicInfo Number and provider publication numbering can describe different things for the same collected edition. ComicSmith must preserve this distinction throughout parsing, candidate retrieval, ranking, display, and metadata writing.

- A user's ComicInfo Number value such as 2-7 means the original issues contained in the collected edition. Preserve that exact string and expose structured inclusive start/end values for matching.
- A provider's issue number may instead be the collected publication's own number, often corresponding to its volume number. Keep provider issue number and provider volume number in separate fields.
- Never compare a local collected-issue range such as 2-7 directly with a provider issue number such as 2. They are different numbering systems, not conflicting values.
- Match the collection's contents against provider collection coverage or issue lists when available. Match the collection's own publication number/volume against corresponding provider publication fields.
- A plain ComicInfo Number such as 2 remains an ordinary issue/publication number unless there is separate evidence that the item is a collected edition. Do not infer a range or reinterpret a plain number automatically.
- Preserve the original ComicInfo Number when writing metadata unless the user explicitly changes it.

Example: a Trade Paperback may have ComicInfo Number 2-7 because it collects original issues #2 through #7, while ComicVine may identify that same book as volume 2, issue 2. Both values can be correct in their respective contexts.

The initial parser utility and tests live in backend/comicsmith/services/collected_edition_numbering.py and backend/tests/test_collected_edition_numbering.py. This is a parsing foundation only; provider mapping, collection coverage retrieval, and candidate scoring are not implemented yet.

## Collected-edition candidate evidence implementation

**Status:** Initial provider-neutral comparison layer implemented on the `collection-candidate-evidence` branch. It is not yet connected to ComicVine retrieval or the UI.

- [x] Compare a local ComicInfo contained-issue range only against explicit provider contained-issue coverage.
- [x] Give exact coverage a stronger signal than broader coverage.
- [x] Record an explicit conflict when provider coverage does not include the local range.
- [x] Compare a separately supplied publication-number hint only with the provider's own issue/publication number.
- [x] Compare a separately supplied volume hint only with the provider volume number.
- [x] Return explainable evidence records and an aggregate score rather than a bare match/no-match result.
- [ ] Normalize actual ComicVine collected-edition and issue-list responses into this provider-neutral model.
- [ ] Support collections containing issues from multiple source series, with coverage evidence scoped to each source series.
- [ ] Integrate these signals with title, publisher, year, format, ISBN, prior provider IDs, and filename/folder evidence in the full candidate ranker.
- [ ] Verify weights against real collected-edition fixtures before treating scores as confidence.

Important limitation: a provider issue number matching the first number in a local range is not evidence of matching collection contents. If the provider supplies no contents/coverage data, that evidence remains unknown rather than being guessed from its publication number.

## Matching quality test cases

Maintain a regression suite as real examples are discovered. Initial scenarios to cover:

1. A comic with a clear filename and no embedded metadata.
2. A comic with useful existing ComicInfo.xml metadata.
3. A comic whose existing ComicInfo.xml identifies the wrong issue or series.
4. Same-named series from different publication years or publishers.
5. A new series and issue where the year is essential to disambiguation, including Batman (2025).
6. A collected or renamed series such as Batman: Daylight, where series-level identification must not be reduced to filename matching.
7. Annuals, one-shots, variants, reprints, and multi-issue collections.
8. Missing or misleading filename information where embedded tags or user search input provide better clues.

## Working agreement

- Keep this roadmap current when milestones or important decisions change.
- Use GitHub issues for discrete implementation tasks and bugs.
- Make changes in small, reviewable steps.
- Do not claim a feature is complete until it has been implemented and appropriately tested.
- Do not publish releases or change production systems without explicit approval.
- Preserve existing working behavior when adapting upstream logic, and add regression tests for fixes.

## Change log
- **2026-12-20:** Created the repository project direction and initial roadmap.
- **2026-12-20:** Reviewed ComicTagger's current develop branch, packaging dependencies, license notices, and comicapi/provider architecture. Documented the preliminary architecture and dependency strategy. Phase 0 remains open pending container compatibility tests and final reuse decisions.
- **2026-12-20:** Adopted the selective-reuse decision: reuse stable domain capabilities where practical, adapt search/matching selectively, and build ComicSmith's application architecture and workflows independently.
- **2026-12-20:** Started Phase 1. Added the initial FastAPI backend, React/TypeScript workspace shell, Dockerfiles, Compose configuration, and backend endpoint tests.
- **2026-12-20:** GitHub Actions run 50690254037 passed both backend tests and the frontend production build. Docker Compose startup has not yet been verified.
- **2026-12-20:** Began Phase 2 with read-only CBZ inspection, multipart upload, normalized ComicInfo.xml extraction, archive safety limits, and focused tests. The initial CBZ path uses Python's standard ZIP/XML libraries while ComicTagger/comicapi integration is validated.
- **2026-12-20:** Added read-only CBR inspection using rarfile, installed unar in the backend container for compressed RAR member reads, extended the shared upload API and frontend to accept CBR, and added mocked CBR inspection tests plus invalid-archive API coverage.
- **2026-12-20:** CI run 50691040864 passed backend tests, frontend build, Docker Compose validation, and Docker image build. Added optional real-archive fixture tests and documentation for the user-supplied Teenage Mutant Ninja Turtles (TMNT) #023 CBZ (29 pages) and Teenage Mutant Ninja Turtles (TMNT) #024 RAR5 CBR (31 pages). Copyrighted archive files remain local and are excluded by .gitignore. Real RAR5 execution through the ComicSmith Docker image remains an outstanding verification step.
- **2026-12-20:** Completed a deeper source comparison of ComicTagger provider search/QuickTag and InkTag archive/metadata services. Added a dedicated integration proof-of-concept plan. No runtime benchmark or final .NET worker decision has been made.
- **2026-12-20:** Confirmed ComicSmith is a metadata/scraping manager only, not a reader. Kavita remains the reading application. Added a cross-project adoption matrix for ComicTagger and InkTag, and recorded that the .NET/Python integration strategy must be validated before expanding archive implementation.
- **2026-12-20:** Consolidated production deployment into one image and container. The root Dockerfile builds the React frontend and runs it alongside FastAPI, Compose exposes one service on port 8000, and the Docker Hub workflow publishes `develop` after successful main-branch CI or `latest` when manually dispatched. Actual Docker Hub publishing awaits repository secrets.


## Adopted architecture decision: Python-only backend

**Decision adopted:** Use Python for all ComicSmith backend and comic-processing services. Do not add a .NET worker or migrate the application to .NET.

The decision is based on keeping the existing FastAPI backend, directly adapting ComicTagger's Python provider/search approach, and avoiding a second runtime and process boundary. InkTag remains a technical reference for archive handling, ComicInfo editing, cover hashing, bulk jobs, backups, and safe replacement. Reimplement the selected behavior in ComicSmith-owned Python code rather than porting the entire InkTag application.

### Implementation already started on `python-inktag-adaptations`

- Shared archive member validation for path traversal, absolute paths, symlinks, entry counts, declared expansion size, and compression ratios.
- Read-only CBZ/CBR inspection now invokes the shared archive validation.
- Backup-first staged file replacement helper with validation callback and SHA-256 utility.
- Local average hash, difference hash, and perceptual hash implementation.
- Focused automated tests for the above.

The initial implementation is in draft PR [#1](https://github.com/jerrykid480/comicsmith/pull/1). It is not merged or deployed. The current UI offers manual folder navigation and individual file selection only. Automatic and scheduled scanning are not included. The current UI offers only manual folder navigation and individual file selection. Automatic and scheduled scanning are explicitly out of scope unless requested later.

### Important remaining work

- Preserve unknown ComicInfo.xml fields when editing known fields.
- Implement CBZ metadata rewrite by streaming archive members into a staged archive, validating it, and committing only after explicit approval.
- Establish and test a safe CBR metadata-write strategy. Python RAR libraries commonly support reading but not creating/replacing RAR archives. Do not silently convert CBR to CBZ or claim CBR write support until a tested approach is selected.
- Add bounded cover extraction and validate image dimensions before hashing.
- Add persistent SQLite state, cache, and cancellable jobs when batch workflows are introduced.
- Add filename parsing and ComicVine provider/search adapters using pinned, license-reviewed dependencies.
- Test the user's CBZ and RAR5 CBR fixtures in the actual Docker runtime.

The Python implementation must remain one runtime, one image, and one container. The mapped-folder browser is exposed through the read-only `/comics` mount. `/config` is reserved as persistent application storage. No code in this branch is production deployed.


### UI direction update: compact workspace and modal workflows

**Decision adopted:** keep the mapped-folder browser as the primary workspace and move detailed inspection into focused modal dialogs rather than expanding every comic into a long page section.

- Inspection results should render as a compact, clickable result list.
- Selecting a result opens a large, responsive detail dialog with Overview, Metadata, and Archive tabs.
- Dialogs should support close button, backdrop click, and Escape key, with an internally scrollable content area on small screens.
- Keep file/folder browsing and selection visible behind the dialog; do not navigate away from the current folder.
- Use the same modal pattern for future series search, issue matching, metadata review/editing, and settings workflows.
- Do not imply cover-image preview exists until a bounded cover extraction and preview endpoint is implemented.
- This UI refactor does not add metadata writes, scraping, or automatic scanning.

**Implementation status:** initial inspection-result modal and tabbed details implemented on the UI feature branch. Frontend build and interaction verification are pending.


### UI direction update: compact workspace and modal workflows

**Decision adopted:** keep the mapped-folder browser as the primary workspace and move detailed inspection into focused modal dialogs rather than expanding every comic into a long page section.

- Inspection results render as a compact, clickable result list.
- Selecting a result opens a large, responsive detail dialog with Overview, Metadata, and Archive tabs.
- Dialogs support close button, backdrop click, and Escape, with internally scrollable content on small screens.
- Keep file/folder browsing and selection visible behind the dialog.
- Use the same modal pattern for future series search, issue matching, metadata review/editing, and settings workflows.
- Cover previews are generated on demand in memory from the archive, converted to bounded JPEG thumbnails, and never extracted to a persistent directory.
- This UI direction does not add metadata writes, scraping, or automatic scanning.

**Implementation status:** modal inspection workflow merged. On-demand CBZ/CBR cover preview is implemented on the current feature branch; build and real-archive verification are pending.


## Cache and persistence implementation

**Status:** Implemented on the `sqlite-cache-management` feature branch, pending CI and review.

ComicSmith has a dedicated disposable SQLite cache at `/config/cache/comicsmith_cache.sqlite3`, separate from application settings, job state, backups, and mapped comic files.

- [x] Add provider-oriented cache categories for series searches, series metadata, issue metadata, and provider responses.
- [x] Add a separate cover-thumbnail cache, keyed by mapped file path, size, and modification timestamp so changed comic files receive fresh previews.
- [x] Apply default expiration: series searches 7 days, series and issue metadata 365 days, provider responses 30 days, cover thumbnails 30 days.
- [x] Expire stale entries on access and run cleanup at startup and every six hours.
- [x] Enforce a 1 GiB cache payload limit with least-recently-used eviction.
- [x] Preserve complete cached records when an incomplete response arrives.
- [x] Add cache schema versioning, SQLite WAL mode, and incremental space reclamation.
- [x] Add API endpoints and a Cache management dialog to view usage, clear individual categories, clear everything, and run cleanup manually.
- [x] Keep cache deletion isolated from comic archives, application settings, and backups.
- [ ] Verify behavior through CI and a live Docker deployment.
- [ ] Connect the series/issue/provider search workflows to these cache interfaces as those workflows are implemented.

Cache retention defaults are centralized in `backend/comicsmith/services/cache_store.py`. The initial UI exposes the current fixed defaults; configurable retention values can be added later without changing the cache data model.


### UI direction update: top menu and two-column inspection workspace

**Decision adopted:** replace the persistent folder-browser page and per-comic detail modal with a focused inspection workspace.

- [x] Move primary actions into a horizontal top menu: Open files, Open dir, and Cache settings.
- [x] Make Open files launch a modal mapped-directory picker with multi-file selection.
- [x] Make Open dir launch the same modal picker in directory mode, with recursive inspection of the chosen directory.
- [x] Display inspected/selected comics in a dedicated left column.
- [x] Display the active comic's cover preview and embedded metadata together in the right column.
- [x] Keep mapped-folder access read-only and avoid browser uploads.
- [x] Keep the layout responsive, stacking the columns on narrow screens.
- [ ] Verify frontend production build and picker interactions through CI.
- [ ] Verify the layout and cover preview in the running Docker image.

The older modal-detail UI direction is superseded by this workspace layout. The cache management dialog remains available from the top menu.

- **2026-12-20:** Reworked the inspection UI into a horizontal top menu with separate Open files and Open dir modal pickers, a selected-comics column, and a combined cover/metadata detail column. Added responsive styling and recorded the new UI direction. CI and live Docker verification pending.


### Archive integrity verification after writes and conversions (2026-12-21)

**Status:** Implemented on `fix/verify-installed-archive-integrity`, pending CI and review.

- [x] Read every member of staged CBZ output and verify ZIP CRCs before installation.
- [x] Re-open and inspect the final installed CBZ after a metadata write or CBR conversion.
- [x] Verify archive structure and readable ComicInfo metadata at the final destination.
- [x] Keep the original CBR until the installed CBZ passes the final integrity check.
- [x] Preserve the original CBZ in a temporary rollback copy until the installed replacement passes validation; remove the temporary copy after success.
- [x] Add regression tests for full archive validation, corrupted archives, and page-order mismatch.
- [ ] Verify backend tests and Docker runtime behavior through CI.

A failed post-install check must not be reported as a successful save. Failed CBR conversion removes the newly installed CBZ and retains the source CBR. Failed CBZ metadata replacement restores the original archive from its temporary rollback copy.

### ComicVine API-call minimization update (2026-12-21)

The provider now resolves saved Issue IDs before broad volume search, uses the issue's parent volume to avoid redundant identifier lookups, and skips broad search when a saved volume successfully verifies unless `force_search` is explicitly requested. Identical concurrent requests are coalesced. The provider exposes process-lifetime request, cache-hit, coalescing, retry, rate-limit, and error counters through its status and search responses. Provider response size is capped at 8 MiB. These counters reset when the application process restarts; durable historical usage accounting remains future work. Relevance-aware pagination now stops when a fetched page contains no title-relevant candidates, with a hard five-page cap.

### ComicVine integration notes (2026-12-21)

The first provider slice is implemented on the current collected-edition PR branch. It adds a server-side ComicVine client, volume search endpoint, bounded pagination, persistent cache integration, retry handling, Notes identifier extraction, saved issue-ID resolution, and explainable initial volume ranking. The API key is currently read from the `COMIC_VINE_API_KEY` container environment variable and is never sent to the browser. A settings UI and persistent credential management are still outstanding.

ComicVine volume records expose descriptive text, publisher, start year, issue count, and first/last issue references, but a reliable dedicated format field and definitive collected-issue contents are not assumed. Format inference is only a descriptive-text hint. Missing contents remain unknown. Issue-level search and matching are a separate remaining stage.


### ComicVine Notes provenance compatibility

ComicSmith recognizes the provenance format written by InkTag and ComicTagger, including application name/version, scrape timestamp, `[Issue ID ...]`, and optional `[Volume ID ...]` stamps. The Issue ID identifies the exact provider issue; the Volume ID identifies its parent series/volume. These identifiers must remain distinct.

- [x] Parse InkTag provenance records and both ComicVine identifiers.
- [x] Parse ComicTagger provenance records and Issue ID stamps when no Volume ID is present.
- [x] Preserve and expose application, version, timestamp, issue ID, and volume ID as provenance.
- [x] Verify a saved Volume ID directly through ComicVine and add its volume to candidate ranking.
- [x] Resolve a saved Issue ID independently and retrieve its parent volume where possible.
- [x] Add regression tests using the user's exact InkTag and ComicTagger Notes examples.
- [ ] Display existing provider provenance in the metadata review UI without rewriting Notes.


### ComicVine issue parent-volume validation (2026-12-21)

**Status:** Initial parent-volume validation merged into `main` through PR #14. Exact issue-number filtering is corrected in the follow-up work described below.

- [x] Independently verify each returned issue's parent Volume ID against the selected series before ranking or displaying it.
- [x] Exclude issue records with missing or mismatched parent-volume IDs.
- [x] Do not stop pagination because an unrelated volume happens to contain the requested issue number.
- [x] Return counts for excluded mismatched and missing parent-volume records to support diagnosis.
- [x] Add regression coverage for overlapping issue numbers across unrelated series, missing parent IDs, prefixed IDs, and pagination.

The provider-side `/issues/` filter uses the bare numeric volume ID (`filter=volume:<id>`). The `4050-` prefix is used for `/volume/{guid}` resource URLs, not in the issue-list filter. Parent-volume validation remains a second, mandatory safeguard. A configured-key live API test is still required.

### ComicVine Auto Identify workflow (2026-12-21)
**Implementation status:** Initial interactive series-to-issue identification workflow added on `feature-auto-identify-workflow`, pending CI and review.

- [x] Add a mapped-file Auto Identify action beside the selected comic details.
- [x] Open a modal with the local cover, ComicVine candidate cover, search activity log, and progress indicator.
- [x] Search and rank series using existing ComicInfo.xml values, filename clues, publisher/year hints, and saved ComicVine Notes identifiers.
- [x] Allow the user to select a series candidate before retrieving its issue records.
- [x] Add a cached, bounded ComicVine issue-list lookup scoped to the selected volume.
- [x] Rank issue candidates using exact issue-number and cover-year evidence, with pagination capped at five pages.
- [x] Show issue covers, issue numbers, dates, titles, provider IDs, and explainable evidence before selection.
- [x] Populate a proposed identification result in the workspace without modifying the comic archive.
- [ ] Add cover-image similarity scoring and confidence calibration. Current candidate points are evidence scores, not probabilities.
- [ ] Connect the selected match to a full editable ComicInfo review form and explicit save operation.
- [ ] Verify the ComicVine issue-list filter against live API responses and representative series, including collected editions and variants.
- [ ] Run backend tests, frontend production build, and Docker validation through CI.

The workflow deliberately separates series selection from issue selection. It does not assume a volume-level match is an issue-level match, and it does not save metadata automatically. Cover comparison is currently visual and manual, not an automated image-similarity score.


### ComicTagger-style selected-series issue-list workflow (2026-12-21)

**Status:** Implemented on `fix-comicvine-issue-volume-filter`, pending CI and review.

- [x] Selecting a ComicVine series loads its issue-list pages using that exact Volume ID.
- [x] Verify each issue's parent Volume ID before it can enter the selected series list.
- [x] Load subsequent pages even when the requested issue number appears on an earlier page, so the result is a reusable series issue list rather than a premature single-number lookup.
- [x] Cache each provider page through the existing persistent issue-metadata cache; repeated searches for another issue number or year reuse cached pages.
- [x] When an issue number is supplied, return only exact issue-number matches from the verified selected series.
- [x] If the requested number is absent, return an empty candidate list and an explicit no-match result. Never pad results with other issues from the same or another volume.
- [x] When no issue number is supplied, retain the selected-volume issue list for collected-edition browsing.
- [ ] Live-test the ComicVine issue endpoint and page behavior with a configured API key, including volumes with more than 500 issues.
- [ ] Run backend tests, frontend production build, and Docker validation through CI.

The issue-list retrieval remains bounded to five pages of up to 100 records each per selection. A volume larger than 500 issues may require a future explicit pagination control. ComicVine responses are cached page-by-page, so subsequent lookups reuse already fetched pages.


### ComicVine exact issue candidate filtering correction (2026-12-21)

**Status:** Implemented on the identification viewer branch, pending CI and live ComicVine verification.

- [x] Continue retrieving the selected volume's bounded, cached issue pages.
- [x] Validate every issue's parent Volume ID before considering it.
- [x] If an issue number is requested, return only exact issue-number matches from that selected volume.
- [x] If no exact match exists, return zero candidates instead of showing unrelated issues from the selected volume.
- [x] Preserve full selected-volume issue browsing when no issue number is supplied, including collected-edition workflows.
- [x] Update the identification UI empty state so a missing issue is clearly distinguished from a loading state.
- [x] Add regression tests for exact-match-only results, missing requested issues, and no-number series browsing.

The earlier implementation filtered out cross-volume records but still returned every issue from the selected volume when an issue number was requested. That was not the intended Auto Identify behavior. This correction makes the issue candidate list specific to the requested issue while retaining the separate no-number browsing mode.

### ComicVine identification viewer redesign (2026-12-21)

**Status:** Implemented on feature branch, pending automated checks and review.

- [x] Split identification into Series, Issues, and Review stages.
- [x] Keep the local comic cover and filename visible in a compact context strip.
- [x] Add cover-first series and issue galleries with a list-view toggle.
- [x] Show publisher, year, issue count, provider IDs, and candidate evidence.
- [x] Keep issue candidates scoped to the verified selected ComicVine volume.
- [x] Add a dedicated side-by-side cover review before accepting a candidate.
- [x] Make search activity collapsible while retaining progress and errors.
- [x] Preserve read-only behavior: accepting a candidate only creates a workspace proposal.
- [ ] Verify responsive behavior and live cover rendering in the Docker image.

The redesign changes identification viewer presentation and navigation only. It does not change provider search, candidate ranking, volume validation, caching, or archive write behavior.

### ComicVine issue filter correction (2026-12-21)

- [x] Correct the `/issues/` filter to send `volume:<numeric-id>` without the `4050-` resource prefix.
- [x] Add a client regression test asserting the exact decoded filter value and pagination parameters.
- [x] Preserve strict response-side parent Volume ID validation before issue candidates are ranked or displayed.
- [ ] Verify the corrected request against ComicVine with the configured API key, including the `Absolute Batman: Beyond Ark M` one-shot.

The incorrect prefixed filter could return an empty issue list even when the selected volume was correct. The fix does not broaden results across volumes. Existing page cache entries use a different request key, so the corrected request naturally fetches and caches the newly keyed response.

### Confidence-based Auto Identify selection (2026-12-21)

- [x] Automatically advance from series search when a verified saved Volume ID is available and does not conflict with the saved Issue ID parent.
- [x] Otherwise auto-select a series only when title evidence is exact/close, the score clears a minimum threshold, there are no publisher/year conflicts, and the lead over the next eligible candidate is at least 15 points.
- [x] Retrieve issues only from the selected, verified volume.
- [x] Prefer a verified saved Issue ID when it appears in the selected volume's verified issue list.
- [x] Otherwise auto-select an issue only when the requested issue number has one unique candidate, or one unique candidate also matches the supplied cover year.
- [x] Advance directly to the side-by-side review stage after an unambiguous issue match.
- [x] Keep ambiguous series, duplicate issue variants, and missing issue numbers without a saved Issue ID in manual selection.
- [x] Preserve the explicit final review and Use this match action. No archive or ComicInfo.xml changes occur during auto-selection.
- [ ] Verify behavior through frontend build and interactive tests, including duplicate issue variants and conflicting saved IDs.

Scores remain evidence points, not probabilities. Auto-selection is deliberately conservative and never treats a score alone as proof.


### Identification session state isolation (2026-12-21)

- [x] Group temporary Auto Identify workflow state into one structured session object.
- [x] Associate each session with the selected comic path and a monotonically increasing session ID.
- [x] Abort active provider requests and invalidate the session when the user closes the dialog.
- [x] Start each new Auto Identify operation with clean state and freshly derived filename/ComicInfo clues.
- [x] Reset identification state when the selected comic changes while the dialog is open.
- [x] Ignore asynchronous responses and completion handlers from cancelled or superseded sessions.
- [x] Abort a previous issue-list request when another series is selected, preventing late results from replacing the newer selection.
- [x] Keep the persistent SQLite provider cache untouched when resetting temporary UI state.
- [ ] Verify TypeScript production build and interactive cancellation/switch-comic behavior through CI and Docker.



### ComicInfo schema alignment foundation (2026-12-21)

**Status:** Implemented on `feature-comicinfo-schema-metadata`, pending automated checks and review.

The metadata parser reads legacy ComicInfo files into the normalized model. On metadata save, the writer targets the stable Anansi Project ComicInfo v2.0 element model and emits only supported v2.0 fields. Unknown elements, root attributes, draft-only extensions, and unsupported page attributes are discarded. This is a schema-alignment foundation, not a claim that every archive is fully XSD-validated yet.

- [x] Expand normalized metadata coverage to the v2.0 fields, including alternate series/number/count, imprint, page count, black-and-white, manga, scan information, age rating, community rating, main character/team, and review.
- [x] Parse structured Pages entries, including image index, page type, double-page, image size, image dimensions, key, and bookmark.
- [x] Read recognized legacy/draft extensions for inspection where useful, but discard them when saving v2.0 output.
- [x] Validate edited numeric fields, enumerations, community ratings, page indexes, page types, and page attributes before serialization.
- [x] Insert newly created elements in the v2.0 schema sequence and remove unknown existing elements and root attributes on save.
- [x] Preserve unknown attributes on retained Page elements when editing the page list.
- [x] Expose the expanded normalized metadata through the existing archive inspection response.
- [ ] Add schema-fixture coverage against the upstream v1.0 and v2.0 XSDs, including legacy files that should remain readable.
- [ ] Decide and document explicit v1.0/v2.0 output compatibility behavior for consumers that have not adopted the v2.0 Manga enumeration.
- [ ] Build the five-tab editor only after the expanded metadata model and save path are verified.
- [ ] Add archive-derived page dimensions and byte sizes to the page inspection model, without making unnecessary ComicVine requests.

**Compatibility notes:** ComicInfo creator roles remain single XML elements whose multiple names are represented as comma-separated values. The editor may present those values as individual people, but must serialize them according to the format. ComicInfo `Notes`, `Review`, and `Web` remain separate fields. ComicVine provenance must be managed without overwriting unrelated user text. The v2.1 draft is not treated as the stable write target. Unknown and draft-only data is intentionally discarded on save, per product decision. No backups are created. Archive replacement must be atomic and must leave the original archive untouched if validation or writing fails.


### Saved ComicVine ID verification before fast-path (2026-12-21)

- [x] Resolve the saved Issue ID and its parent Volume ID before any broad search.
- [x] Verify the saved volume title against the comic's local series name.
- [x] Reject the fast path when publisher, saved issue number, issue year, or saved Issue ID parent-volume evidence clearly conflicts.
- [x] Skip broad search only when the saved identity passes verification.
- [x] On mismatch or unresolved IDs, run a fresh broad search without including the suspect saved volume or awarding it a ranking bonus.
- [x] Do not pass an unverified saved Issue ID into issue auto-selection.
- [ ] Add automated cover-image comparison to saved-ID verification. Perceptual cover evidence must account for alternate covers and collected editions, and must not treat a low similarity score alone as proof of a different series.
- [ ] Verify the fast path and fallback against live ComicVine records and representative incorrect saved IDs.
