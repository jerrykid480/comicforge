# ComicForge Data Model and Database Ownership

**Status:** Proposed design, documentation prepared 2026-12-27. Application implementation is not authorized by this document.
**Design baseline:** `main` at `112601ceb6f0ed83dc78a516e0e70ddc15ea0927` (PR #371).
**Deployment assumption:** The next database architecture rollout will be tested against a fresh Docker installation with a newly created `/config` volume. The project owner has explicitly said existing user data does not need to be retained. No migration from the previous `/config` contents is required for that rollout.

## 1. Design goals

1. Give every SQLite database one clear data owner and lifecycle.
2. Keep durable user/application state out of disposable caches.
3. Keep high-write background jobs isolated from preferences and provider caching.
4. Keep short-lived discovery snapshots separate from both durable application state and provider cache eviction.
5. Preserve current user-visible behavior, retention rules, API contracts, archive workflows, and browser behavior unless separately approved.
6. Make a clean Docker startup create every required schema deterministically and repeatably.
7. Avoid a wholesale database rewrite, ORM adoption, or generic migration framework without a demonstrated need.

## 2. Current storage observed in source

| Store | Current path/name | Current contents and behavior |
|---|---|---|
| Application preferences | `/config/settings.sqlite3` | `app_settings`; defaults are seeded by `AppSettingsStore`. WAL is enabled during initialization. Connections use a 30-second timeout and busy timeout. |
| Provider and cover cache | `/config/cache/application.sqlite3` | `cache_entries`, `cache_meta`, plus the durable `comicvine_series` and `series_move_destinations` tables. Cache entries have category TTLs, expiry and LRU indexes, incremental auto-vacuum, and a 1 GiB payload cap. |
| Discovery snapshots | `/config/cache/discovery.sqlite3` | Recursive discovery and browse snapshots, foreign-key cascades, WAL, 10-minute inactivity expiry, and a maximum of four sessions per snapshot type. |
| Auto Run jobs | `/config/jobs/jobs.sqlite3` | Durable jobs, items, snapshots, results, and events. Schema version 1, WAL, foreign keys, `synchronous=FULL`, 30-second busy timeout, interrupted-job recovery, and bounded retention. |
| Browser inspection cache | IndexedDB `comicforge-inspection-cache` | `pageNames` keyed by comic path. Rename moves the key; inspection reset clears the store. It is browser-local, not a backend SQLite database. |

Other browser-local heartbeat and missed-completion bookkeeping remains in localStorage and is not part of the backend database design.

### Current ownership defect

`comicvine_series` is durable identification history with a 365-day inactivity expiry. `series_move_destinations` is durable remembered Move destination history with no current time-based expiry. Both are currently created and accessed by their service connection functions in the same SQLite file as disposable provider cache entries.

The cache schema reset currently drops only `cache_entries`, and cache clear deletes cache-entry rows, not those history tables. That separation is implicit and fragile: the tables share a file and are initialized through service-level connection code rather than an explicit application-data schema owner.

## 3. Proposed target ownership

Keep the existing four backend database files and browser IndexedDB. Do not combine all data into one SQLite file and do not rename paths as part of this change.

| Store | Target owner | Tables/data |
|---|---|---|
| Application database, retaining current filename `/config/settings.sqlite3` | Application settings and durable user/application state | `app_settings`, `comicvine_series`, `series_move_destinations` |
| Provider cache, retaining `/config/cache/application.sqlite3` | Disposable provider and cover cache only | `cache_meta`, `cache_entries` |
| Discovery database, retaining `/config/cache/discovery.sqlite3` | Short-lived discovery and browse snapshots | Existing discovery and browse session/entry tables |
| Jobs database, retaining `/config/jobs/jobs.sqlite3` | Durable Auto Run execution and history | Existing jobs, job items, job events, and schema migration metadata |
| Browser IndexedDB | Browser-local page inspection state | Existing `pageNames` object store |

The settings database becomes the application database in terms of ownership, although its on-disk filename remains `settings.sqlite3` to avoid an unnecessary path change. The `app_settings` table and settings API remain intact.

### Why this is the preferred design

- It fixes the actual ownership problem by moving durable history out of the disposable cache database.
- It avoids adding a fifth backend database or merging job writes into settings.
- Jobs retain their existing independent transaction, recovery, and retention lifecycle.
- Discovery remains isolated from provider-cache eviction and has its own short-lived lifecycle.
- Existing paths remain stable, reducing Docker volume and operational changes.
- It avoids an unnecessary schema rebuild of the jobs and discovery databases.

## 4. Table-level target

### Application database

**`app_settings`**

- Keep the current key/value JSON structure and configured flag.
- Keep current defaults and the existing settings API.
- Keep the former `settings.json` file unused.

**`comicvine_series`**

- Keep the current columns: `volume_id`, `series_name`, `publisher`, `series_start_year`, `confirmed_at`, and `last_used_at`.
- Keep the volume ID as the primary key.
- Keep the case-insensitive series-name index and last-used index.
- Preserve the 365-day inactivity expiry and the current behavior of refreshing last-used time only after successful ComicVine verification.
- Continue storing series-level associations only. Individual issue IDs remain in each comic's ComicInfo Notes/provenance and are not duplicated in this table.

**`series_move_destinations`**

- Keep the current columns: `normalized_series`, `series_name`, `destination`, and `updated_at`.
- Keep `normalized_series` as the primary key.
- Preserve conservative identity normalization: trim, collapse whitespace, case-fold, and retain punctuation and words.
- Preserve the rule that one batch moving the same normalized series to multiple destinations does not arbitrarily replace the remembered destination.
- Preserve the existing no-expiry behavior unless a separate product decision changes it.

### Provider cache database

- Keep `cache_meta` and `cache_entries` only.
- Keep category TTLs, indexes, 1 GiB payload cap, expiry cleanup, LRU eviction, and incremental auto-vacuum behavior.
- Cache clear and cache schema reset must affect only disposable provider cache data.
- Do not create or query durable application-history tables from this database.

### Discovery and jobs databases

Keep their current schemas, indexes, transaction boundaries, retention, cleanup, and recovery behavior. Do not merge either database into the application database.

### Browser IndexedDB

Keep the existing database name, object store, and path-key behavior. A backend database ownership change does not justify changing browser page-name caching. Continue to treat path changes as explicit cache-key updates and ensure inspection replacement does not leave stale page-name state.

## 5. Fresh-install initialization

The next rollout is a clean install. The project owner does not require old user data to be migrated or retained.

Required startup behavior:

1. Ensure `/config`, `/config/cache`, and `/config/jobs` exist.
2. Initialize the application database schema, including all three application-owned tables.
3. Initialize the provider cache schema with only cache-owned tables.
4. Initialize the discovery schema.
5. Initialize the jobs schema and preserve its current recovery sequence.
6. Fail startup clearly if a required database cannot be created or validated. Do not silently fall back to another path or store.
7. Repeated initialization against an already initialized fresh volume must be safe and must not reset user settings or durable history.

Schema DDL belongs in an explicit initialization path owned by each store. Read/write connection factories should open configured connections, not create tables or run schema changes on every operation. The exact startup ordering and whether a small shared connection utility is justified must be established from the implementation and tests before coding.

There is no copy-forward migration from the previous `/config` volume in this rollout. Do not add migration code solely to preserve the old `comicvine_series` or `series_move_destinations` rows. Future upgrades that change an already deployed schema still need deliberate, versioned upgrade behavior and must not be conflated with this clean-install bootstrap.

## 6. Connection and transaction policy

Do not homogenize SQLite settings simply because the stores use the same library.

- Preserve per-store connection timeout and busy-timeout behavior.
- Preserve WAL where currently enabled and verify the effective journal mode for each store.
- Preserve `foreign_keys=ON` for jobs and discovery, where relational cascades are used.
- Preserve `synchronous=FULL` for jobs.
- Preserve incremental auto-vacuum and cache size/eviction policy for provider cache.
- Preserve row factories, locks, connection lifetimes, transaction scopes, and explicit `BEGIN IMMEDIATE` operations.
- Do not introduce cross-database transactions. The target keeps writes within each owning database.
- A shared helper may centralize genuinely identical connection setup, but must support per-database options and must not hide transaction ownership.

## 7. Related application and frontend state

This document records data ownership, not a proposal to move all transient frontend state to SQLite.

- Unsaved metadata drafts remain frontend session state. They must not be written to persistent storage merely because the database architecture is being revised.
- Identify proposals and their selected field sets remain keyed per comic path in frontend state. Rename remaps the relevant key, Move removes the moved comic's pending proposal, and a new inspection replaces the proposal collection.
- The current path is not a stable comic identity across rename or Move. If a future requirement needs drafts or identity records to survive path changes or format conversion, define a stable comic identity separately and review the effect on jobs, cache keys, IndexedDB, and archive operations. Do not introduce a new identity table as part of this ownership correction without evidence and approval.
- Job item snapshots and file fingerprints remain in the jobs database. They represent a queued execution snapshot, not a general comic master record.
- Provider cache entries remain disposable and may be regenerated. Cache parent-key invalidation and fingerprint versioning must continue to prevent stale derived results.
- Browser page-name data remains a path-keyed optimization. It is not authoritative comic metadata.

## 8. Acceptance tests for implementation

The implementation PRs must add focused tests before changing the services.

### Fresh bootstrap

- A new empty config directory creates all expected database files and directories.
- The application database contains `app_settings`, `comicvine_series`, and `series_move_destinations`.
- The provider cache database contains cache-owned tables only and does not contain either durable history table.
- Discovery and jobs tables and indexes are created as expected.
- Repeated startup is idempotent and preserves settings/history created after first startup.
- A database initialization failure is reported and does not leave the app apparently healthy.

### Ownership and behavior

- Recording, finding, refreshing, and expiring ComicVine series history works from the application database.
- Move destination lookup and recording works from the application database with exact current normalization and conflict behavior.
- Clearing provider cache preserves app settings and both history tables.
- Cache schema version reset affects cache entries only.
- Cache expiry and LRU eviction cannot delete or alter application data.
- Discovery expiry and session limits remain unchanged.
- Auto Run queueing, restart recovery, event pagination, and retention remain unchanged.
- Browser IndexedDB page-name rename/reset behavior remains unchanged.

### Integrity and regression

- All four backend databases pass `PRAGMA integrity_check` after initialization and representative operations.
- Foreign-key checks pass for databases using foreign keys.
- Existing settings, identification, Move, cache, discovery, jobs, and startup test suites pass.
- API response shapes and user-visible workflows remain unchanged.
- Repository integrity, frontend build, Docker validation, PR CI, and post-merge CI pass.

## 9. Implementation sequence

1. Approve this ownership design and the fresh-install assumption.
2. Add tests for the target schema ownership and startup behavior, with failures demonstrating the current ownership mismatch.
3. Move history schema creation and both history services to the application database. Remove their table creation from ordinary connection paths.
4. Verify provider cache clear, eviction, and schema reset cannot affect application-owned data.
5. Verify discovery and jobs behavior and startup/restart lifecycle.
6. Consider shared connection setup only after ownership is clear. Keep this as a separately reviewable change if it materially affects multiple stores.
7. Update `ARCHITECTURE.md`, `ROADMAP.md`, `PROJECT_STATUS.md`, `DECISIONS.md`, and `CODE_REVIEW.md` in the same implementation PR as applicable.

## 10. Open questions

- Should the file currently named `settings.sqlite3` eventually be renamed to `application.sqlite3`? This design deliberately defers that cosmetic path change.
- Should ComicVine identification history ever become non-expiring? Current 365-day inactivity behavior is preserved.
- Should Move destination history ever have a retention policy? Current indefinite behavior is preserved.
- Is a common connection helper justified after the ownership move? Decide from the actual shared options and test coverage, not from the existence of multiple SQLite files.
- Is a stable comic identity needed beyond current path-keyed drafts, job snapshots, and browser cache? No such identity is introduced by this proposal.
