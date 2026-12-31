# ComicForge Data Model and Storage Ownership

**Status:** Current implementation reference, verified against `main` on 2026-12-31.
**Source of truth:** Current schema initializers and service code. This document summarizes ownership; it is not a migration proposal.

## Persistent storage

| Store | Location | Owns |
|---|---|---|
| Application SQLite | `/config/settings.sqlite3` | Application preferences, confirmed ComicVine series history, remembered Move destinations, persistent ComicVine request history. |
| Provider cache SQLite | `/config/cache/application.sqlite3` | Provider response/cache metadata and bounded cached payloads. Disposable cache data only. |
| Auto Run job store | Under `/config`, managed by the job store | Durable job/item state and bounded job events/history. |
| Browser IndexedDB | Browser-managed | Page-name and other browser-local presentation state. It is not authoritative comic metadata. |

Application-owned tables and indexes are initialized by `services/application_database.py`. Ordinary request-history connections do not perform schema DDL. The provider cache has separate ownership and cleanup rules. ComicVine request history is durable application state and must not be removed by provider-cache cleanup.

## ComicRecord and metadata lifecycle

The frontend maintains one canonical `ComicRecord` per inspected comic. It contains stable identity, current metadata, the immutable inspection baseline, and inspection context needed by workspaces.

- Manual edits, accepted Auto Run Dry Run proposals, and Bulk Edit update the existing record through shared edit operations.
- Pending state is derived from baseline/current comparison. Do not add a second dirty map or duplicate pending metadata store.
- Pages are a complete list value. Replacing Pages replaces the list; it is not merged with old entries.
- A staged cover replacement contributes to overall pending archive state separately from XML metadata comparison.
- The shared save orchestrator builds a complete payload from the current record. The backend canonicalizes metadata, serializes ComicInfo XML, performs the archive transaction, verifies the written result, and returns the inspection used to rebase the record.
- Failed saves retain the current record and baseline. Successful saves rebase the baseline from the verified result.
- Auto Run persists the inspected record snapshot and archive fingerprint. It does not reconstruct the metadata baseline by rereading the archive during job processing.

The Pages workspace consumes `ComicRecord.metadata.pages`. Archive page images may be scanned by the explicit double-page detection action, but Page records are not sourced from an independent archive-page model in the frontend.

## Ownership boundaries

- Backend services own persistent schemas, archive access, ComicInfo validation/serialization, and durable job lifecycle.
- API modules validate request/response shapes and translate service errors. Service modules do not import FastAPI or API route modules.
- Frontend navigation, drafts, selection, and presentation state are not alternate persistence sources for comic metadata.
- Provider cache eviction must not affect application preferences, confirmed-series history, Move destination history, or request-budget history.

## Related references

- [ARCHITECTURE.md](../ARCHITECTURE.md): current services, APIs, archive lifecycle, and runtime map.
- [DECISIONS.md](../DECISIONS.md): accepted data ownership and metadata workflow rules.
- [PROJECT_STATUS.md](../PROJECT_STATUS.md): current implementation status.
