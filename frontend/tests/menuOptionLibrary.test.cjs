const test = require("node:test");
const assert = require("node:assert/strict");
const {
  AUTO_RUN_WORKSPACE_MENU_OPTIONS,
  EDIT_WORKSPACE_MENU_OPTIONS,
  BULK_EDIT_WORKSPACE_MENU_OPTIONS,
  MOVE_WORKSPACE_MENU_OPTIONS,
  RENAME_WORKSPACE_MENU_OPTIONS,
  MENU_OPTION_LIBRARY,
  MORE_MENU_MARKER,
  getResponsiveWorkspaceMenu,
} = require("../.test-build/menuOptionLibrary.js");

const ids = (options) => options.map((option) => option.id);

test("workspace menu definitions preserve the approved action order", () => {
  assert.deepEqual(EDIT_WORKSPACE_MENU_OPTIONS.map((entry) => entry === MORE_MENU_MARKER ? "more-marker" : entry.id), ["identify", "tags", "save", "more-marker", "auto-run", "bulk-edit", "rename", "move"]);
  assert.deepEqual(AUTO_RUN_WORKSPACE_MENU_OPTIONS.map((entry) => entry === MORE_MENU_MARKER ? "more-marker" : entry.id), ["start", "edit", "more-marker", "bulk-edit", "rename", "move"]);
  assert.deepEqual(BULK_EDIT_WORKSPACE_MENU_OPTIONS.map((entry) => entry === MORE_MENU_MARKER ? "more-marker" : entry.id), ["start", "more-marker", "edit", "auto-run", "rename", "move"]);
  assert.deepEqual(RENAME_WORKSPACE_MENU_OPTIONS.map((entry) => entry === MORE_MENU_MARKER ? "more-marker" : entry.id), ["start", "refresh-preview", "more-marker", "edit", "auto-run", "bulk-edit", "move"]);
  assert.deepEqual(MOVE_WORKSPACE_MENU_OPTIONS.map((entry) => entry === MORE_MENU_MARKER ? "more-marker" : entry.id), ["start", "refresh-preview", "more-marker", "edit", "auto-run", "bulk-edit", "rename"]);
});

test("Start and Refresh Preview use stable centralized action identifiers", () => {
  assert.equal(MENU_OPTION_LIBRARY.start.label, "Start");
  assert.equal(MENU_OPTION_LIBRARY.start.actionId, "start-active-workspace");
  assert.equal(MENU_OPTION_LIBRARY["refresh-preview"].label, "Refresh Preview");
  assert.equal(MENU_OPTION_LIBRARY["refresh-preview"].actionId, "refresh-active-preview");
});


test("Move keeps Edit and remaining workspace tools after its More marker", () => {
  const layout = getResponsiveWorkspaceMenu(10, MOVE_WORKSPACE_MENU_OPTIONS);
  assert.deepEqual(ids(layout.visible), ["start", "refresh-preview"]);
  assert.deepEqual(ids(layout.overflow), ["edit", "auto-run", "bulk-edit", "rename"]);
});

test("Rename keeps Edit and remaining workspace tools after its More marker", () => {
  const layout = getResponsiveWorkspaceMenu(10, RENAME_WORKSPACE_MENU_OPTIONS);
  assert.deepEqual(ids(layout.visible), ["start", "refresh-preview"]);
  assert.deepEqual(ids(layout.overflow), ["edit", "auto-run", "bulk-edit", "move"]);
});

test("Bulk Edit keeps Edit and other workspace tools after its More marker", () => {
  const layout = getResponsiveWorkspaceMenu(10, BULK_EDIT_WORKSPACE_MENU_OPTIONS);
  assert.deepEqual(ids(layout.visible), ["start"]);
  assert.deepEqual(ids(layout.overflow), ["edit", "auto-run", "rename", "move"]);
});

test("Edit workspace keeps tools after Save in More", () => {
  const layout = getResponsiveWorkspaceMenu(10, EDIT_WORKSPACE_MENU_OPTIONS);
  assert.deepEqual(ids(layout.visible), ["identify", "tags", "save"]);
  assert.deepEqual(ids(layout.overflow), ["auto-run", "bulk-edit", "rename", "move"]);
});

test("explicit More marker keeps every following option in overflow", () => {
  const menu = [MENU_OPTION_LIBRARY.start, MENU_OPTION_LIBRARY.edit, MORE_MENU_MARKER, MENU_OPTION_LIBRARY["auto-run"], MENU_OPTION_LIBRARY.rename];
  const roomy = getResponsiveWorkspaceMenu(10, menu);
  assert.deepEqual(ids(roomy.visible), ["start", "edit"]);
  assert.deepEqual(ids(roomy.overflow), ["auto-run", "rename"]);

  const narrow = getResponsiveWorkspaceMenu(1, menu);
  assert.deepEqual(ids(narrow.visible), ["start"]);
  assert.deepEqual(ids(narrow.overflow), ["edit", "auto-run", "rename"]);
});

test("menus without an explicit More marker retain responsive overflow behavior", () => {
  const menu = [MENU_OPTION_LIBRARY.start, MENU_OPTION_LIBRARY.edit, MENU_OPTION_LIBRARY.rename];
  const layout = getResponsiveWorkspaceMenu(2, menu);
  assert.deepEqual(ids(layout.visible), ["start", "edit"]);
  assert.deepEqual(ids(layout.overflow), ["rename"]);
});
