# ComicForge Engineering Standards

These instructions apply to all changes in this repository. Follow them before implementation, during review, and before reporting completion.

## Before changing code

1. **Establish the current state.** Read the relevant project records, inspect the current `main` branch and open pull requests, review recent changes, and confirm prerequisites are merged. Do not begin dependent work against an outdated base.
2. **Understand the existing implementation.** Trace the affected workflow through the relevant frontend, backend, APIs, persistence, and archive operations. Inspect existing tests and documentation.
3. **Find the actual cause.** Reproduce the issue or identify the precise failure mechanism where practical. Do not apply a workaround before understanding the underlying problem.
4. **Review established direction.** Check `DECISIONS.md`, including explicitly rejected proposals. Preserve accepted behavior unless the project owner approves a change.
5. **Compare reasonable approaches.** Evaluate correctness, reliability, performance, unnecessary disk and network I/O, memory use, scalability, compatibility, implementation complexity, and long-term maintainability.
6. **Choose the simplest robust solution.** Keep changes within approved scope. Avoid speculative refactors, unnecessary abstractions, redundant processing or validation, and complexity without a demonstrated benefit. Do not sacrifice correctness for implementation speed.

## Implementation and regression protection

- Add focused regression tests for the identified failure or changed behavior.
- Preserve existing behavior outside the approved scope.
- Consider edge cases, failure handling, partial operations, and compatibility with existing data and workflows.
- Do not present performance, memory, or compatibility improvements as facts unless they have been measured or otherwise verified. Explain remaining uncertainty.

## Pull request and documentation requirements

- Review the complete diff for unintended changes, unexpected deletions, unrelated edits, edge cases, error handling, and regressions.
- Update relevant project records in the same PR. This includes `DECISIONS.md`, `PROJECT_STATUS.md`, `ROADMAP.md`, and `CODE_REVIEW.md` when their contents are affected. Keep accepted decisions, rejected proposals, phase/status information, and outstanding work accurate.
- Describe the root cause, chosen approach, alternatives considered where material, tests, and known limitations in the PR.
- Do not merge a PR created by someone else without explicit project-owner authorization.
- A PR created by the assistant may be merged only when all required CI checks pass, there are no merge conflicts, scope matches approval, repository integrity passes, no unexpected deletions or unrelated changes exist, no unresolved review comments or known blockers remain, and all prerequisites are merged.
- If any merge condition is uncertain or fails, do not merge. Explain the blocker and wait for direction.

## Completion verification

Before reporting a task complete:

1. Run the relevant focused tests and inspect the actual PR checks.
2. Verify repository integrity and inspect the final diff.
3. Confirm project records accurately describe the resulting implementation.
4. After an authorized merge, verify the merge commit, repository integrity, and relevant post-merge workflows.
5. Report what was verified and identify anything that remains unverified.

Passing CI is necessary, but it is not proof that the implementation is the best design. CI validates only the checks that are defined. Do not rush a decision or claim completion when the implementation, documentation, or verification is uncertain.
