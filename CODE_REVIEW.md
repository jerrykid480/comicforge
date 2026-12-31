# ComicForge Code Review and Engineering Follow-ups

**Reviewed baseline:** `main` at `5ce23209d3f61cf75ea2d25a005eb9ede667fbcc` (2026-12-31).
**Verification:** Application CI [#53043439689](https://github.com/jerrykid480/comicforge/actions/runs/53043439689) passed all jobs on that baseline.

This document contains current review findings, active follow-ups, and optional engineering research. Historical PR-by-PR debugging diaries and closed findings are intentionally not duplicated here. Their details remain available in Git history and PR discussions.

## Current optional research findings

None of the following is a confirmed production defect. Each requires measurement or additional real-world coverage before implementation is proposed.

### 1. Cover transformation memory and deferred work

The cover hash path now hashes each transformed view as it is created and releases that image before creating the next transformation. Identification computes and compares the original local front-cover hash first. Only when the existing strong-primary threshold is not met does it generate the remaining local transformations. The expanded pass still evaluates the complete local/provider variant set and retains the existing confidence thresholds and ranking rules.

The local fingerprint cache distinguishes original-only entries from complete variant sets. A strong primary match can therefore reuse its original hash without paying for unused transformations. Weak comparisons expand the variants and replace the partial cache entry with the complete set. Archive fingerprints are checked around deferred expansion so a stale original hash is not combined with transformations from a changed archive.

**Remaining evidence:** Measure peak resident memory and elapsed time with representative real covers, including concurrent identification. The implementation reduces retained transformed-image memory by construction, but production-scale memory and wall-clock improvements have not yet been measured.

### 2. Provider-cache SQLite work

Cache hits update LRU timestamps, and inserts can trigger cleanup work that checks expiry and total payload size. This preserves current TTL, LRU, and size-bound behavior, but may add write and scan overhead at scale. No production bottleneck has been measured.

**Next evidence:** Benchmark hits, inserts, cleanup, and concurrent access across representative entry counts and payload sizes. Do not weaken eviction or expiry semantics without explicit approval.

### 3. Real CBR conversion coverage

The existing genuine RAR5 fixture does not fully exercise image extraction, ComicInfo parsing, and conversion. Mocked conversion tests do not establish compatibility with real RAR3/RAR4 archives or the external conversion tools.

**Next evidence:** Add small, distributable real RAR3, RAR4, and RAR5 fixtures with image pages and ComicInfo metadata. Exercise the actual `bsdtar` fast path and 7-Zip fallback, including Unicode names, natural ordering, and content preservation. Run in the supported container environment.

### 4. CBR conversion performance

The successful `bsdtar` path previously ran a full ZIP CRC scan and CBZ inspection inside its fallback-protected block, then repeated both operations after the block. The revised flow performs the complete validation once per attempt. The same single-pass validation is applied to the 7-Zip fallback, and regression tests count both calls on each path. This removes one redundant full read of every converted archive on the preferred path without weakening CRC, metadata, page-order, or page-count checks.

**Next evidence:** Benchmark representative real archives and report environment, elapsed time, peak memory, and output validation. The expected reduction in archive I/O is established by the code path and call-count tests, but wall-clock improvement has not yet been measured. Avoid performance claims based on mocks or synthetic timing alone.

## Completed implementation

### Backend dependency reproducibility, PR #571

The backend now uses a universal `backend/uv.lock`, declares Python 3.15 as the minimum supported version to match the existing Docker and CI runtime, and uses pinned uv 0.10.0 locked syncs for production and development. The duplicate `backend/requirements.txt` was removed. PR CI and post-merge Application CI, including backend tests, full-stack integration, repository integrity, Docker build, and Docker smoke test, passed.

## Closed findings

The following original review findings were addressed by subsequent implementation and must not be treated as open work:

- Runtime/CI matrix alignment: CI now uses the application Docker runtimes, Python 3.15 and Node 26.
- Perceptual-hash repeated cosine work: basis precomputation was implemented and regression-tested.
- Full-stack browser coverage: CI includes a real application/browser integration workflow in addition to mocked Playwright tests.
- Shared identification, archive lifecycle, operation limits, persistent storage ownership, and metadata record/save consistency: implemented in merged follow-up PRs and documented in [ARCHITECTURE.md](ARCHITECTURE.md).

## Review boundaries

- Do not implement optional findings without owner approval.
- Do not combine unrelated research items into a code change.
- Trace the full workflow and inspect actual CI logs before proposing a fix.
- Preserve existing archive safety, metadata, cache, and identification contracts.
- Every implementation PR must include focused regression coverage and relevant documentation updates.
- Record measured results and unresolved uncertainty. Do not present risks as observed failures.
