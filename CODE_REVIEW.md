# ComicForge Code Review Report

**Review baseline:** \`main\` commit \`7cebd37ebd7c82f2ac9c49d507a00398a2db483d\`  
**Reviewed:** 2026-12-24 (America/Phoenix)  
**Review type:** Static code and architecture review, with current CI results verified  
**Code changes made during this review:** None

This report records findings and risks. It is not an approved implementation backlog. Do not make behavior changes from this list without confirming scope with the project owner.

## 1. Executive summary

The application has meaningful safeguards: mapped-path confinement, archive entry validation, bounded ComicInfo and cover reads, XML schema validation, staged archive writes, a serialized write lock, durable Auto Run jobs, restart recovery, retry baselines, provider request limits, and a broad backend test suite.

The most important findings are:
1. Legacy metadata migration can read very large archive members completely into memory while rebuilding a CBZ.
2. Accepting the generated Notes proposal during manual identification can replace existing user Notes.
3. The rename API caps a request at 100 paths, but the UI can submit a larger selection.
4. Auto Run polling repeatedly returns all job items and can return an unbounded batch of events.
5. CBZ inspection can automatically rewrite archives through legacy migration or duplicate ComicInfo repair.
6. GitHub's main ruleset currently requires no CI status checks, so native GitHub Auto-merge is not a safe substitute for the project's manual verification policy.

## 2. Findings

### CR-001: Legacy metadata migration reads archive members fully into memory

**Severity:** High resource-exhaustion risk  
**Area:** \`backend/archive_manager/services/legacy_metadata.py:529-537\`

When a CBZ contains recognized legacy metadata, \`migrate_cbz_legacy_metadata\` rebuilds the archive. For every retained member other than the replacement ComicInfo file, it calls \`original.read(info)\` and passes the resulting complete byte string to \`output.writestr\`.

The shared archive limits allow a member up to 2 GiB and total uncompressed content up to 20 GiB. A large page or other member can therefore require a very large allocation during an operation that is triggered automatically by inspection. This can cause memory pressure or an out-of-memory container restart.

**Suggested correction:** Stream each retained member from \`original.open(info)\` into \`output.open(copy.copy(info), "w")\` in bounded chunks, preserving the original ZIP metadata and validating the completed staged archive. Add a regression test that demonstrates bounded streaming for a large member.

**Status:** Open finding. No code change made.

### CR-002: Manual identification can overwrite existing Notes

**Severity:** Medium, conditional metadata loss  
**Area:** \`frontend/src/App.tsx:972-988\`, \`frontend/src/MetadataEditor.tsx:193-215\`

When manual identification prepares the proposed metadata, both the normal metadata-enrichment path and its fallback assign a newly generated ComicForge provenance string directly to \`metadata.notes\`. If the user accepts the Notes proposal, \`MetadataEditor.toggleProposal\` copies that proposed string into the draft. Existing user-authored Notes are not merged into it.

The frontend already contains a \`replaceGeneratedProductNotes\` helper in \`shared/productProvenance.ts\`, but the manual identification path does not use it. The backend Auto Run path has a separate \`_replace_generated_notes\` helper that preserves unrelated Notes text.

**Suggested correction:** Build the new provenance record, then use the existing replacement/append behavior against the current Notes value. Cover both successful enrichment and fallback cases with tests that include pre-existing user Notes and an older generated ComicForge record.

**Status:** Open finding. No code change made.

### CR-003: Rename UI does not enforce the backend's 100-file limit

**Severity:** Medium usability defect  
**Area:** \`backend/archive_manager/api/files.py:48-52\`, \`frontend/src/App.tsx:1301-1309\`

The rename request model accepts between 1 and 100 paths. The frontend sends the entire current bulk selection to the preview endpoint and does not disable or split a selection larger than 100. The file picker and inspection flow can produce selections larger than that limit.

Selecting more than 100 comics and choosing Rename therefore produces a validation failure instead of a useful preflight message.

**Suggested correction:** Either enforce and clearly display the 100-file limit in the UI, or design a safe multi-batch rename flow that still detects destination collisions across the entire selection. Do not blindly split the existing transaction into batches because cross-batch name collisions and rollback semantics need to be preserved.

**Status:** Open finding. No code change made.

### CR-004: Auto Run polling scales with the entire job size

**Severity:** Medium scalability concern  
**Area:** \`frontend/src/AutoRunModal.tsx:139-191\`, \`backend/archive_manager/api/jobs.py:125-141\`, \`backend/archive_manager/services/job_store.py:413-435,437-480\`

The Auto Run UI polls every 1.5 seconds. Each job request returns the complete item list, and the event endpoint returns every event after the supplied event ID without a response limit. Jobs can contain up to 10,000 items.

The store's 2,000-event cap is applied by periodic cleanup, not while events are appended. Cleanup runs at startup and every 24 hours. A long active run can therefore temporarily accumulate substantially more than 2,000 events, and a reconnecting client can request a large event batch.

**Suggested correction:** Consider incremental item updates or pagination, bounded event batches with a next-event cursor, and enforcing the event cap during writes or at a more frequent maintenance point. Add a load test for a large job.

**Status:** Open finding. No code change made.

### CR-005: CBZ inspection can modify the archive without a separate confirmation

**Severity:** Product behavior and data-transparency concern  
**Area:** \`backend/archive_manager/api/files.py:160-190\`, \`services/legacy_metadata.py\`, \`services/cbz_writer.py\`

Mapped CBZ inspection automatically attempts legacy metadata migration. If multiple ComicInfo entries are found, it automatically repairs them by retaining the newest entry and removing the others.

Migration can normalize ComicInfo, remove recognized legacy members and the ComicBookInfo ZIP comment, and retain MetronInfo. Duplicate repair normalizes the chosen entry to root-level \`ComicInfo.xml\`.

These operations are atomic/validated, but they are still writes initiated by an inspection request. There is no separate confirmation step in the inspection workflow.

**Why it matters:** A user may reasonably interpret opening or inspecting a comic as read-only. The exact migration and duplicate-repair behavior should remain visible in project documentation and should be confirmed as an intentional product behavior before anyone changes it.

**Status:** Existing behavior documented. No code change made.

### CR-006: Main ruleset does not require CI checks

**Severity:** High process risk  
**Area:** GitHub ruleset \`Protect Main\`, ID \`30473577\`

The active ruleset requires pull requests and prevents non-fast-forward updates, but its \`required_status_checks\` list is empty. It also requires zero approvals. CI workflows run on PRs, but the ruleset does not require those checks to pass before GitHub permits a merge.

Repository Auto-merge is enabled. If GitHub native Auto-merge is enabled on a PR while no status checks are required, it may not wait for the Application CI workflow to finish.

**Required working practice:** Do not rely on native GitHub Auto-merge to enforce the project's CI gate. Continue to inspect every actual check, diff, review comment, prerequisite, and repository-integrity result before merging. ChatGPT's authorization applies only to PRs ChatGPT creates and only after all owner-defined merge conditions pass.

**Status:** Configuration left unchanged. No settings change made.

### CR-007: Auto Run file fingerprint is size plus modification time only

**Severity:** Low residual data-integrity risk  
**Area:** \`backend/archive_manager/api/jobs.py:53-71\`, \`services/auto_run_processor.py:126-160,260-270\`

The queued and processing fingerprints use file size and \`st_mtime_ns\`. This catches ordinary edits and replacements, but it is not a content hash. An external tool that replaces or modifies a file while preserving both values could evade the stale-file check. The in-process archive write lock coordinates ComicForge operations but cannot prevent external applications from changing the library.

**Suggested correction:** Consider including device/inode and change time where reliable, or a content fingerprint where the additional I/O cost is acceptable. Keep the cost of hashing large archives in mind.

**Status:** Open hardening consideration. No code change made.

## 3. Confirmed design constraints and accepted risks

- The current single-user LAN deployment intentionally has no mandatory login. Anyone who can reach the application port can invoke archive write, delete, and rename endpoints. This is an owner-approved deployment decision, not an accidental omission. Keep the port on a trusted network or apply network-level controls.
- CBZ and CBR are the supported archive formats. CBR writes convert to CBZ.
- Unknown ComicInfo XML preservation was explicitly rejected. Do not reintroduce it.
- Auto Run is sequential and durable. Closing the browser does not cancel it. There is no user-facing cancel endpoint.
- Bulk Edit is sequential frontend orchestration, not a durable job and not an all-or-nothing transaction.
- The Auto Run screen is for the current run. History belongs in the Activity Center.
- Finished Auto Run jobs are retained for 30 days, capped at 20. Per-job events are capped at 2,000 when cleanup runs.
- The cache clear controls delete cache-entry rows, not confirmed series history, jobs, settings, discovery snapshots, or browser-local IndexedDB data.

## 4. Test coverage assessment

### Backend

The backend suite covers archive inspection and safety, CBZ writing/repair, metadata XML/schema behavior, legacy metadata parsing/migration, ComicVine request safety and pagination, candidate ranking, saved-ID verification, cover hashing/matching, mapped-file APIs, job persistence/recovery/retry, cache behavior, settings, storage paths, and real archive fixtures.

Notable gaps identified during this review:
- No test demonstrates bounded-memory streaming during legacy migration.
- The legacy migration tests exercise the service directly; mapped-file inspection's automatic migration/repair side effect has no dedicated end-to-end API test.
- No load test covers large Auto Run job polling/event responses.

### Frontend

The current frontend Node test suites cover identification-matching parity and product-provenance normalization. The build runs TypeScript compilation and Vite production build.

There are no React component interaction tests or browser end-to-end tests in the current frontend test directory. In particular, the Notes proposal overwrite and rename-over-100 selection behavior are not covered by UI tests.

### CI verification at audit time

- PR #252 completed all seven CI jobs successfully.
- The post-merge Application CI run [#51717043899](https://github.com/jerrykid480/comicforge/actions/runs/51717043899) completed successfully.
- The post-merge Docker job published the \`develop\` image. The Docker runtime smoke-test step is PR-only and was skipped on the push event by design.
- The PR workflow's Docker smoke test ran on the PR event.

## 5. Review boundaries

This is a source review of the application at the stated commit, combined with verification of GitHub workflow and ruleset state. CI tests/builds were run by GitHub Actions and verified. This review did not perform independent production load testing, fuzzing, penetration testing, or a manual browser session against a running container.

No application behavior was changed as part of this audit. Findings must be discussed and approved before being turned into code changes or roadmap items.

## 6. How to maintain this report

- Record the finding ID, affected files/lines, impact, and verification when a finding is fixed.
- Link the fixing PR and add a regression test where practical.
- Mark a finding resolved only after the PR is merged and the relevant post-merge checks pass.
- Do not remove rejected proposals from [DECISIONS.md](DECISIONS.md).
- Keep unapproved findings out of [ROADMAP.md](ROADMAP.md) until the project owner chooses to schedule them.
