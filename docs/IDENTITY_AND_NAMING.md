# Application identity and naming rules

This document is the source of truth for naming boundaries. Read it before adding identifiers, persistent data, configuration, or product-facing text.

## Permanent technical identity

- Stable application ID: `archive-manager`.
- Canonical persistent data directory: `archive-manager`.
- Canonical Python namespace: `archive_manager`.
- These technical identifiers must never be derived from the product display name or GitHub repository name.
- Do not make the stable application ID configurable.
- Do not add compatibility aliases for retired development-only names or storage paths.

## Changeable product identity

- Initial product display name: `ComicForge`.
- Product display names are configured only in the root-level `branding.json` file.
- The backend loads and validates that file through `backend/archive_manager/product_identity.py`.
- Frontend branding must come from `/api/status`, not from duplicated product-name literals.
- New ComicInfo provenance uses the current product display name.
- Historical provenance records remain readable. In particular, ComicSmith, InkTag, and ComicTagger records must continue to be recognized. Never rewrite historical Notes merely because the product name changes.

## Deployment and repository identity

- Docker service/container/image names and environment variables are deployment concerns, not product identity.
- Runtime configuration uses the `ARCHIVE_MANAGER_` prefix.
- Build version metadata uses `APP_BUILD_VERSION`.
- The GitHub repository name is independent and is intentionally unchanged by this migration.
- Provider-specific settings such as `COMIC_VINE_API_KEY` retain the provider's name.

## Persistent storage

All persistent paths must be obtained through `StoragePaths` in `backend/archive_manager/services/storage_paths.py`. Do not derive settings, cache, history, or future database paths inside individual services.

The canonical data root is selected by `ARCHIVE_MANAGER_DATA_DIR`, otherwise `/config/archive-manager` in the container, otherwise `~/.local/share/archive-manager`. Settings and SQLite storage are children of that root.

## Contributor checklist

Before adding a new feature:

1. Use the central product identity for user-visible product branding.
2. Use the stable application ID for technical identity.
3. Use `StoragePaths` for every persistent file.
4. Use `ARCHIVE_MANAGER_` for application deployment settings and `APP_BUILD_VERSION` for build metadata.
5. Do not create product-named modules, environment variables, database files, package identifiers, or storage directories.
6. Keep historical format/provider/provenance names only where they describe actual external formats or historical data.
