# Production Redesign Migration

**Status: Complete.** The approved production redesign and responsive workspace navigation are implemented in merged PRs #433–#455 and subsequent follow-ups.

## Current implementation

The production frontend owns presentation, workspace navigation, and stable action dispatch. Backend services remain authoritative for mapped-folder access, archive operations, ComicVine, jobs, metadata validation and persistence, rename/move, settings, and cache operations.

The shared navigation definitions live in `frontend/src/navigation/menuOptionLibrary.ts`; stable action IDs dispatch through `menuActionRegistry.ts` to existing application handlers. The same active workspace menu is rendered across desktop and mobile, with measured-width overflow into More.

The redesign reused existing backend APIs, job stores, SQLite settings, cache endpoints, and archive-operation boundaries. It did not introduce a new API, database, or schema migration.

## Preserved boundaries

- Production uses mapped paths and real backend state, not prototype sample records or simulated success.
- Backend validation and confirmation boundaries remain authoritative.
- The existing Move interaction and its saved-Series destination history were retained.
- Responsive layouts are one application, not separate mobile and desktop implementations.

## Historical implementation detail

The former phase-by-phase migration diary and control-by-control prototype comparison have been removed from active documentation. Use merged PR history for that chronology, [ARCHITECTURE.md](../ARCHITECTURE.md) for current implementation, and [DECISIONS.md](../DECISIONS.md) for approved behavior.
