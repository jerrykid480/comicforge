const test = require("node:test");
const assert = require("node:assert/strict");
const {
  MAIN_WORKSPACE_MENU_OPTIONS,
  EDIT_WORKSPACE_MENU_OPTIONS,
  AUTO_RUN_WORKSPACE_MENU_OPTIONS,
  BULK_EDIT_WORKSPACE_MENU_OPTIONS,
  RENAME_WORKSPACE_MENU_OPTIONS,
  MOVE_WORKSPACE_MENU_OPTIONS,
  MENU_OPTION_LIBRARY,
} = require("../.test-build/menuOptionLibrary.js");

const ids = (options) => options.map((option) => option.id);
const workspaceActions = [
  EDIT_WORKSPACE_MENU_OPTIONS,
  AUTO_RUN_WORKSPACE_MENU_OPTIONS,
  BULK_EDIT_WORKSPACE_MENU_OPTIONS,
  RENAME_WORKSPACE_MENU_OPTIONS,
  MOVE_WORKSPACE_MENU_OPTIONS,
];

test("canonical menu options have stable identifiers and complete action metadata", () => {
  const options = Object.entries(MENU_OPTION_LIBRARY);
  const actionIds = options.map(([, option]) => option.actionId);
  assert.equal(new Set(actionIds).size, actionIds.length, "each option has its own stable action ID");

  for (const [key, option] of options) {
    assert.equal(option.id, key);
    assert.ok(option.label.trim().length > 0);
    assert.ok(option.actionId.trim().length > 0);
    assert.ok(option.description.trim().length > 0);
  }
});

test("the hamburger contains only the five top-level workspaces", () => {
  assert.deepEqual(ids(MAIN_WORKSPACE_MENU_OPTIONS), ["edit", "auto-run", "bulk-edit", "rename", "move"]);
});

test("workspace action bars contain only actions belonging to the active workspace", () => {
  assert.deepEqual(ids(EDIT_WORKSPACE_MENU_OPTIONS), ["identify", "tags", "save"]);
  assert.deepEqual(ids(AUTO_RUN_WORKSPACE_MENU_OPTIONS), ["start"]);
  assert.deepEqual(ids(BULK_EDIT_WORKSPACE_MENU_OPTIONS), ["start"]);
  assert.deepEqual(ids(RENAME_WORKSPACE_MENU_OPTIONS), ["start", "refresh-preview"]);
  assert.deepEqual(ids(MOVE_WORKSPACE_MENU_OPTIONS), ["start", "refresh-preview"]);

  for (const menu of workspaceActions) {
    const optionIds = ids(menu);
    assert.equal(new Set(optionIds).size, optionIds.length, "a workspace must not repeat an action");
    for (const option of menu) assert.equal(MENU_OPTION_LIBRARY[option.id], option);
  }
});
