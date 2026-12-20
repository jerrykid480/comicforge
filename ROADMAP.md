# ComicSmith Roadmap

This document is the persistent project tracker and source of truth for the intended direction, milestones, and important decisions. Update it as work is completed or the plan changes.

**Current phase:** Phase 2, comic archive and metadata foundation  
**Overall status:** Read-only CBZ and CBR inspection implemented, single-container packaging and Docker Hub publishing workflow added, deployment verification pending  
**Last updated:** 2026-12-20

## Product goal

Build an independent, self-hosted comic tagging and library management application using the strongest reusable parts of ComicTagger and its supporting comic metadata ecosystem, while creating a substantially better user experience.

ComicSmith is not intended to be a cosmetic reskin or a fork that retains the existing Qt interface. It will have its own application architecture and UI.

## Product principles

- **Correct identification first:** prioritize matching accuracy over automatic tagging speed.
- **Explainable results:** show why a series or issue was suggested and what evidence supports the match.
- **Safe writes:** uncertain matches must be reviewed, never silently written.
- **Preserve metadata:** read existing ComicInfo.xml and other supported metadata, and make it available as useful evidence without blindly trusting potentially incorrect values.
- **Separate search workflows:** issue search and series search have different requirements and must both be designed and tested.
- **Responsive feedback:** show search progress, rate limits, cancellation, and errors clearly.
- **Batch capability:** support efficient review and tagging across many files after single-file workflows are reliable.
- **Compatibility:** preserve support for comic archive formats and metadata formats supported by the chosen libraries.
- **License compliance:** review upstream licenses, dependencies, and attribution obligations before copying or adapting code.

## Proposed technical direction

- **Backend:** Python service layer using FastAPI.
- **Frontend:** React with TypeScript, compiled to static assets for production.
- **Packaging:** one Docker image and one container. FastAPI serves both the API and compiled frontend.
- **Comic processing:** evaluate ComicTagger, comicapi, and related libraries for archive reading, metadata conversion, and identification logic.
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

## Adopted deployment decision: one Docker image

**Decision adopted:** the normal self-hosted installation is one Docker image and one running container.

- The frontend is compiled during the Docker build.
- FastAPI serves the compiled frontend and the API from the same process.
- The published image is `DOCKERHUB_USERNAME/comicsmith`.
- A successful CI run after a push to `main` publishes the `develop` tag.
- Manually running the Docker publish workflow publishes the `latest` tag.
- Pull request checks do not publish images.
- Publishing requires the `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` GitHub Actions secrets.

## Milestones

### Phase 0: Foundation and technical review
**Status: In progress**

- [x] Create the ComicSmith repository.
- [x] Establish this roadmap and project direction.
- [x] Inspect the current ComicTagger development branch and relevant supporting libraries in detail.
- [ ] Review licenses, dependency compatibility, and attribution requirements.
- [x] Identify reusable archive, metadata, search, and matching modules.
- [x] Define the backend/frontend boundary and initial data models.
- [x] Record the preliminary architecture decision before implementation.

**Review notes:** See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the source review, reuse recommendations, proposed service boundary, initial data concepts, and remaining validation questions. The design is preliminary. Dependency compatibility and exact reuse strategy have not yet been proven in a build.

**Exit criteria:** a documented, license-aware technical design and a clear list of reusable components.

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
- [x] Add the unar backend utility to the Docker image for compressed RAR member reads.
- [x] Accept both CBZ and CBR uploads through the same inspection API.
- [x] Extend the frontend file picker and inspection details to show both formats.
- [x] Add focused CBR tests for page ordering, metadata parsing, password-protected metadata, and invalid archives.
- [ ] Verify the CBR path against real RAR3 and RAR5 comic samples in Docker.
- [x] Record real-world Teenage Mutant Ninja Turtles (TMNT) #023 CBZ and Teenage Mutant Ninja Turtles (TMNT) #024 RAR5 CBR reference cases without committing copyrighted archives.
- [x] Add optional real-archive integration tests driven by local fixture paths.
- [x] Ignore the local real-comics fixture directory so sample archives cannot be committed accidentally.
- [ ] Display archive details, embedded metadata, and cover image preview.
- [ ] Add metadata validation and safe write-to-copy behavior.
- [ ] Integrate and validate ComicTagger/comicapi archive handling before deciding whether the temporary ZIP path should be replaced.
- [ ] Add 7Z support.

**Security and compatibility notes:** CBR inspection reads archive headers and member data through rarfile. The project Docker image installs unar as the external decompression backend. The initial implementation does not extract the comic's page images to the application filesystem. Password-protected ComicInfo.xml is rejected. Synthetic CBR tests pass in CI, and a Docker image build passes. Real reference samples are documented in test-data/README.md and optional local fixture tests are available, but the real RAR5 file has not yet been run through the ComicSmith Docker image. RAR3 and multi-volume/encrypted archive compatibility remain unverified.

**Exit criteria:** complete read-only inspection for supported formats, cover preview, normalized metadata, and safe staged-write design. Current CBZ/CBR implementation is an initial slice, not full phase completion.

### Phase 3: Search and identification engine
**Status: Not started**

- [ ] Implement issue-level search as its own workflow.
- [ ] Implement series-level search as its own workflow.
- [ ] Reuse and adapt proven ComicTagger matching logic where licensing permits.
- [ ] Use filename, existing metadata, issue number, year, publisher, volume, and title variants as evidence.
- [ ] Add result ranking and explainable match evidence.
- [ ] Handle annuals, one-shots, variants, reprints, collected editions, and ambiguous volumes.
- [ ] Add caching and rate-limit-aware API access.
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

### Phase 5: Batch tagging and library workflows
**Status: Not started**

- [ ] Add folder/library scanning.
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
- **2026-12-20:** Consolidated production deployment into one image and container. The root Dockerfile builds the React frontend and runs it alongside FastAPI, Compose exposes one service on port 8000, and the Docker Hub workflow publishes `develop` after successful main-branch CI or `latest` when manually dispatched. Actual Docker Hub publishing awaits repository secrets.
