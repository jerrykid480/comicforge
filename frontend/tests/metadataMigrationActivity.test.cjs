const test = require("node:test");
const assert = require("node:assert/strict");
const { summarizeAutomaticMigrations, legacyMetadataMigrationMessage } = require("../.test-build/metadataMigrationActivity.js");

test("summarizes one automatic legacy metadata migration", () => {
  assert.deepEqual(
    summarizeAutomaticMigrations([{
      path: "Comics/Series/Issue 01.cbz",
      ok: true,
      inspection: {
        repairs_applied: ["legacy_metadata"],
        repair_methods: [{ type: "legacy_metadata", method: "Streamed ZIP rebuild", priority: "Preferred" }],
      },
    }]),
    {
      count: 1,
      message: "Auto Migration completed for 1 comic(s) during inspection",
      detail: "Issue 01.cbz: legacy metadata migrated (Streamed ZIP rebuild (Preferred))",
    },
  );
});

test("summarizes duplicate normalization and multiple migrated comics", () => {
  const summary = summarizeAutomaticMigrations([
    {
      path: "A.cbz",
      ok: true,
      inspection: {
        repairs_applied: ["legacy_metadata", "duplicate_comicinfo"],
        repair_methods: [
          { type: "legacy_metadata", method: "Streamed ZIP rebuild", priority: "Preferred" },
          { type: "duplicate_comicinfo", method: "CBZ copy-and-patch", priority: "Preferred" },
        ],
      },
    },
    {
      path: "B.cbz",
      ok: true,
      inspection: {
        repairs_applied: ["duplicate_comicinfo"],
        repair_methods: [{ type: "duplicate_comicinfo", method: "CBZ copy-and-patch", priority: "Preferred" }],
      },
    },
  ]);
  assert.equal(summary.count, 2);
  assert.equal(summary.detail, "A.cbz: legacy metadata migrated (Streamed ZIP rebuild (Preferred)), duplicate ComicInfo entries normalized (CBZ copy-and-patch (Preferred))\nB.cbz: duplicate ComicInfo entries normalized (CBZ copy-and-patch (Preferred))");
});

test("ignores failed inspections and comics without automatic changes", () => {
  assert.equal(summarizeAutomaticMigrations([
    { path: "failed.cbz", ok: false, inspection: { repairs_applied: ["legacy_metadata"] } },
    { path: "unchanged.cbz", ok: true, inspection: { repairs_applied: [] } },
    { path: "no-result.cbz", ok: true },
  ]), null);
});


test("legacy migration notice names the source format and explains MetronInfo retention", () => {
  assert.equal(
    legacyMetadataMigrationMessage(["MetronInfo"]),
    "Embedded metadata from MetronInfo was moved into the current ComicInfo.xml standard. The metadata was preserved. The MetronInfo file was retained in the archive.",
  );
  assert.equal(
    legacyMetadataMigrationMessage(["CoMet", "ACBF"]),
    "Embedded metadata from CoMet and ACBF was moved into the current ComicInfo.xml standard. The metadata was preserved.",
  );
  assert.equal(
    legacyMetadataMigrationMessage(["ComicBookInfo", "MetronInfo", "CoMet"]),
    "Embedded metadata from ComicBookInfo, MetronInfo, and CoMet was moved into the current ComicInfo.xml standard. The metadata was preserved. The MetronInfo file was retained in the archive.",
  );
  assert.equal(
    legacyMetadataMigrationMessage(),
    "Embedded metadata was moved from its older storage container into the current ComicInfo.xml standard. The metadata was preserved.",
  );
});
