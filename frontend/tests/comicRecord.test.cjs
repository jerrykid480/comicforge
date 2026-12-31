const test = require("node:test");
const assert = require("node:assert/strict");

const {
  applyComicEdit,
  buildComicSavePayload,
  reorderComicPages,
  compareComicRecord,
  createComicRecord,
  getComicFieldStatus,
  rebaseComicRecord,
  updateComicRecordPath,
} = require("../.test-build/comicRecord.js");

function inspection(metadata, extras = {}) {
  return {
    filename: "sample.cbz",
    archive_type: "cbz",
    valid: true,
    entry_count: 4,
    page_count: 2,
    cover_entry: "0001.jpg",
    file_size_bytes: 1024,
    metadata_source: "ComicInfo.xml",
    metadata,
    pages: ["0001.jpg", "0002.jpg"],
    ...extras,
  };
}

test("inspection creates one record with immutable baseline and mutable current metadata", () => {
  const record = createComicRecord("/comics/sample.cbz", inspection({ series: "Batman", year: "2024" }), "comic-1");
  assert.equal(record.id, "comic-1");
  assert.equal("metadata" in record.inspection, false);
  assert.deepEqual(record.inspection.pages, []);
  assert.deepEqual(record.originalMetadata, { series: "Batman", year: "2024" });
  assert.deepEqual(record.metadata, { series: "Batman", year: "2024" });
  assert.equal(compareComicRecord(record, [{ field: "series" }, { field: "year" }]).hasPendingChanges, false);
});

test("inspection-generated default Pages are the clean ComicRecord baseline", () => {
  const pages = [
    { image: 0, type: "FrontCover", double_page: false, image_size: 0, image_width: -1, image_height: -1 },
    { image: 1, type: "Story", double_page: false, image_size: 0, image_width: -1, image_height: -1 },
  ];
  const record = createComicRecord("/comics/sample.cbz", inspection({ series: "Batman", pages }), "comic-pages");
  assert.deepEqual(record.metadata.pages, pages);
  assert.deepEqual(record.originalMetadata.pages, pages);
  assert.equal(compareComicRecord(record, [{ field: "series" }]).pagesChanged, false);
  assert.equal(compareComicRecord(record, [{ field: "series" }]).hasPendingChanges, false);
});

test("page reordering changes display order without changing archive image identity", () => {
  const pages = [
    { image: 2, type: "FrontCover" },
    { image: 0, type: "Story" },
    { image: 1, type: "Story" },
  ];
  const reordered = reorderComicPages(pages, 1, 0);
  assert.deepEqual(reordered.map((page) => page.image), [1, 2, 0]);
  assert.deepEqual(reordered.map((page) => page.type), ["FrontCover", "Story", "Story"]);
  assert.deepEqual(pages.map((page) => page.image), [2, 0, 1]);
  assert.equal(reorderComicPages(pages, 99, 1), pages);
});

test("record IDs work when crypto.randomUUID is unavailable", () => {
  const originalCrypto = Object.getOwnPropertyDescriptor(globalThis, "crypto");
  let randomValue = 6;
  try {
    Object.defineProperty(globalThis, "crypto", {
      configurable: true,
      value: {
        getRandomValues(bytes) {
          bytes.fill(++randomValue);
          return bytes;
        },
      },
    });
    const first = createComicRecord("/comics/one.cbz", inspection({ series: "One" }));
    const second = createComicRecord("/comics/two.cbz", inspection({ series: "Two" }));
    assert.match(first.id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    assert.notEqual(first.id, second.id);
  } finally {
    if (originalCrypto) Object.defineProperty(globalThis, "crypto", originalCrypto);
    else delete globalThis.crypto;
  }
});

test("record IDs still work when the Web Crypto API is unavailable", () => {
  const originalCrypto = Object.getOwnPropertyDescriptor(globalThis, "crypto");
  try {
    Object.defineProperty(globalThis, "crypto", { configurable: true, value: undefined });
    const first = createComicRecord("/comics/one.cbz", inspection({ series: "One" }));
    const second = createComicRecord("/comics/two.cbz", inspection({ series: "Two" }));
    assert.match(first.id, /^comic-[a-z0-9]+-[a-z0-9]+-[a-z0-9]+$/);
    assert.notEqual(first.id, second.id);
  } finally {
    if (originalCrypto) Object.defineProperty(globalThis, "crypto", originalCrypto);
    else delete globalThis.crypto;
  }
});

test("filename-derived values start as new data against an empty baseline", () => {
  const record = createComicRecord(
    "/comics/sample.cbz",
    inspection({ series: "Batman", issue_number: "001" }, {
      metadata_source: "Filename",
      filename_derived_fields: ["series", "issue_number"],
    }),
    "comic-2",
  );
  assert.equal(record.originalMetadata.series, null);
  assert.equal(record.metadata.series, "Batman");
  assert.equal(getComicFieldStatus(record, "series"), "new");
  assert.equal(compareComicRecord(record, [{ field: "series" }, { field: "year" }]).hasPendingChanges, true);
});

test("shared edit replaces pages completely and does not mutate the prior record", () => {
  const initialPages = [{ image: 0, type: "Story" }, { image: 1, type: "FrontCover" }];
  const record = createComicRecord("/comics/sample.cbz", inspection({ series: "Batman", pages: initialPages }), "comic-3");
  const edited = applyComicEdit(record, {
    updates: { series: "Detective Comics", pages: [{ image: 1, type: "Story" }] },
  });
  assert.equal(record.metadata.series, "Batman");
  assert.equal(record.metadata.pages.length, 2);
  assert.equal(edited.metadata.series, "Detective Comics");
  assert.deepEqual(edited.metadata.pages, [{ image: 1, type: "Story" }]);
  assert.deepEqual(edited.originalMetadata.pages, initialPages);
  assert.equal(getComicFieldStatus(edited, "series"), "replaced");
});

test("field status distinguishes new, replacement, explicit clear, and unchanged", () => {
  const record = createComicRecord(
    "/comics/sample.cbz",
    inspection({ empty: null, existing: "Old", stable: "Same", zero: 0, enabled: false }),
    "comic-4",
  );
  const edited = applyComicEdit(record, { updates: { empty: "Added", existing: "", stable: "Same", zero: 1, enabled: true } });
  assert.equal(getComicFieldStatus(edited, "empty"), "new");
  assert.equal(getComicFieldStatus(edited, "existing"), "replaced");
  assert.equal(getComicFieldStatus(edited, "stable"), "unchanged");
  assert.equal(getComicFieldStatus(edited, "zero"), "replaced");
  assert.equal(getComicFieldStatus(edited, "enabled"), "replaced");
});

test("generated product notes detect a ComicForge version change", () => {
  const before = "Tagged with ComicForge 1.0 using info from Comic Vine on 2026-12-22 23:51:53. [Volume ID 1]";
  const after = "Tagged with ComicForge 2.0 using info from Comic Vine on 2026-12-23 20:16:36. [Volume ID 1]";
  const record = createComicRecord("/comics/sample.cbz", inspection({ notes: before }), "comic-5");
  const edited = applyComicEdit(record, { updates: { notes: after } });
  assert.equal(compareComicRecord(edited, [{ field: "notes" }]).hasPendingChanges, true);
  assert.equal(getComicFieldStatus(edited, "notes"), "replaced");
});

test("generated product notes ignore a timestamp-only change", () => {
  const before = "Tagged with ComicForge 1.0 using info from Comic Vine on 2026-12-22 23:51:53. [Volume ID 1]";
  const after = "Tagged with ComicForge 1.0 using info from Comic Vine on 2026-12-23 20:16:36. [Volume ID 1]";
  const record = createComicRecord("/comics/sample.cbz", inspection({ notes: before }), "comic-5-timestamp");
  const edited = applyComicEdit(record, { updates: { notes: after } });
  assert.equal(compareComicRecord(edited, [{ field: "notes" }]).hasPendingChanges, false);
  assert.equal(getComicFieldStatus(edited, "notes"), "unchanged");
});

test("save payload uses current complete values and preserves false and zero", () => {
  const record = createComicRecord(
    "/comics/sample.cbz",
    inspection({ series: "Batman", page_count: 0, black_and_white: false, pages: null, official_series: "DC" }),
    "comic-6",
  );
  const edited = applyComicEdit(record, { updates: { series: "Detective Comics" } });
  assert.deepEqual(buildComicSavePayload(edited, [
    { field: "series" },
    { field: "page_count" },
    { field: "black_and_white" },
    { field: "official_series" },
    { field: "legacy_extension", read_only_extension: true },
  ]), {
    series: "Detective Comics",
    page_count: 0,
    black_and_white: false,
    official_series: "DC",
    pages: null,
  });
});

test("successful rebase retains stable identity and move updates only the path", () => {
  const record = createComicRecord("/comics/old.cbz", inspection({ series: "Batman" }), "comic-7");
  const edited = applyComicEdit(record, { updates: { series: "Detective Comics" } });
  const moved = updateComicRecordPath(edited, "/comics/new.cbz");
  assert.equal(moved.id, record.id);
  assert.equal(moved.originalMetadata.series, "Batman");
  const saved = rebaseComicRecord(moved, "/comics/new.cbz", inspection({ series: "Detective Comics" }));
  assert.equal(saved.id, record.id);
  assert.equal(saved.path, "/comics/new.cbz");
  assert.equal(saved.originalMetadata.series, "Detective Comics");
  assert.equal(compareComicRecord(saved, [{ field: "series" }]).hasPendingChanges, false);
});


test("empty strings and null are equivalent for dirty state, but explicit clears remain changes", () => {
  const record = createComicRecord("/comics/sample.cbz", inspection({ series: null, title: "Existing" }), "comic-8");
  const blank = applyComicEdit(record, { updates: { series: "", title: "" } });
  assert.equal(compareComicRecord(blank, [{ field: "series" }, { field: "title" }]).hasPendingChanges, true);
  assert.equal(getComicFieldStatus(blank, "series"), "unchanged");
  assert.equal(getComicFieldStatus(blank, "title"), "replaced");
  assert.equal(buildComicSavePayload(blank, [{ field: "series" }, { field: "title" }]).title, "");
});

test("Series Year does not participate in XML pending state", () => {
  const record = createComicRecord("/comics/sample.cbz", inspection({ series: "Batman" }), "comic-9");
  const proposed = applyComicEdit(record, { updates: {}, seriesYear: "2025" });
  assert.equal(compareComicRecord(proposed, [{ field: "series" }]).hasPendingChanges, false);
});


test("shared comparison follows serialized fields and complete Pages state", () => {
  const pages = [{ image: 0, type: "FrontCover" }, { image: 1, type: "Story" }];
  const record = createComicRecord("/comics/sample.cbz", inspection({
    series: "Batman", year: "2025", page_count: 22, official_series: "DC",
    gtin: "old", story_arc_number: "1", series_year: "2024", pages,
  }), "comic-10");
  const edited = applyComicEdit(record, {
    updates: {
      series: "", year: "2026", page_count: 23, official_series: "DC Comics",
      gtin: "new", story_arc_number: "2", pages: [{ image: 0, type: "FrontCover" }],
    },
    seriesYear: "2025",
  });
  const comparison = compareComicRecord(edited, [
    { field: "series" }, { field: "year" }, { field: "page_count", editable: false },
    { field: "official_series" }, { field: "gtin", read_only_extension: true },
    { field: "story_arc_number", read_only_extension: true },
  ]);
  assert.deepEqual(comparison.changedFields, ["series", "year", "page_count", "official_series"]);
  assert.deepEqual(comparison.newFields, []);
  assert.equal(comparison.pagesChanged, true);
  assert.equal(comparison.hasMetadataChanges, true);
  assert.equal(comparison.hasCoverReplacement, false);
  assert.equal(comparison.hasPendingChanges, true);
});

test("shared comparison classifies new XML values and explicit clears", () => {
  const record = createComicRecord("/comics/sample.cbz", inspection({ series: null, year: "2024" }), "comic-11");
  const edited = applyComicEdit(record, { updates: { series: "Batman", year: "" } });
  const comparison = compareComicRecord(edited, [{ field: "series" }, { field: "year" }]);
  assert.deepEqual(comparison.changedFields, ["series", "year"]);
  assert.deepEqual(comparison.newFields, ["series"]);
  assert.equal(comparison.hasMetadataChanges, true);
});

test("cover-only replacement is pending archive state but not XML metadata state", () => {
  const record = createComicRecord("/comics/sample.cbz", inspection({ series: "Batman" }), "comic-12");
  const edited = applyComicEdit(record, { updates: {}, replacementCover: { name: "replacement.jpg" } });
  const comparison = compareComicRecord(edited, [{ field: "series" }]);
  assert.deepEqual(comparison.changedFields, []);
  assert.equal(comparison.hasMetadataChanges, false);
  assert.equal(comparison.hasCoverReplacement, true);
  assert.equal(comparison.hasPendingChanges, true);
});
