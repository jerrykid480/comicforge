# ComicSmith Integration Proof of Concept

**Status:** Design and source review completed, runtime comparison not yet executed  
**Date:** 2026-12-20  
**Purpose:** Select a maintainable implementation boundary for ComicTagger, InkTag, and ComicSmith.

## Product constraints

ComicSmith is a metadata and scraping manager, not a reader. Kavita remains responsible for reading and browsing. ComicSmith must:

- Scan explicitly mapped comic folders, without uploading the user's archive collection.
- Read CBZ and CBR metadata without extracting entire comics to disk.
- Search series and issues independently, using filenames, folder context, existing ComicInfo, and user-entered terms.
- Retrieve and normalize provider metadata, initially prioritizing ComicVine.
- Preview covers for identification and metadata review.
- Write metadata only after user approval, with validation, backup, and recovery.
- Run as one Docker image and one container from the user's perspective.
- Keep database, cache, thumbnails, jobs, and backups in persistent app data, not in the image. Original comic files remain in their mapped folders.

## Source-level findings that shape the experiment

### ComicTagger

The current ComicTagger source provides a Python-native provider architecture:

- `ComicTalker.search_for_series` defines provider search, title sanitization, caching expectations, and rate-limit callbacks.
- The ComicVine talker caches series searches, limits broad pagination to a bounded result set, and stops paging when result titles diverge from the requested title.
- The provider distinguishes series search, issue lookup, series metadata, and issue lists.
- ComicVine request limiting differs between the built-in key and a personal key.
- QuickTag uses pHash, dHash, and aHash results, groups by provider IDs, scores Hamming distances, filters weaker groups, and distinguishes confident from probable matches.

**Implication:** ComicTagger's provider/search logic is the strongest fit for the first ComicSmith scraping engine. Keep its provider behavior behind ComicSmith-owned interfaces. Do not import Qt or desktop orchestration.

QuickTag's current design uses an external cover-hash service. Treat that as optional, not a required dependency. Local perceptual hashing can be evaluated separately.

### InkTag

The reviewed InkTag Core source provides:

- CBZ metadata reads using a fast ZIP random-access path, then sequential streaming fallback.
- CBR and fallback archive reads through SharpCompress.
- A 64 KiB file stream with shared read access, intended to be friendlier to network and FUSE mounts.
- Archive member enumeration, natural image ordering, cover extraction, and cancellation.
- A public `MetadataEditor` facade for several metadata operations, while the underlying `ComicArchiveHandler` is internal.
- ComicVine search and scraping services, including series lookup, issue search, volume-first resolution, cover similarity, and candidate confidence.
- Archive security checks, atomic file helpers, metadata backups, and batch rollback/recovery patterns.

**Important API finding:** `ComicArchiveHandler` is internal, but InkTag exposes a public `MetadataEditor` facade that delegates to it. The public facade includes archive support checks, metadata reads, async reads, metadata edits, XML updates, image entry listing, cover extraction to file or bytes, cover hashing, and candidate cover hashes. `UpdateMetadataXml` defaults to creating a backup. This means a worker may be able to reuse the required operations without forking InkTag Core, provided the referenced Core project and its public API are compatible with a standalone worker. The internal handler itself should remain encapsulated.

**Implication:** InkTag is a strong archive/editing candidate, but a .NET worker adds a second runtime and process boundary to the current Python/FastAPI application.

## Options considered

| Option | Description | Benefits | Costs / risks |
|---|---|---|---|
| A. Python-only | Keep FastAPI and use tested ComicTagger/comicapi components for archive, metadata, and provider work | One runtime, direct reuse of Python provider logic, simplest deployment and debugging | May require adapting archive write/backup behavior; must verify CBZ/CBR edge cases and safe writes |
| B. Python API + .NET worker | Keep FastAPI and React, run a private InkTag-derived worker in the same image for archive, metadata, cover, and safe-write operations | Reuses more InkTag archive and backup behavior while retaining ComicTagger Python provider logic | Two runtimes, IPC protocol, worker lifecycle, duplicate data models, more complex logs and cancellation |
| C. .NET backend | Move API and domain services to .NET, reuse InkTag Core directly, adapt ComicTagger search behavior | One primary runtime and closer InkTag integration | Larger rewrite, loses direct Python reuse of ComicTagger, provider behavior must be ported or separately hosted |

## Recommended direction

**Do not commit to a hybrid architecture yet.** The current evidence favors keeping ComicTagger's provider/search layer in Python. It does not yet prove whether archive operations should remain Python or move to an InkTag-derived .NET worker.

Run a narrow A-versus-B proof of concept first. The public `MetadataEditor` facade makes Option B more practical than initially estimated, because the worker may not need a fork or internal API exposure. Option C should only be pursued if the experiment shows that the worker boundary is disproportionately expensive and a .NET backend materially simplifies the system.

The production deployment remains one image and one container in all options. A private worker is an implementation detail, not a second user-managed container.

## Proof-of-concept scope

Use the same local fixture files for both implementations:

- Teenage Mutant Ninja Turtles (TMNT) #023 CBZ.
- Teenage Mutant Ninja Turtles (TMNT) #024 RAR5 CBR.
- Synthetic CBZ fixtures with missing metadata, malformed metadata, large metadata, unusual entry order, and legacy ComicBookInfo where supported.
- Additional locally available RAR3/RAR5 fixtures if licensed and available.

Do not commit copyrighted comic archives. Keep fixtures outside the repository and provide paths through environment variables.

### Required operations

1. Inspect archive type, entry count, image count, and natural page order.
2. Read ComicInfo.xml without extracting page images.
3. Read legacy ComicBookInfo if the selected implementation supports it.
4. Extract only the cover image bytes to a bounded cache file.
5. Parse and normalize ComicInfo fields without losing supported values.
6. Generate a staged metadata update without touching the original.
7. Validate the staged archive and metadata.
8. Replace the original only in a separate explicit test, after backup creation.
9. Restore the original metadata/archive after simulated interruption or failed replacement.
10. Cancel long-running operations and confirm temporary files are cleaned up.

Provider/search tests should remain separate from archive benchmarks:

1. Series search by title and year.
2. Issue search by series, issue number, and year.
3. Direct issue lookup by provider ID.
4. Cached repeat search.
5. Rate-limit response and retry behavior.
6. Cancellation during provider requests.
7. Ambiguous and misleading metadata, including the Batman (2025) and Batman: Daylight regression cases.

Do not use live ComicVine credentials in automated CI. Use recorded, sanitized response fixtures for deterministic tests, then perform a separate manual API smoke test when credentials are configured.

## Rejected alternative: .NET worker contract (retained as historical design notes)

If a .NET worker is selected, expose a narrow, versioned JSON-lines protocol over standard input/output. Keep standard output exclusively for protocol responses and send diagnostics to standard error.

Example request shape:

```json
{
  "protocolVersion": 1,
  "requestId": "unique-request-id",
  "operation": "inspect",
  "path": "/comics/example.cbz",
  "options": {
    "includeCover": true,
    "maxCoverBytes": 8388608
  }
}
```

The worker should reference the pinned InkTag.Core project/package and call only its public `MetadataEditor` facade. Do not expose or depend on internal archive classes. The worker must never accept arbitrary output paths from an untrusted request. ComicSmith validates that the input path is inside a configured library root. The worker returns structured metadata, archive facts, bounded cover bytes or a managed cache reference, and structured errors.

Required operations are deliberately narrow:

- `inspect`
- `read_metadata`
- `extract_cover`
- `stage_metadata`
- `validate_staged_archive`
- `commit_staged_archive`
- `restore_backup`

Each operation needs cancellation, timeouts, request correlation, bounded output, and explicit error codes. Do not expose InkTag's internal classes directly as the protocol.

## Measurement and acceptance criteria

Record results in a checked-in comparison table after actually running both paths.

| Measure | Acceptance requirement |
|---|---|
| Correct archive detection | CBZ and supplied CBR fixtures correctly identified |
| Metadata fidelity | All supported ComicInfo fields survive read, normalize, write, and read-back |
| Original preservation | Inspection and staging do not modify the source archive |
| Safe write | Failed validation never replaces the source |
| Recovery | Backup restore succeeds after simulated interrupted replacement |
| Resource bounds | Metadata and cover reads have explicit size limits; no full comic extraction for inspection |
| Network filesystem behavior | Read-only scan works on representative mapped/FUSE/SMB paths where available |
| Cancellation | Cancellation is prompt enough to stop queued work and clean staging files |
| Operational cost | Measure image size, cold start, memory, CPU, and throughput on the same host |
| Maintainability | Worker protocol and adapters are small, versioned, tested, and isolated |

A worker is justified only if it materially improves archive compatibility, metadata fidelity, safe writes, or performance enough to offset the second runtime and process boundary. If results are comparable, prefer Python-only.

## Security checks

- Treat all archive entries as untrusted input.
- Enforce entry-count and decompressed-size limits.
- Reject traversal paths and links if extraction is ever needed.
- Do not extract comic pages just to inspect metadata.
- Validate canonical library roots and symlink resolution before opening a requested file.
- Use temporary sibling files for staged replacement on the same filesystem.
- Keep backups under persistent app data, with clear retention and recovery behavior.
- Never silently overwrite files when a match is uncertain.
- Never auto-apply a match solely because a cover hash or confidence threshold is high.

## Current conclusion

The source review supports **ComicTagger for provider/search behavior** and **InkTag for archive editing and recovery patterns**. A follow-up API inspection confirmed that InkTag's public `MetadataEditor` facade exposes the read, edit, XML update, image listing, cover extraction, and hashing operations needed to build a worker without directly accessing its internal archive handler. It does not yet justify adopting both runtime stacks. The next engineering task is to implement and run the narrow archive comparison against the same fixtures, then record measured results before changing the production backend architecture.

No runtime benchmark, Docker build, or integration test is claimed by this document.
