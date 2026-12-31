# ComicForge Code Review and Engineering Follow-ups

**Reviewed baseline:** `main` at `bac26d7177ce276ae19f222e6e1297606ee8a04e` (2026-12-31).
**Verification:** Application CI runs [#52949322275](https://github.com/jerrykid480/comicforge/actions/runs/52949322275) and [#52947607084](https://github.com/jerrykid480/comicforge/actions/runs/52947607084) passed all jobs.

This document contains current review findings and optional research only. Historical PR-by-PR debugging diaries and closed findings are intentionally not duplicated here. Their details remain available in Git history and PR discussions.

## Current optional research findings

None of the following is a confirmed production defect. Each requires measurement or additional real-world coverage before implementation is proposed.

### 1. Cover transformation peak memory

The cover hash path can retain multiple full-resolution transformed images before reducing them to hash dimensions. This is a code-level peak-memory risk, not a demonstrated production out-of-memory failure.

**Next evidence:** Measure peak resident memory for typical and near-limit covers, including concurrent identification. If material, compare sequential transform-and-hash processing while proving bit-for-bit hash compatibility.

### 2. Provider-cache SQLite work

Cache hits update LRU timestamps, and inserts can trigger cleanup work that checks expiry and total payload size. This preserves current TTL, LRU, and size-bound behavior, but may add write and scan overhead at scale. No production bottleneck has been measured.

**Next evidence:** Benchmark hits, inserts, cleanup, and concurrent access across representative entry counts and payload sizes. Do not weaken eviction or expiry semantics without explicit approval.

### 3. Real CBR conversion coverage

The existing genuine RAR5 fixture does not fully exercise image extraction, ComicInfo parsing, and conversion. Mocked conversion tests do not establish compatibility with real RAR3/RAR4 archives or the external conversion tools.

**Next evidence:** Add small, distributable real RAR3, RAR4, and RAR5 fixtures with image pages and ComicInfo metadata. Exercise the actual `bsdtar` fast path and 7-Zip fallback, including Unicode names, natural ordering, and content preservation. Run in the supported container environment.

### 4. CBR conversion performance

There is not yet a representative benchmark covering archive sizes, page counts, and both conversion paths.

**Next evidence:** Benchmark representative archives and report environment, elapsed time, peak memory, and output validation. Avoid performance claims based on mocks or synthetic timing alone.

### 5. Backend dependency reproducibility

The frontend uses a committed npm lockfile. Backend dependencies are declared through compatible version ranges rather than a committed fully resolved lock.

**Next evidence:** Evaluate a reproducible backend lock workflow, including platform-specific dependencies, container builds, security updates, and maintenance burden. Do not add a lockfile without validating the deployment path.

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
