# ComicSmith Technical Architecture Review

**Status:** Phase 0 review, initial findings  
**Reviewed:** 2026-12-20  
**Upstream reference:** [ComicTagger develop](https://github.com/comictagger/comictagger/tree/develop)

## Executive summary

ComicTagger is a useful technical foundation, but ComicSmith should not inherit its desktop application structure. The strongest approach is to reuse or depend on the proven comic-domain components where practical, then place them behind a new application service layer and web API.

The current ComicTagger repository is Python-based and its default branch is `develop`. Its repository metadata identifies Apache License 2.0. The repository's packaging configuration declares Python 3.10 or newer and includes optional GUI, archive-format, and metadata-format dependencies. These facts make reuse plausible, but the exact dependency set must be tested in ComicSmith's target container before it is locked.

## Upstream components reviewed

| Component | Observed responsibility | ComicSmith direction |
|---|---|---|
| `comicapi.comicarchive` | Opens comic archives, loads tag plugins, reads and writes metadata, exposes page and archive operations | Reuse or wrap behind a safe archive service |
| `comicapi.genericmetadata` | Normalized metadata model, including series, issue, publisher, dates, credits, page data, IDs, and source origin | Strong candidate for the canonical metadata interchange model |
| `comicapi.filenameparser` and related utilities | Parses comic filenames and normalizes title/issue information | Reuse as one evidence source, never as the only source |
| `comictalker.comictalker` | Provider abstraction for series search, issue data, series data, and issue lists | Reuse/adapt the provider interface behind a ComicSmith provider service |
| `comictalker.talkers.comicvine` | ComicVine-specific search and data retrieval | Candidate provider implementation, subject to API behavior and dependency tests |
| `comictalker.comiccacher` | SQLite-backed caching for series and issue responses | Reuse ideas or adapt behind a cache interface |
| `comictaggerlib.quick_tag` | Cover-hash lookup and matching/filtering logic | Evaluate as a separate identification signal, not a replacement for text/metadata matching |
| Qt selection and tagging windows | Desktop interaction and orchestration | Replace with web UI and API-driven job workflows |

The upstream source contains both domain logic and UI-specific orchestration. ComicSmith should avoid importing Qt windows or making its backend depend on Qt.

## Search and identification findings

### Provider search is not the same as final matching

The ComicTalker abstraction defines provider operations such as series search, fetching a series, fetching issue metadata, and fetching issues within a series. Its series-search contract explicitly allows provider-side title sanitization and caching, and describes stopping pagination when later results diverge too far from the requested title.

This suggests a useful separation for ComicSmith:

1. Parse the archive filename and read embedded metadata.
2. Build a search context from filename, existing tags, and user-entered terms.
3. Ask one or more provider adapters for candidate series or issues.
4. Normalize provider results into shared internal models.
5. Rank candidates using multiple evidence signals.
6. Present the evidence and uncertainty to the user.
7. Only write after explicit confirmation.

Provider search should retrieve candidates. A separate ranking layer should decide which candidates best fit the comic.

### Collected editions use two independent numbering systems

A collected edition can have a ComicInfo `Number` value that describes the original issues contained in the book, while a provider's issue number or volume number describes the collected publication itself. These values must remain separate in parsing, provider normalization, candidate ranking, UI presentation, and metadata writes.

For example, ComicInfo `Number=2-7` can mean that the book collects original issues #2 through #7. A provider may identify the collected publication as volume 2, issue 2. The provider's issue number must not be compared with the start of the local range as if both fields described the same numbering system.

ComicSmith's provider-neutral model should therefore retain:
- The exact local ComicInfo range string, plus parsed inclusive start/end values.
- Provider publication issue number.
- Provider volume number.
- Explicit contained-issue coverage, when the provider actually supplies it.
- The source series identity for each coverage range, because collections can include issues from multiple series.

Candidate evidence should compare local contained-issue ranges only with explicit provider contents/coverage. Publication-number hints compare only with provider publication issue numbers, and volume hints compare only with provider volume numbers. Missing provider coverage is unknown, not a match or a conflict. Exact coverage should rank above broader coverage, and contradictory coverage should be a negative signal.

The initial provider-neutral comparison utility is `backend/comicsmith/services/collection_candidate_evidence.py`. It returns explainable evidence items and a provisional aggregate score. Its weights are not calibrated confidence and it is not yet connected to ComicVine retrieval. Provider response normalization, multi-series coverage, and integration with the complete evidence ranker remain implementation work.

### Series search and issue search remain separate workflows

Series search should rank series-level attributes such as normalized title, aliases, start year, publisher, volume, issue count, and format. It should not assume that the filename alone identifies the series.

Issue search should evaluate issue number, issue title, cover/date information, series identity, publication year, publisher, and relevant existing metadata. A series selection should narrow issue candidates, but issue search must also support direct user search and metadata-derived clues.

Both workflows can share normalization, evidence scoring, provider adapters, and result models. They should retain distinct request and response semantics so that improving one does not silently regress the other.

### Existing ComicInfo.xml must be treated as evidence, not truth

The GenericMetadata model includes provider/source identity fields, series and issue IDs, original hash, series aliases, title aliases, issue and volume numbers, publisher, date, credits, and other useful attributes.

ComicSmith should preserve the raw/current embedded metadata and expose it as a candidate with provenance. If it contains a prior provider ID, ComicSmith can attempt to resolve that ID and place the result near the top, but it must still compare the result against the filename, user query, year, publisher, issue number, and other evidence. A stale or incorrect ID must not override contradictory evidence.

The UI should clearly distinguish:
- Existing embedded metadata
- A candidate resolved from a stored provider ID
- Fresh search results
- A user-confirmed selection

## Archive and metadata handling

ComicArchive provides a useful high-level abstraction for supported archive types and metadata tag plugins. GenericMetadata provides a shared model for metadata conversion. These are preferable to writing a new CBZ/CBR and ComicInfo implementation from scratch.

ComicSmith should initially use a read-first workflow:
- Inspect archive validity and page list.
- Read existing metadata without changing the source file.
- Preview the cover and key metadata.
- Write to a temporary copy or staged output.
- Validate the staged archive and metadata.
- Replace the original only after an explicit user action and successful validation, with a recoverable backup strategy.

The supported archive formats depend on installed plugins and optional dependencies. Do not claim a format is supported merely because the upstream project has an adapter. Confirm the exact runtime capability in the ComicSmith image.

## Cache and provider behavior

The upstream ComicCacher uses SQLite and is designed to cache series and issue metadata. ComicTalker contracts also describe caching expectations and rate-limit callbacks.

ComicSmith should retain a persistent cache, but place it behind a service interface so expiration, provider identity, schema versioning, and cache invalidation can be tested independently. Search jobs should expose progress, rate-limit waits, cancellation, and provider errors to the UI.

Do not download a multi-gigabyte provider database as a prerequisite. Start with provider API calls plus a compact local cache and only add indexing if measured performance justifies it and the provider terms allow it.

## Licensing and dependency notes

- ComicTagger's repository metadata identifies Apache License 2.0, and the source files reviewed include Apache 2.0 notices.
- The separately published `comictagger/comicapi` repository also identifies Apache License 2.0, but its repository history is older than the current `comicapi` code embedded in ComicTagger. Prefer evaluating the version shipped with the current ComicTagger source rather than assuming the standalone repository is current.
- Apache 2.0 permits reuse and modification subject to its conditions. If code is copied or adapted, retain required copyright and license notices, include the license, mark modified files appropriately, and preserve any applicable NOTICE content. Review the exact files and their headers before copying.
- ComicTagger's setup configuration currently declares Python `>=3.10`, with dependencies including requests, Pillow, pyrate-limiter, comicfn2dict, and optional PyQt6, PyQt6-WebEngine, py7zr, rarfile, and comicinfoxml packages. This is not a recommendation to install every extra in the web service.
- The project must inspect transitive licenses and the current upstream dependency versions before a distributable release. This review is not legal advice.

## Proposed application boundary

The following is a proposed boundary for implementation, not a claim that these modules already exist:

```text
React + TypeScript UI
        |
        | HTTP API / progress stream
        v
FastAPI application
        |
        +-- Library and file service
        +-- Archive inspection and safe-write service
        +-- Metadata normalization service
        +-- Search job service
        |      +-- Series search workflow
        |      +-- Issue search workflow
        +-- Candidate ranking and evidence service
        +-- Provider adapters (ComicVine, future providers)
        +-- Cache and persistence service
        |
        v
ComicTagger/comicapi reusable domain components
```

Keep provider calls and archive operations out of route handlers. Use background jobs for longer searches and batch work. Start with SQLite for application state and cache metadata, but do not store large comic binaries in SQLite.

## Initial data concepts

- **ComicFile:** path, archive type, size, modification time, validity, page count, cover preview reference.
- **EmbeddedMetadata:** parsed metadata, raw source tag, tag format, read timestamp, source file fingerprint.
- **SearchRequest:** workflow type, user query, file context, provider selection, cancellation state.
- **SeriesCandidate:** provider ID, title, aliases, publisher, start year, issue count, cover, source URL.
- **IssueCandidate:** provider ID, series ID, issue number, title, publication date, cover, source URL.
- **MatchEvidence:** evidence type, observed value, candidate value, score contribution, explanation.
- **TaggingDecision:** selected candidate, user confirmation, target tag format, write status, backup reference.

Candidate and evidence models should retain provider IDs and provenance so that a later user correction can be audited and used to improve future matching.

## Decisions and open questions

### Recommended now

1. Use Python for the backend and React/TypeScript for the UI, subject to a small Phase 1 proof of concept.
2. Keep FastAPI as the leading API candidate.
3. Reuse ComicTagger's comicapi and provider logic where dependency and licensing review permits.
4. Replace Qt UI and Qt worker orchestration with API-level services and cancellable background jobs.
5. Keep series and issue search as distinct workflows with shared ranking primitives.
6. Make match evidence visible and require confirmation for uncertain matches.
7. Use SQLite for initial application state and provider cache.
8. Make archive writes staged and recoverable.

### Still to validate

- Exact versions and compatibility of comicapi, ComicVine provider dependencies, archive plugins, and metadata packages in a Python container.
- Whether current ComicTagger source can be consumed as a dependency cleanly, or whether a small maintained compatibility layer/vendor subset is more reliable.
- Provider API limits, credentials, terms, and expected response behavior.
- The exact archive formats to enable in the first release.
- The progress transport, likely server-sent events or WebSockets, after the first job prototype.
- Whether the initial database needs only SQLite or a separate search index later.

## Review limitations

This is a source and packaging review, not an executed compatibility test. No code has been copied into ComicSmith, no dependencies have been installed, and no Docker build or automated tests have been run. Phase 0 remains open until the remaining compatibility checks and architecture decisions are validated.


## Dependency review: packaging details

The current ComicTagger `develop` branch packaging metadata was inspected directly on 2026-12-20.

### ComicTagger runtime dependencies

The upstream `setup.cfg` declares Python `>=3.10`. Its base install requirements include:

- `appdirs`
- `beautifulsoup4`
- `chardet`
- `comicfn2dict`
- `importlib-metadata`
- `isocodes`
- `natsort`
- `packaging`
- `pathvalidate`
- `Pillow`
- `pyrate-limiter`
- `PyYAML`
- `requests`
- `settngs`
- `text2digits`
- `typing-extensions`
- `wordninja`
- `pyicu` on non-Windows platforms
- `zipremove` on Python versions below 3.16

The GUI is an optional extra that adds PyQt6. The qtw extra adds PyQt6 and PyQt6-WebEngine. CBR and 7Z support are also optional extras, using rarfile and py7zr respectively. The all extra includes the GUI and several optional archive and metadata packages, so it is not appropriate as the default backend installation.

### Standalone comicapi repository caveat

The separately published `comictagger/comicapi` repository reports version 3.2.0 in its setup configuration and has a much older history than the current ComicTagger develop branch. Its declared dependencies include Pillow, natsort, rapidfuzz, pycountry, text2digits, and wordninja. It also declares optional CBR and 7Z dependencies.

Do not assume that installing the standalone PyPI/repository version gives the exact code and behavior used by current ComicTagger develop. Before choosing a dependency strategy, compare the embedded/current source, package releases, and APIs. Pin an explicitly tested version or commit.

### What this means for ComicSmith

1. Do not install the ComicTagger `all` extra in the backend container.
2. Keep PyQt6 out of the runtime unless a concrete non-UI dependency unexpectedly requires it.
3. Enable archive support deliberately. CBZ/ZIP should be the first baseline; CBR/RAR and 7Z need explicit container-level tests and external-tool validation where applicable.
4. Keep image processing dependencies because cover previews and image-based matching require them.
5. Validate ICU availability and behavior in the target Linux image before deciding whether it is required for the initial release.
6. Pin versions after a reproducible install and import smoke test. Floating dependency ranges are not sufficient for a production Docker image.
7. Inspect licenses for all transitive dependencies and optional archive tools before publishing a distributable image.

### Compatibility test still required

No package installation or Docker build has been performed as part of this source review. The next technical gate is a small isolated container test that installs the proposed backend-only dependency set and verifies imports and real archive operations against representative CBZ files. CBR and 7Z should be tested as separate optional capabilities.



## Architecture decision: selective reuse, independent implementation

**Decision status:** Adopted as the project direction on 2026-12-20. Individual dependency and code-adoption choices remain subject to compatibility and license checks.

ComicSmith will be an independent application that selectively reuses ComicTagger's proven comic-domain capabilities. It will not import the entire ComicTagger desktop application, retain its Qt interface, or blindly copy its internal structure. It will also avoid rewriting stable archive and metadata functionality without a technical reason.

### Reuse policy

1. **Prefer a maintained package dependency** when the required component is independently packaged, compatible with ComicSmith's supported Python runtime, has acceptable dependencies, and can be tested at a pinned version.
2. **Wrap reused functionality** behind ComicSmith-owned interfaces. Application services must not depend on Qt windows, Qt signals, or desktop-specific orchestration.
3. **Adapt selectively** when upstream behavior is valuable but its current coupling, limitations, or API shape do not fit ComicSmith.
4. **Vendor source only as a last resort** when a required component cannot be consumed cleanly as a package. Keep the copied subset small and isolated under an explicitly named upstream compatibility area.
5. **Write new code** for ComicSmith's application API, web UI, job lifecycle, progress/cancellation, candidate evidence and ranking, review workflows, safe-write policy, and persistence orchestration.
6. Do not copy code merely because it exists upstream. First determine whether a package dependency, wrapper, or small adapter is sufficient.

### Initial component decisions

| Area | Decision | Boundary |
|---|---|---|
| Comic archive operations | Prefer reuse | Wrap archive open/read/write operations in a ComicSmith archive service. Verify format support in the actual container. |
| Generic comic metadata | Prefer reuse/adaptation | Use a proven metadata representation where compatible, with ComicSmith-owned normalization and validation. |
| ComicInfo.xml conversion | Prefer reuse | Keep format conversion separate from application workflows and test round trips. |
| ComicVine provider | Reuse/adapt selectively | Put it behind a ComicSmith provider interface, including rate limits, caching, errors, and cancellation. |
| Filename parsing | Reuse as one input | Treat parsed filename values as evidence, not unquestionable truth. |
| Series search | Adapt proven retrieval and matching ideas | Implement a distinct ComicSmith series-search workflow and result model. |
| Issue search | Adapt proven retrieval and matching ideas | Implement a distinct ComicSmith issue-search workflow and result model. |
| Candidate ranking | Build and own | Use explainable evidence contributions, regression tests, and conservative confidence behavior. |
| Cover/hash matching | Evaluate and selectively reuse | Treat as one signal, with clear provenance and collision/ambiguity handling. |
| Qt UI and desktop dialogs | Replace | No Qt UI dependency in the ComicSmith backend. |
| Background work and progress | Replace | ComicSmith-owned cancellable jobs and API progress events. |
| Batch tagging and review | Build new | Review queues, explicit decisions, staged writes, and recoverable backups. |

### Upstream source and license controls

For every adopted upstream package or copied/adapted source subset, record:
- Upstream repository and exact release, tag, or commit.
- Package name and pinned version, if installed as a dependency.
- License and required copyright, license, and NOTICE material.
- Exact files or modules reused, if source is copied.
- ComicSmith modifications and the reason for each material divergence.
- Compatibility tests and regression tests that protect the adopted behavior.

If source is vendored, preserve applicable upstream notices and mark modified files. Keep it isolated so it can be compared with upstream and replaced without rewriting application services. Do not assume the license of a repository automatically covers every transitive dependency or separately sourced file. Complete file-level and transitive dependency review before distribution.

### Rules for implementation

- The backend must not import ComicTagger Qt window or UI modules.
- The UI and HTTP route handlers must not call upstream internals directly. They call ComicSmith-owned services.
- Upstream adapters must translate upstream data and errors into ComicSmith-owned models.
- Series and issue search remain separate workflows even when they share normalization, provider adapters, cache, and scoring primitives.
- Existing ComicInfo.xml and provider IDs are evidence with provenance, not authority.
- No uncertain candidate is silently written to a comic.
- Archive writes are staged, validated, and recoverable, with explicit user confirmation.
- Pin and test dependencies. Do not track a moving upstream branch as a production dependency.

### Revisit criteria

Reconsider a reuse decision if the upstream component is unmaintained, incompatible with the supported runtime, introduces unacceptable dependencies or licensing obligations, prevents safe cancellation or error handling, or cannot pass ComicSmith's regression tests. Any replacement should preserve the externally observable behavior that ComicSmith relies on, unless a deliberate product decision changes it.


## InkTag technical review and cross-project adoption

**Reviewed:** 2026-12-20  
**Upstream references:** [InkTag upstream](https://github.com/aurora7795/InkTag), [ComicTagger](https://github.com/comictagger/comictagger)

### InkTag repository distinction

The user's `jerrykid480/inktag` repository is a Docker packaging/wrapper repository. The application source reviewed is in `aurora7795/InkTag`. Do not treat the wrapper as the implementation source.

The upstream InkTag application uses C#/.NET 10 for InkTag.Core, with an Avalonia desktop UI and CLI/MCP capabilities. The project review identified SharpCompress, SkiaSharp, and Linux native Skia assets among its core dependencies. The upstream project identifies an MIT license. Record and preserve the exact upstream version/commit and applicable notices before copying code.

### InkTag components reviewed

| Component | Relevant behavior | ComicSmith assessment |
|---|---|---|
| `ComicArchiveHandler` | CBZ fast path, sequential streaming fallback, SharpCompress fallback, metadata reads without extracting the whole archive, natural image ordering, cover extraction, cancellation-aware APIs | Strong candidate for reuse if .NET integration is clean. Compare with comicapi and current Python implementation before selecting one archive engine. |
| `ComicInfo` editing / `MetadataEditor` | Reads and writes comic metadata | Reuse or adapt its validation and editing behavior, subject to a single canonical metadata contract. |
| `ComicVineProvider` | ComicVine provider implementation | Compare with ComicTagger's ComicVine talker for coverage, query behavior, result normalization, API limits, and maintenance. |
| `MetadataScraperService` | Scraping orchestration | Reuse/adapt provider orchestration concepts, not necessarily the full service. |
| `BulkScrapeQueueService` | Bulk scraping queue | Useful model for batch jobs; ComicSmith still owns its job lifecycle, progress, cancellation, and review state. |
| `ScraperCacheService` | Scraper response caching | Reuse/adapt cache behavior behind ComicSmith-owned persistence interfaces. |
| `ComicFilenameParser` | Filename parsing plus parent/grandparent directory context and acronym handling | Compare with comicapi parsing. Choose one coherent parser pipeline and test acronym/title edge cases. |
| `PerceptualHashService` | Cover perceptual hashing | Useful optional matching signal. Hash matches must be corroborated and must not independently trigger writes. |
| `ArchiveSecurity` | Archive extraction/path security limits | Reuse/adapt security controls, and independently test archive traversal and resource exhaustion defenses. |
| `AtomicFile` | Atomic file replacement | Strong safe-write pattern to adopt if semantics are suitable for target filesystems. |
| `MetadataBackupService` | Metadata backup and restoration support | Strong candidate for backup/rollback design. |
| `KomgaSyncService` | Komga integration | Not a current requirement. User uses Kavita. |

The review also identified useful upstream tests for archive behavior, backup/rollback, bulk scraping, filename parsing, perceptual hashing, metadata editing, and provider behavior. These tests should inform ComicSmith's regression plan, but they are not substitutes for tests against ComicSmith's own service boundary.

### ComicTagger search and matching details

ComicTagger's provider abstraction separates series lookup, issue lookup, and fetching metadata. Its QuickTag path adds a distinct cover-identification method:

- It can compute average, difference, and perceptual hashes for a cover.
- It queries a cover-hash service and groups results by provider IDs.
- It compares Hamming distances across hash types, limits candidate groups, and filters weaker matches.
- It can fetch candidate issue metadata in bulk where supported.
- It cross-checks series title and normalized issue number against embedded metadata.
- Its code distinguishes confident and probable matches rather than treating every hash hit as exact.

This is valuable as an optional identification route, especially when filenames or embedded metadata are poor. It also introduces dependence on a separate hash service if used in that form. ComicSmith should initially prioritize direct provider search and local evidence. Cover hashing can be an additional signal, with a replaceable provider and no mandatory external hash service.

### Cross-project component policy

Use the adoption matrix in `ROADMAP.md` as the project tracker. The guiding rules are:

1. Do not maintain duplicate archive engines without a measured reason.
2. Do not maintain multiple competing ComicInfo metadata models in application services.
3. Compare ComicTagger and InkTag ComicVine behavior before selecting the provider implementation.
4. Reuse/adapt filename parsing, cover hashing, and bulk scraping only behind ComicSmith-owned interfaces.
5. Prefer InkTag's safe archive, atomic replacement, and backup patterns where verified.
6. Build ComicSmith's web UI, API, job orchestration, evidence ranking, user review, and persistence ownership.
7. Do not build a reader, page viewer, or Komga-first integration. Kavita remains the reader.

### .NET and Python architecture gate

No final decision has been made to embed InkTag.Core, port it to Python, or migrate ComicSmith to .NET. The current prototype is Python/FastAPI with React/TypeScript, while InkTag.Core is .NET 10.

Before significant further archive/metadata implementation, build a focused proof of concept comparing:
- A small .NET worker with a versioned JSON request/response contract.
- A Python-only implementation using the best compatible ComicTagger/comicapi components.
- Optionally, a .NET backend migration if it substantially simplifies reuse and operations.

Measure image/container size, cold start, throughput, cancellation, error handling, CBZ/CBR compatibility, metadata round-trip fidelity, and safe replacement/rollback. Keep the external deployment as one image and one container regardless of the internal choice. Select one primary archive/metadata engine after the proof of concept.

### Review limitations

This is a source-level component review, not a full audit of every source file or an executed compatibility test. No InkTag code has been integrated into ComicSmith as part of this review. Exact upstream commits, full dependency/license inventory, and runtime behavior must be confirmed before adoption.


## Integration proof of concept: findings and next gate

The detailed experiment plan is in [INTEGRATION_POC.md](INTEGRATION_POC.md). The source review supports a more specific split than the initial component matrix:

- Keep ComicTagger's Python-native ComicTalker and ComicVine provider behavior as the leading scraping candidate. Its series search includes cached lookup, title sanitization, bounded pagination, title-divergence stopping, and rate-limit callbacks. Its issue retrieval consults cached series/issue data before making additional provider requests.
- Treat ComicTagger QuickTag cover matching as an optional identification signal. It uses pHash, dHash, and aHash, groups by provider IDs, scores hash distances, and distinguishes confident and probable groups. Its default design relies on an external hash service, so do not make that service a required ComicSmith dependency.
- Treat InkTag's archive and metadata stack as the leading safe-write candidate. Its CBZ path uses ZIP random access and sequential fallback, while CBR/fallback archive operations use SharpCompress. It includes cover extraction, cancellation, archive limits, metadata editing, atomic file helpers, backup manifests, and batch rollback/recovery patterns.
- Note that InkTag's `ComicArchiveHandler` is internal. Reuse from a separate worker requires a public facade, a maintained upstream patch/fork, or a small adapter inside the worker. It is not a drop-in external API.
- Do not copy InkTag's automatic visual-match application behavior. ComicSmith requires user review and explicit write approval, regardless of a high confidence score.

### Preliminary architecture recommendation

Keep the current React frontend and Python/FastAPI API while evaluating a narrow .NET worker for archive and metadata operations. Do not introduce the worker until the proof of concept demonstrates a material improvement over Python-only archive handling. Compare Python-only against Python API plus .NET worker using the same real CBZ/CBR fixtures and metadata round-trip tests. A full .NET backend migration remains a fallback option only if the worker boundary proves more complex than moving the backend.

The external deployment must remain one image and one container. The .NET worker, if selected, is private to the container and communicates through a versioned, narrow JSON-lines protocol. It must not create a separately managed container.

No runtime comparison or benchmark has yet been executed. The current repository's Python archive inspector remains a prototype and is not approved as the final archive/write architecture.


### Follow-up: InkTag public archive API inspection

A direct inspection of `src/InkTag.Core/MetadataEditor.cs` and `InkTag.Core.csproj` refined the integration risk assessment.

- InkTag Core targets `.NET 10` and pins SharpCompress 0.50.5, SkiaSharp 3.119.4, and SkiaSharp.NativeAssets.Linux 3.119.4.
- `ComicArchiveHandler` is internal, but the public `MetadataEditor` facade delegates to it and exposes archive support checks, metadata reads (including async), metadata edits (including async), raw ComicInfo XML updates, image entry listing, cover extraction to path or bytes, cover hashing, and candidate cover hashes.
- `UpdateMetadataXml` defaults to `createBackup = true`.
- This means a small .NET worker can potentially reference InkTag.Core and use its public facade without forking Core or making internal classes public. The worker should not depend on internal implementation classes.

This reduces the technical risk of Option B. It does not remove the second-runtime cost, nor does it establish that InkTag's archive operations meet ComicSmith's exact security, metadata fidelity, and filesystem requirements. The POC must verify public API behavior, backup path configuration, CBR support, staged replacement semantics, and cancellation. The project file and public API are source-inspected only; no worker build has been run.


## Adopted decision: Python-only implementation

**Decision adopted 2026-12-20:** ComicSmith will use Python for the complete backend. Do not add a .NET worker or migrate the backend to .NET.

- Keep FastAPI and the current React/TypeScript frontend.
- Use ComicTagger as the primary reference for ComicVine provider/search behavior and candidate retrieval.
- Reimplement selected InkTag archive, ComicInfo editing, cover extraction/hash, archive security, atomic replacement, backup, and rollback behavior in ComicSmith-owned Python modules.
- Prefer tested Python libraries when suitable, and write focused Python code where no dependency provides the required behavior.
- Keep archive and metadata operations behind ComicSmith-owned service interfaces.
- Keep the external deployment to one image and one container, with one backend runtime.

### Initial implementation

The draft branch `python-inktag-adaptations`, tracked by [PR #1](https://github.com/jerrykid480/comicsmith), begins the Python implementation:

- `archive_safety.py`: validates archive member paths, symlinks, entry counts, declared uncompressed size, and compression ratios.
- `archive_inspector.py`: applies those checks during CBZ and CBR read-only inspection.
- `safe_files.py`: stages a replacement beside the destination, backs up the original, validates staged bytes, and uses atomic replacement.
- `cover_hash.py`: computes local 64-bit average, difference, and DCT perceptual hashes, plus Hamming distance.

Initial PR CI reported 35 passed and 2 skipped for the backend, and the frontend build passed. Docker image build was still running at the time this note was written. The skipped tests require local real comic fixtures and do not establish real-world CBR compatibility.

### Remaining implementation gates

Python RAR libraries are generally much stronger at reading than writing RAR archives. ComicSmith must not silently rename or convert CBR archives to CBZ. Implement and test CBZ metadata rewriting first, while separately evaluating a safe and legally distributable CBR metadata-write strategy. Until that is proven, CBR metadata writes must be clearly unsupported rather than risking archive corruption.

Mapped-folder scanning, persistent SQLite state, bounded cover extraction, ComicInfo unknown-field preservation, and explicit review/approval before writes remain required foundational work.


## ComicVine provider and identification foundation

The initial ComicVine integration is server-side. The API key is read from the `COMIC_VINE_API_KEY` container environment variable and is never returned to the browser. Provider responses use the existing SQLite cache, bounded pagination, request timeouts, and conservative retry handling for transient/rate-limit responses.

The mapped archive inspector preserves ComicInfo `Notes`. The Notes parser recognizes ComicTagger/Mylar CVDB and ComicVine Issue ID stamps, Comicbox issue URNs, and ComicVine issue URLs. A saved issue ID is resolved through the issue endpoint, then its parent volume is retrieved where possible. This identifier is strong prior evidence, not unconditional authority: the associated series metadata is still compared with current local evidence.

The first volume ranker uses normalized series title/aliases, publisher, start year, and a previously resolved volume ID. Scores are relative evidence points, not calibrated probabilities. Format labels such as TPB, compendium, omnibus, and hardcover are inferred only from explicit descriptive text. ComicVine does not provide a dependable dedicated format field for all records, and the current provider model does not claim to expose original collected-issue coverage. Missing coverage therefore remains unknown. Issue-level matching, additional metadata signals, UI credential configuration, and calibration remain future work.


## ComicVine Notes provenance compatibility

ComicInfo `Notes` may contain provenance records such as:

- `Tagged with InkTag 0.14.1 using info from Comic Vine on YYYY-MM-DD HH:MM:SS. [Issue ID 1200818] [Volume ID 160511]`
- `Tagged with ComicTagger 1.6.0b5 using info from Comic Vine on YYYY-MM-DD HH:MM:SS. [Issue ID 900357]`

ComicSmith parses the application name, version, timestamp, Issue ID, and optional Volume ID without changing the original Notes text. Issue ID and Volume ID are separate provider references: the former identifies one issue, the latter identifies its parent series/volume. When both are available, ComicSmith independently verifies both references and uses the saved volume as prior series evidence. The issue lookup is also used to check its parent volume. A saved ID is not treated as infallible if current metadata conflicts with it.
