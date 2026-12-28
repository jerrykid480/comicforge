const test = require("node:test");
const assert = require("node:assert/strict");
const {
  AUTO_RUN_WORKSPACE_MENU_OPTIONS,
  BULK_EDIT_WORKSPACE_MENU_OPTIONS,
  MOVE_WORKSPACE_MENU_OPTIONS,
  RENAME_WORKSPACE_MENU_OPTIONS,
  MENU_OPTION_LIBRARY,
} = require("../.test-build/menuOptionLibrary.js");

const ids = (options) => options.map((option) => option.id);

test("workspace menu definitions preserve the approved action order", () => {
  assert.deepEqual(ids(AUTO_RUN_WORKSPACE_MENU_OPTIONS), ["start", "edit", "bulk-edit", "rename", "move"]);
  assert.deepEqual(ids(BULK_EDIT_WORKSPACE_MENU_OPTIONS), ["start", "edit", "auto-run", "rename", "move"]);
  assert.deepEqual(ids(RENAME_WORKSPACE_MENU_OPTIONS), ["start", "refresh-preview", "edit", "auto-run", "bulk-edit", "move"]);
  assert.deepEqual(ids(MOVE_WORKSPACE_MENU_OPTIONS), ["start", "refresh-preview", "edit", "auto-run", "bulk-edit", "rename"]);
});

test("Start and Refresh Preview use stable centralized action identifiers", () => {
  assert.equal(MENU_OPTION_LIBRARY.start.label, "Start");
  assert.equal(MENU_OPTION_LIBRARY.start.actionId, "start-active-workspace");
  assert.equal(MENU_OPTION_LIBRARY["refresh-preview"].label, "Refresh Preview");
  assert.equal(MENU_OPTION_LIBRARY["refresh-preview"].actionId, "refresh-active-preview");
});
