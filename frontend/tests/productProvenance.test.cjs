const test = require("node:test");
const assert = require("node:assert/strict");

const { normalizeProductNotes } = require("../.test-build/shared/productProvenance.js");

const previous = "Tagged with ComicForge 1.2.1 using info from Comic Vine on 2026-12-22 23:51:53. [Volume ID 179053] [Issue ID 1204479] [ComicInfo Schema v2.0]";
const identified = "Tagged with ComicForge 2.0.1 using info from Comic Vine on 2026-12-23 20:16:36. [Volume ID 179053] [Issue ID 1204479] [ComicInfo Schema v2.0]";

test("generated Note version and timestamp changes normalize as equivalent", () => {
  assert.equal(
    normalizeProductNotes(identified, "ComicForge"),
    normalizeProductNotes(previous, "ComicForge"),
  );
});

test("generated Note still detects a changed Comic Vine volume ID", () => {
  const changed = identified.replace("[Volume ID 179053]", "[Volume ID 179054]");
  assert.notEqual(
    normalizeProductNotes(changed, "ComicForge"),
    normalizeProductNotes(previous, "ComicForge"),
  );
});

test("generated Note still detects a changed ComicInfo schema version", () => {
  const changed = identified.replace("Schema v2.0", "Schema v2.1");
  assert.notEqual(
    normalizeProductNotes(changed, "ComicForge"),
    normalizeProductNotes(previous, "ComicForge"),
  );
});
