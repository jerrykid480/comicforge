const test = require("node:test");
const assert = require("node:assert/strict");

const {
  applyComicEdit,
  buildComicSavePayload,
  createComicRecord,
  getComicFieldStatus,
  getComicRecordChangeDiagnostics,
  hasComicRecordChanges,
  rebaseComicRecord,
  updateComicRecordPath,
} = require("../.test-build/comicRecord.js");

const XML_FIELDS = ["series", "title", "year", "page_count", "black_and_white", "official_series", "notes"].map((field) => ({ field, xml_tag: field }));
function hasXmlChanges(record) { return hasComicRecordChanges(record, XML_FIELDS); }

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
  assert.equal(hasXmlChanges(record), false);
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
  assert.equal(hasXmlChanges(record), true);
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

test("generated product notes ignore only ComicForge version and timestamp churn", () => {
  const before = "Tagged with ComicForge 1.0 using info from Comic Vine on 2026-12-22 23:51:53. [Volume ID 1]";
  const after = "Tagged with ComicForge 2.0 using info from Comic Vine on 2026-12-23 20:16:36. [Volume ID 1]";
  const record = createComicRecord("/comics/sample.cbz", inspection({ notes: before }), "comic-5");
  const edited = applyComicEdit(record, { updates: { notes: after } });
  assert.equal(hasXmlChanges(edited), false);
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
    { field: "series", xml_tag: "Series" },
    { field: "page_count", xml_tag: "PageCount" },
    { field: "black_and_white", xml_tag: "BlackAndWhite" },
    { field: "official_series", xml_tag: "OfficialSeries" },
    { field: "legacy_extension", xml_tag: "LegacyExtension", read_only_extension: true },
    { field: "series_year" },
    { field: "gtin" },
    { field: "story_arc_number" },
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
  assert.equal(hasXmlChanges(saved), false);
});


test("empty strings and null are equivalent for dirty state, but explicit clears remain changes", () => {
  const record = createComicRecord("/comics/sample.cbz", inspection({ series: null, title: "Existing" }), "comic-8");
  const blank = applyComicEdit(record, { updates: { series: "", title: "" } });
  assert.equal(hasXmlChanges(blank), true);
  assert.equal(getComicFieldStatus(blank, "series"), "unchanged");
  assert.equal(getComicFieldStatus(blank, "title"), "replaced");
  assert.equal(buildComicSavePayload(blank, [{ field: "series", xml_tag: "Series" }, { field: "title", xml_tag: "Title" }]).title, "");
});

test("series year and non-XML-only edits do not participate in pending metadata state", () => {
  const record = createComicRecord("/comics/sample.cbz", inspection({ series: "Batman", series_year: "2024", gtin: "123", story_arc_number: "7" }), "comic-9");
  const internalOnly = applyComicEdit(record, { updates: { series_year: "2025", gtin: "456", story_arc_number: "8" }, seriesYear: "2025" });
  assert.equal(hasXmlChanges(internalOnly), false);
  const xmlChange = applyComicEdit(internalOnly, { updates: { year: "2025" } });
  assert.equal(hasXmlChanges(xmlChange), true);
});

test("Page metadata changes participate because ComicInfo Page elements are serialized", () => {
  const record = createComicRecord("/comics/sample.cbz", inspection({ series: "Batman", pages: [{ image: 0, type: "FrontCover" }] }), "comic-10");
  const edited = applyComicEdit(record, { updates: { pages: [{ image: 0, type: "Story" }] } });
  assert.equal(hasXmlChanges(edited), true);
});


test("change diagnostics explain filename-derived initial differences and XML persistence", () => {
  const record = createComicRecord(
    "/comics/Batman 2026 Annual 001 2027.cbz",
    inspection({ series: "Batman", issue_number: "001", year: "2027", series_year: "2026" }, {
      metadata_source: "Filename",
      filename_derived_fields: ["series", "issue_number", "year", "series_year"],
    }),
    "comic-diagnostic",
  );
  const diagnostics = getComicRecordChangeDiagnostics(record, [
    { field: "series", label: "Series", xml_tag: "Series", editable: true, group: "Issue" },
    { field: "issue_number", label: "Number", xml_tag: "Number", editable: true, group: "Issue" },
    { field: "year", label: "Year", xml_tag: "Year", editable: true, group: "Issue" },
  ]);
  assert.deepEqual(diagnostics.fields.map(({ field }) => field), ["issue_number", "series", "year"]);
  assert.equal(diagnostics.fields[0].source, "Filename parsing");
  assert.equal(diagnostics.fields[0].originalValue, null);
  assert.equal(diagnostics.fields[0].currentValue, "001");
  assert.equal(diagnostics.fields[0].writtenToXml, true);
  assert.equal(diagnostics.fields[0].xmlTag, "Number");
  assert.equal(diagnostics.fields[0].tabIndicator, "Issue");
  assert.match(diagnostics.fields[0].reason, /parsed from the filename/);
  assert.equal(diagnostics.fields.some(({ field }) => field === "series_year"), false);
  assert.equal(diagnostics.replacementCover, false);
});

test("change diagnostics distinguish non-XML extensions and Page records", () => {
  const record = createComicRecord(
    "/comics/sample.cbz",
    inspection({ legacy_extension: "new", pages: [{ image: 0, type: "Story" }] }, {
      filename_derived_fields: ["legacy_extension"],
    }),
    "comic-diagnostic-pages",
  );
  const edited = applyComicEdit(record, { updates: { pages: [{ image: 0, type: "FrontCover" }] } });
  const diagnostics = getComicRecordChangeDiagnostics(edited, [
    { field: "legacy_extension", label: "Legacy extension", xml_tag: "LegacyExtension", read_only_extension: true },
  ]);
  const legacy = diagnostics.fields.find(({ field }) => field === "legacy_extension");
  const pages = diagnostics.fields.find(({ field }) => field === "pages");
  assert.equal(legacy, undefined);
  assert.equal(pages.writtenToXml, true);
  assert.equal(pages.xmlTag, "Page");
  assert.equal(pages.tabIndicator, "Technical & Pages");
  assert.equal(legacy.tabIndicator, null);
});


test("change diagnostics omit fields absent from the XML persistence contract", () => {
  const record = createComicRecord(
    "/comics/sample.cbz",
    inspection({ unknown_field: "value" }, {
      metadata_source: "Filename",
      filename_derived_fields: ["unknown_field"],
    }),
    "comic-diagnostic-unknown",
  );
  const diagnostics = getComicRecordChangeDiagnostics(record, []);
  assert.deepEqual(diagnostics.fields, []);
});
