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

## CI and repository integrity

The current CI workflow is `.github/workflows/ci.yml`. At the baseline it includes these jobs:

1. Repository integrity
2. Validate branding configuration
3. Backend tests
4. Frontend identification tests and build
5. Validate Compose configuration
6. Generate Unraid template
7. Build Docker image and publish when eligible

The repository-integrity job checks required paths, a minimum tracked-file count, and an unusually large PR deletion threshold. The Docker job depends on the integrity, branding, backend, frontend, and Compose jobs.

**Important:** The active `Protect Main` ruleset currently has an empty required status-check list. CI workflows run, but GitHub does not enforce their completion as a merge prerequisite. Repository Auto-merge is enabled, so do not enable GitHub native Auto-merge on an individual PR and assume it will wait for CI. Verify the actual PR checks manually and use the owner-authorized merge procedure below.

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

## Code review rule

Review the changed code and its tests, plus the adjacent service/API/UI boundaries that can be affected. Check relevant known findings in `CODE_REVIEW.md`. Do not silently fix findings outside the approved PR scope. When a finding is fixed, update its status and link the fixing PR after it has merged and passed verification.

## Documentation rule

Documentation is part of the deliverable. Any code PR that changes behavior, product scope, technical decisions, roadmap status, or release-visible functionality must update the relevant project record in that same PR.
