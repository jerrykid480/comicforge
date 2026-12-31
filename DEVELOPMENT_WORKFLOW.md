# ComicForge Development Workflow

This document records the working procedure for changes to `jerrykid480/comicforge`.

## Before starting work

1. Fetch the latest `main` SHA. Never branch from a stale local or remembered commit.
2. Check open pull requests, recent commits, and relevant workflow runs.
3. Review [PROJECT_STATUS.md](PROJECT_STATUS.md), [ROADMAP.md](ROADMAP.md), and [DECISIONS.md](DECISIONS.md), then verify important claims against the current code and GitHub.
4. Read [ARCHITECTURE.md](ARCHITECTURE.md) for the relevant system area and [CODE_REVIEW.md](CODE_REVIEW.md) for known findings that may affect the task. Findings are not automatically approved work.
5. Confirm the requested scope and check for previously rejected suggestions.
6. Identify dependent work and ensure its prerequisites have already merged.

## Branches and pull requests

- Make changes on a dedicated branch based on the current `main`.
- Keep each PR focused on the approved scope.
- Update relevant project documentation in the same PR as code changes.
- Inspect the complete PR diff, including deletions and generated files, before considering it ready.
- Do not merge a PR created by someone else unless the project owner explicitly authorizes it.

## Backend dependency updates

- The backend supports Python 3.15 and newer. `backend/pyproject.toml` is the sole dependency declaration, and `backend/uv.lock` is the committed universal resolution.
- Docker and CI pin uv 0.10.0 and install with locked synchronization. Production omits the `dev` extra; CI includes it.
- To update dependencies, edit `backend/pyproject.toml`, run `uv lock --project backend`, review the lockfile diff, and verify with `uv lock --check --project backend`. Commit the project metadata and lock together.
- Do not hand-edit `uv.lock`, install backend dependencies from an independently maintained requirements file, or change the Python minimum without owner approval.

## CI and repository integrity

The workflow definition in `.github/workflows/ci.yml` is the source of truth for CI jobs and dependencies. Application CI currently includes repository integrity, change detection, branding and Compose validation, backend tests, frontend identification/unit/browser tests and build, full-stack integration, and conditional Docker build/smoke/publish work. The exact jobs vary by event and changed-file classification.

Documentation-only changes skip application test matrices and Docker image builds by design, while repository integrity, change detection, branding, Compose validation, and required aggregate gate jobs still run. Application changes run the relevant tests and Docker validation.

Required status-check names and branch-protection rules can change. Verify the active repository ruleset and actual PR check suite rather than relying on a static list in this document. Before merging, inspect the complete diff, review comments, prerequisites, conflicts, and repository-integrity result.

## Merge authorization

The project owner has authorized ChatGPT to merge pull requests that ChatGPT creates, but only when every condition below is verified:

- All required CI checks have completed successfully.
- The PR has no merge conflicts.
- The changes match the approved scope.
- Repository integrity checks pass.
- There are no unexpected deletions or unrelated changes.
- There are no unresolved review comments or known blockers.
- Required prerequisite PRs have already merged.

If any condition is uncertain or fails, do not merge. Explain the issue and wait for direction.

Never merge a PR created by someone else without explicit authorization.

## After merging

1. Verify the PR reports merged and record the merge commit SHA.
2. Verify the merge commit is on `main`.
3. Verify the post-merge workflow result and individual jobs.
4. Check repository integrity and confirm expected files remain present.
5. Update [PROJECT_STATUS.md](PROJECT_STATUS.md), [ROADMAP.md](ROADMAP.md), and [CHANGELOG.md](CHANGELOG.md) as appropriate.
6. Do not begin dependent work until the merged state of `main` is verified.

## Releases and Docker publishing

Follow the current workflow configuration rather than assumptions from old notes. At the baseline, push runs on `main` publish the `develop` image tag, while manually dispatched runs use the `latest` tag. Verify the actual workflow run before reporting that an image was published.

`DOCKERHUB_DESCRIPTION.md` is the dedicated source for the Docker Hub repository description. The publishing workflow must read this file, not `README.md`, so routine GitHub README edits do not change the Docker Hub description. Update the Docker Hub description file deliberately when its published wording should change.

## Code review rule

Review the changed code and its tests, plus the adjacent service/API/UI boundaries that can be affected. Check relevant known findings in `CODE_REVIEW.md`. Do not silently fix findings outside the approved PR scope. When a finding is fixed, update its status and link the fixing PR after it has merged and passed verification.

## Documentation rule

Documentation is part of the deliverable. Any code PR that changes behavior, product scope, technical decisions, roadmap status, or release-visible functionality must update the relevant project record in that same PR.
