const test = require("node:test");
const assert = require("node:assert/strict");

const {
  selectSeriesCandidate,
  selectIssueCandidate,
  normalizeIssueNumber,
  filenamePublicationYear,
  selectSeriesFromCrossVolumeIssues,
} = require("../.test-build/identificationMatching.js");

function seriesCandidate(id, score, titleStatus = "exact", extraEvidence = []) {
  return {
    volume: { id },
    score,
    evidence: [{ code: "series_title", status: titleStatus }, ...extraEvidence],
  };
}

function issueCandidate(id, number, options = {}) {
  return {
    issue: {
      id,
      issue_number: number,
      cover_date: options.coverDate || "2025-01-01",
      volume: { id: options.volumeId || 100 },
    },
    cover_verification: options.coverStatus
      ? { status: options.coverStatus }
      : undefined,
    evidence: options.evidence || [],
  };
}

test("series selection accepts exact and close title evidence above threshold", () => {
  assert.equal(selectSeriesCandidate([seriesCandidate(1, 50)], {}).candidate.volume.id, 1);
  assert.equal(selectSeriesCandidate([seriesCandidate(2, 50, "close")], {}).candidate.volume.id, 2);
});

test("composite title evidence requires explicit allowComposite", () => {
  const candidate = seriesCandidate(3, 70, "composite");
  assert.equal(selectSeriesCandidate([candidate], {}).candidate, null);
  assert.equal(selectSeriesCandidate([candidate], {}, true).candidate.volume.id, 3);
});

test("series selection rejects publisher and start-year conflicts", () => {
  for (const code of ["publisher", "start_year"]) {
    const candidate = seriesCandidate(4, 90, "exact", [{ code, status: "conflict" }]);
    assert.equal(selectSeriesCandidate([candidate], {}).candidate, null);
  }
});

test("series selection enforces score threshold and 15-point ambiguity gap", () => {
  assert.equal(selectSeriesCandidate([seriesCandidate(5, 49)], {}).candidate, null);
  assert.equal(
    selectSeriesCandidate([seriesCandidate(6, 70), seriesCandidate(7, 55)], {}).candidate.volume.id,
    6,
  );
  assert.equal(
    selectSeriesCandidate([seriesCandidate(8, 70), seriesCandidate(9, 56)], {}).candidate,
    null,
  );
  assert.equal(
    selectSeriesCandidate([seriesCandidate(10, 70), seriesCandidate(11, 56.01)], {}).candidate,
    null,
  );
});

test("deep-search results remain restricted to filename candidate IDs", () => {
  const candidates = [seriesCandidate(12, 95), seriesCandidate(13, 80)];
  const result = selectSeriesCandidate(candidates, {
    deep_search_triggered: true,
    filename_candidate_ids: [13],
  });
  assert.equal(result.candidate.volume.id, 13);
});

test("verified saved volume is preferred when the saved-ID fast path was used", () => {
  const result = selectSeriesCandidate(
    [seriesCandidate(14, 10), seriesCandidate(15, 99)],
    {
      search_skipped_for_verified_saved_id: true,
      saved_id_verification: { verified: true },
      saved_issue_resolution: { volume: { id: 14 } },
    },
  );
  assert.equal(result.candidate.volume.id, 14);
  assert.equal(result.reason, "verified saved ComicVine ID and cover");
});

test("issue selection prefers one verified saved issue and rejects duplicate saved IDs", () => {
  const saved = issueCandidate(20, "1");
  assert.equal(selectIssueCandidate([saved, issueCandidate(21, "1")], "1", 20, false).issue.id, 20);
  assert.equal(
    selectIssueCandidate([saved, issueCandidate(20, "2")], "1", 20, false),
    null,
  );
});

test("issue selection normalizes zero-padded issue numbers", () => {
  const candidate = issueCandidate(22, "1");
  assert.equal(selectIssueCandidate([candidate], "001", null, false).issue.id, 22);
});

test("issue selection prefers a unique cover match and rejects competing cover matches", () => {
  const match = issueCandidate(23, "1", { coverStatus: "match" });
  const other = issueCandidate(24, "1", { coverStatus: "inconclusive" });
  assert.equal(selectIssueCandidate([match, other], "1", null, false).issue.id, 23);
  assert.equal(
    selectIssueCandidate([match, issueCandidate(25, "1", { coverStatus: "match" })], "1", null, false),
    null,
  );
});

test("issue selection rejects a cover mismatch when only one exact issue exists", () => {
  assert.equal(
    selectIssueCandidate(
      [issueCandidate(26, "1", { coverStatus: "mismatch" })],
      "1",
      null,
      false,
    ),
    null,
  );
});

test("collected-edition range evidence takes priority when uniquely supported", () => {
  const range = issueCandidate(27, "10", {
    evidence: [{ code: "contained_issue_range", status: "exact" }],
  });
  const exact = issueCandidate(28, "1", { coverStatus: "match" });
  assert.equal(selectIssueCandidate([exact, range], "1", null, true).issue.id, 27);
});

test("collected-edition count evidence can corroborate a cover match", () => {
  const count = issueCandidate(29, "10", {
    coverStatus: "match",
    evidence: [{ code: "contained_issue_count", status: "match" }],
  });
  assert.equal(selectIssueCandidate([count], "1", null, true).issue.id, 29);
});

test("issue-number normalization preserves suffixes and decimal issues", () => {
  assert.equal(normalizeIssueNumber("001"), "1");
  assert.equal(normalizeIssueNumber("001.50A"), "1.50a");
  assert.equal(normalizeIssueNumber("Special"), "special");
});

test("filename publication year distinguishes series year from issue cover year", () => {
  assert.equal(filenamePublicationYear("Batman 2026 Annual #001 (2027).cbz"), "2027");
  assert.equal(filenamePublicationYear("Amazing Spider-Man 001 (2022).cbz"), "2022");
  assert.equal(filenamePublicationYear("Batman-001.cbz"), null);
});

test("cross-volume issue selection prefers a unique cover match", () => {
  const volumes = [
    { volume: { id: 100, name: "Batman" } },
    { volume: { id: 200, name: "Batman (2025)" } },
  ];
  const issues = [
    issueCandidate(30, "1", { volumeId: "4050-100", coverStatus: "match", coverDate: "2025-01-01" }),
    issueCandidate(31, "1", { volumeId: "4050-200", coverStatus: "inconclusive", coverDate: "2025-01-01" }),
  ];
  const result = selectSeriesFromCrossVolumeIssues(volumes, issues, "1", "2025");
  assert.equal(result.volume.id, 100);
});

test("cross-volume issue selection remains ambiguous without unique cover or year evidence", () => {
  const volumes = [
    { volume: { id: 100, name: "Batman" } },
    { volume: { id: 200, name: "Batman (2025)" } },
  ];
  const issues = [
    issueCandidate(32, "1", { volumeId: "4050-100", coverStatus: "inconclusive", coverDate: "2025-01-01" }),
    issueCandidate(33, "1", { volumeId: "4050-200", coverStatus: "inconclusive", coverDate: "2025-01-01" }),
  ];
  assert.equal(selectSeriesFromCrossVolumeIssues(volumes, issues, "1", "2025"), null);
});

const fs = require("node:fs");
const path = require("node:path");
const sharedFixtures = JSON.parse(
  fs.readFileSync(
    path.join(__dirname, "../../tests/fixtures/identification_matching.json"),
    "utf8",
  ),
);

for (const fixture of sharedFixtures.series) {
  test(`shared series fixture: ${fixture.name}`, () => {
    const result = selectSeriesCandidate(
      fixture.candidates,
      fixture.payload,
      fixture.allowComposite,
    );
    assert.equal(result.candidate?.volume?.id ?? null, fixture.expectedVolumeId);
    assert.equal(result.reason, fixture.expectedReason);
  });
}

for (const fixture of sharedFixtures.issues) {
  test(`shared issue fixture: ${fixture.name}`, () => {
    const result = selectIssueCandidate(
      fixture.candidates,
      fixture.requestedNumber,
      fixture.preferredSavedIssueId,
      fixture.collectedRangeHint,
    );
    assert.equal(result?.issue?.id ?? null, fixture.expectedIssueId);
  });
}

for (const fixture of sharedFixtures.normalizedIssueNumbers) {
  test(`shared issue-number normalization: ${fixture.input}`, () => {
    assert.equal(normalizeIssueNumber(fixture.input), fixture.expected);
  });
}

for (const fixture of sharedFixtures.publicationYears) {
  test(`shared publication-year parsing: ${fixture.input}`, () => {
    assert.equal(filenamePublicationYear(fixture.input), fixture.expected);
  });
}

for (const fixture of sharedFixtures.crossVolume) {
  test(`shared cross-volume fixture: ${fixture.name}`, () => {
    const result = selectSeriesFromCrossVolumeIssues(
      fixture.possibleVolumes,
      fixture.issueCandidates,
      fixture.requestedIssueNumber,
      fixture.issueYear,
    );
    assert.equal(result?.volume?.id ?? null, fixture.expectedVolumeId);
  });
}
