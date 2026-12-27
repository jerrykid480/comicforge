# ComicForge Data Model and Database Ownership

**Status:** Application-database ownership completed in merged PR #373. Shared low-level SQLite connection setup completed in merged PR #375. Provider-cache incremental auto-vacuum initialization was corrected in PR #378; the owner deployed it and verified the existing cache database is at `PRAGMA auto_vacuum=2`. The one-time existing-database VACUUM upgrade path is being removed because the only existing database has already been upgraded.
**Design baseline:** `main` at `c44d26d4d4d32a381ba26e4e161b777ce80ec4c8` after merged PR #373.
**Deployment verification:** The database ownership redesign was rolled out against a fresh Docker installation with a newly created `/config` volume. The project owner did not require existing user data to be retained, so no migration was needed. All four backend SQLite databases were created and passed SQLite integrity checks.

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
| Application database | `/config/settings.sqlite3` | At the pre-implementation baseline, `app_settings` only. PR #373 centralizes the `app_settings`, `comicvine_series`, and `series_move_destinations` schemas here. WAL is enabled during initialization. Connections use a 30-second timeout and busy timeout. |
| Provider and cover cache | `/config/cache/application.sqlite3` | At the pre-implementation baseline, `cache_entries`, `cache_meta`, and the two durable history tables. PR #373 leaves only `cache_entries` and `cache_meta` in this database. Cache entries have category TTLs, expiry and LRU indexes, and a 1 GiB payload cap. Cache initialization configures incremental auto-vacuum before enabling WAL on a newly created database. Existing deployed data was upgraded in PR #378 and verified by the owner; initialization no longer performs an automatic existing-database rebuild. |
| Discovery snapshots | `/config/cache/discovery.sqlite3` | Recursive discovery and browse snapshots, foreign-key cascades, WAL, 10-minute inactivity expiry, and a maximum of four sessions per snapshot type. |
| Auto Run jobs | `/config/jobs/jobs.sqlite3` | Durable jobs, items, snapshots, results, and events. Schema version 1, WAL, foreign keys, `synchronous=FULL`, 30-second busy timeout, interrupted-job recovery, and bounded retention. |
| Browser inspection cache | IndexedDB `comicforge-inspection-cache` | `pageNames` keyed by comic path. Rename moves the key; inspection reset clears the store. It is browser-local, not a backend SQLite database. |

Other browser-local heartbeat and missed-completion bookkeeping remains in localStorage and is not part of the backend database design.

### Ownership defect at the pre-implementation baseline

`comicvine_series` is durable identification history with a 365-day inactivity expiry. `series_move_destinations` is durable remembered Move destination history with no current time-based expiry. At the PR #372 baseline, both were created and accessed by their service connection functions in the same SQLite file as disposable provider cache entries.

The cache schema reset dropped only `cache_entries`, and cache clear deleted cache-entry rows, not those history tables. That separation was implicit and fragile because durable history shared the cache file and was initialized through service-level connection code rather than an explicit application-data schema owner.

PR #373 addresses this by moving both history services to the existing settings database and centralizing all three application-owned table definitions in `services/application_database.py`.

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
- Record an explicit manual confirmation when the user clicks **Use this match** in Stage 3, after validating the selected issue and volume IDs. This write is independent of ComicInfo.xml save and stores only the series-level volume association.
- Do not record automatic candidates, series browsing selections, or generic issue metadata lookups without an explicitly selected volume/issue pair.
- Continue storing series-level associations only. Individual issue IDs remain in each comic's ComicInfo Notes/provenance and are not duplicated in this table.

**`series_move_destinations`**

- Keep the current columns: `normalized_series`, `series_name`, `destination`, and `updated_at`.
- Keep `normalized_series` as the primary key.
- Preserve conservative identity normalization: trim, collapse whitespace, case-fold, and retain punctuation and words.
- Preserve the rule that one batch moving the same normalized series to multiple destinations does not arbitrarily replace the remembered destination.
- Preserve the existing no-expiry behavior unless a separate product decision changes it.

### Provider cache database

- Keep `cache_meta` and `cache_entries` only.
- Keep category TTLs, indexes, 1 GiB payload cap, expiry cleanup, and LRU eviction. Use effective `PRAGMA auto_vacuum=INCREMENTAL` (value 2). Configure it before WAL on a fresh database. When an existing database reports another mode, request INCREMENTAL and run `VACUUM` once so SQLite applies the header change while preserving cache rows. This one-time rebuild may require temporary free disk space. Normal expiry and size cleanup can then reclaim database pages through the existing incremental-vacuum calls.
- Cache clear and cache schema reset must affect only disposable provider cache data.
- Do not create or query durable application-history tables from this database.

### Discovery and jobs databases

Keep their current schemas, indexes, transaction boundaries, retention, cleanup, and recovery behavior. Do not merge either database into the application database.

### Browser IndexedDB

Keep the existing database name, object store, and path-key behavior. A backend database ownership change does not justify changing browser page-name caching. Continue to treat path changes as explicit cache-key updates and ensure inspection replacement does not leave stale page-name state.

## 5. Fresh-install initialization

The rollout was tested as a clean install with a newly created /config volume. The project owner did not require old user data to be migrated or retained.

Required startup behavior:

1. Ensure `/config`, `/config/cache`, and `/config/jobs` exist.
2. Initialize the application database schema, including all three application-owned tables.
3. Initialize the provider cache schema with only cache-owned tables.
4. Initialize the discovery schema.
5. Initialize the jobs schema and preserve its current recovery sequence.
6. Fail startup clearly if a required database cannot be created or validated. Do not silently fall back to another path or store.
7. Repeated initialization against an already initialized fresh volume must be safe and must not reset user settings or durable history.

Schema DDL belongs in an explicit initialization path owned by each store. PR #373 adds `initialize_application_database()` for the application database and calls it from `AppSettingsStore` initialization. `connect_application_database()` applies the common application connection options without running DDL. The identification and Move history connection functions now open this initialized database without creating or altering tables. Cache, Discovery, and Jobs initialization lifecycles are not changed by PR #373.

There is no copy-forward migration from the previous `/config` volume in this rollout. Do not add migration code solely to preserve the old `comicvine_series` or `series_move_destinations` rows. Future upgrades that change an already deployed schema still need deliberate, versioned upgrade behavior and must not be conflated with this clean-install bootstrap.

## 6. Connection and transaction policy

Do not homogenize SQLite settings simply because the stores use the same library.

- Preserve per-store connection timeout and busy-timeout behavior.
- Preserve WAL where currently enabled and verify the effective journal mode for each store.
- Preserve `foreign_keys=ON` for jobs and discovery, where relational cascades are used.
- Preserve `synchronous=FULL` for jobs.
- Preserve the current provider-cache auto-vacuum behavior and cache size/eviction policy. `CacheStore` currently requests `INCREMENTAL` after its connection has enabled WAL, which leaves the effective auto-vacuum setting at `NONE` on a fresh database. Phase 3 does not change that pre-existing ordering.
- Preserve row factories, locks, connection lifetimes, transaction scopes, and explicit `BEGIN IMMEDIATE` operations.
- Do not introduce cross-database transactions. The target keeps writes within each owning database.
- `services/database.py` centralizes only the identical low-level defaults: `sqlite3.connect(path, timeout=30)`, `sqlite3.Row`, and `PRAGMA busy_timeout=30000`. Each store applies its own additional PRAGMAs after opening the connection. The helper does not choose paths, create directories, initialize schemas, manage locks, begin/commit transactions, or close connections. Store-specific settings and transaction ownership remain in the calling store.

## 7. Related application and frontend state

This document records data ownership, not a proposal to move all transient frontend state to SQLite.

- Unsaved metadata drafts remain frontend session state. They must not be written to persistent storage merely because the database architecture is being revised.
- Identify proposals and their selected field sets remain keyed per comic path in frontend state. Rename remaps the relevant key, Move removes the moved comic's pending proposal, and a new inspection replaces the proposal collection.
- The current path is not a stable comic identity across rename or Move. If a future requirement needs drafts or identity records to survive path changes or format conversion, define a stable comic identity separately and review the effect on jobs, cache keys, IndexedDB, and archive operations. Do not introduce a new identity table as part of this ownership correction without evidence and approval.
- Job item snapshots and file fingerprints remain in the jobs database. They represent a queued execution snapshot, not a general comic master record.
- Provider cache entries remain disposable and may be regenerated. Cache parent-key invalidation and fingerprint versioning must continue to prevent stale derived results.
- Browser page-name data remains a path-keyed optimization. It is not authoritative comic metadata.

## 8. Acceptance tests for implementation

PR #373 adds regression coverage for complete application schema bootstrap, idempotent initialization with settings/history preserved, ComicVine history ownership and cache-clear isolation, cache-only table ownership and schema-reset isolation, and Move destination lookup/normalization/conflict behavior. Application CI run #1789 passed all seven jobs. Phase 3 adds focused tests for the shared connection defaults and verifies that cache, Discovery, Jobs, and application databases retain their distinct effective PRAGMAs. PR #378 adds fresh-database and existing-WAL-database coverage for effective incremental auto-vacuum and cached-row preservation. Existing store lifecycle and transaction suites remain required.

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

1. **Complete:** Owner approved the ownership design and fresh-install assumption. No old-data migration is required.
2. **Complete in PR #373:** Add tests for target schema ownership, initialization, and history behavior before service changes.
3. **In progress in PR #373:** Centralize application table creation and move identification/Move history connections to the application database without DDL in ordinary connection functions.
4. **Covered by PR #373 tests:** Verify cache clearing and cache table ownership cannot affect application-owned history. Full CI verification is pending.
5. Keep Discovery and Jobs schemas, initialization, retention, and recovery unchanged in this PR; verify their existing regression suites continue to pass.
6. **Complete in PR #375:** Centralize only the identical SQLite connection defaults in `services/database.py`. Each store retains database-specific PRAGMAs, initialization, transactions, locks, and connection lifecycle. Effective PRAGMAs and existing store regression suites passed.
7. Update `ARCHITECTURE.md`, `ROADMAP.md`, `PROJECT_STATUS.md`, `DECISIONS.md`, and `CODE_REVIEW.md` in the same implementation PR.

## 10. Open questions

- Should the file currently named `settings.sqlite3` eventually be renamed to `application.sqlite3`? This design deliberately defers that cosmetic path change.
- Should ComicVine identification history ever become non-expiring? Current 365-day inactivity behavior is preserved.
- Should Move destination history ever have a retention policy? Current indefinite behavior is preserved.
- **Resolved by the Phase 3 decision, implementation in PR #375:** A small common helper is justified for the identical timeout, row factory, and busy timeout only. Database-specific configuration and transaction behavior remain owned by each store.
- Is a stable comic identity needed beyond current path-keyed drafts, job snapshots, and browser cache? No such identity is introduced by this proposal.
