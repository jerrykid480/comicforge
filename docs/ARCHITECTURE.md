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
