const test = require("node:test");
const assert = require("node:assert/strict");
const { summarizeAutomaticMigrations } = require("../.test-build/metadataMigrationActivity.js");

test("summarizes one automatic legacy metadata migration", () => {
  assert.deepEqual(
    summarizeAutomaticMigrations([{
      path: "Comics/Series/Issue 01.cbz",
      ok: true,
      inspection: {
        repairs_applied: ["legacy_metadata"],
        repair_methods: [{ type: "legacy_metadata", method: "Streamed ZIP rebuild (Standard migration path)" }],
      },
    }]),
    {
      count: 1,
      message: "Auto Migration completed for 1 comic(s) during inspection",
      detail: "Issue 01.cbz: legacy metadata migrated (Streamed ZIP rebuild (Standard migration path))",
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
          { type: "legacy_metadata", method: "Streamed ZIP rebuild (Standard migration path)" },
          { type: "duplicate_comicinfo", method: "CBZ copy-and-patch (Preferred, optimized)" },
        ],
      },
    },
    {
      path: "B.cbz",
      ok: true,
      inspection: {
        repairs_applied: ["duplicate_comicinfo"],
        repair_methods: [{ type: "duplicate_comicinfo", method: "CBZ copy-and-patch (Preferred, optimized)" }],
      },
    },
  ]);
  assert.equal(summary.count, 2);
  assert.equal(summary.detail, "A.cbz: legacy metadata migrated (Streamed ZIP rebuild (Standard migration path)), duplicate ComicInfo entries normalized (CBZ copy-and-patch (Preferred, optimized))\nB.cbz: duplicate ComicInfo entries normalized (CBZ copy-and-patch (Preferred, optimized))");
});

test("ignores failed inspections and comics without automatic changes", () => {
  assert.equal(summarizeAutomaticMigrations([
    { path: "failed.cbz", ok: false, inspection: { repairs_applied: ["legacy_metadata"] } },
    { path: "unchanged.cbz", ok: true, inspection: { repairs_applied: [] } },
    { path: "no-result.cbz", ok: true },
  ]), null);
});
