# ComicForge Menu Designer

This directory contains a development-only reference package for designing and maintaining ComicForge navigation through an interactive ChatGPT interface.

**This is not part of the ComicForge application.** Nothing in this directory is imported by the frontend or backend, served by the application, or required by Docker. It exists to make menu design repeatable across development conversations and to keep the approved menu model version-controlled.

## Files

- [DESIGN_SPEC.md](./DESIGN_SPEC.md): The contract for recreating the interactive designer consistently.
- [menu-config.json](./menu-config.json): The navigation baseline derived from the current production implementation, plus proposed adaptive-layout settings. It distinguishes current behavior from proposed behavior.
- [ACTION_CATALOG.md](./ACTION_CATALOG.md): Existing navigation actions, behavior, and availability conditions verified against the current source.
- [DECISIONS.md](./DECISIONS.md): Approved design principles, current implementation facts, and unresolved implementation work.

## Recreating the designer in a new ChatGPT conversation

1. Read this README and all files in this directory.
2. Inspect the current GitHub `main` branch, open PRs, relevant source files, and project records before proposing implementation changes.
3. Treat `menu-config.json` as the version-controlled baseline, not as proof that the proposed adaptive navigation has already been implemented.
4. Recreate the interface and controls described in [DESIGN_SPEC.md](./DESIGN_SPEC.md), loading the latest committed configuration.
5. Preserve stable IDs and existing action identifiers. Do not invent application behaviors.
6. Keep designer edits separate from production implementation. A visual edit is a proposal until the user approves it.
7. When a menu design is approved, update this directory and the relevant project records in the same PR as any production implementation.

## CI and build isolation

The repository's current `.github/workflows/ci.yml` classifies `mockups/*` as documentation-only. Changes confined to this directory still run repository-integrity and change-detection checks, but do not trigger application test/build jobs, Compose validation, or Docker image builds.

Keep all designer assets and documentation inside `mockups/menu-designer/`. Do not import these files from `frontend/`, `backend/`, Docker configuration, or application runtime code. If the CI classifier changes, verify its behavior before relying on this isolation.

## Status

The package documents the current navigation and the proposed shared adaptive-menu model. It does not itself change ComicForge navigation. The designer is intended to be rendered interactively in ChatGPT, not shipped as a web application.
