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
  MORE_MENU_MARKER,
  getResponsiveWorkspaceMenu,
} = require("../.test-build/menuOptionLibrary.js");

const ids = (options) => options.map((option) => option.id);
const workspaceMenus = [
  MAIN_WORKSPACE_MENU_OPTIONS,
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
    assert.equal(typeof option.overflowEligible, "boolean");
  }
});

test("workspace menu configurations contain valid unique actions and at most one More boundary", () => {
  for (const menu of workspaceMenus) {
    const markers = menu.filter((entry) => entry === MORE_MENU_MARKER);
    assert.ok(markers.length <= 1, "a menu may define at most one fixed More boundary");

    const options = menu.filter((entry) => entry !== MORE_MENU_MARKER);
    const optionIds = ids(options);
    assert.equal(new Set(optionIds).size, optionIds.length, "a menu must not repeat an action");

    for (const option of options) {
      assert.equal(MENU_OPTION_LIBRARY[option.id], option, `unknown or non-canonical option: ${option.id}`);
    }
  }
});

test("explicit More boundary preserves configured order without coupling tests to a production menu layout", () => {
  const menu = [
    MENU_OPTION_LIBRARY.rename,
    MENU_OPTION_LIBRARY.start,
    MORE_MENU_MARKER,
    MENU_OPTION_LIBRARY.move,
    MENU_OPTION_LIBRARY.edit,
  ];

  const roomy = getResponsiveWorkspaceMenu(8, menu);
  assert.deepEqual(ids(roomy.visible), ["rename", "start"]);
  assert.deepEqual(ids(roomy.overflow), ["move", "edit"]);

  const narrow = getResponsiveWorkspaceMenu(1, menu);
  assert.deepEqual(ids(narrow.visible), ["rename"]);
  assert.deepEqual(ids(narrow.overflow), ["start", "move", "edit"]);
});

test("menus without an explicit More boundary retain responsive overflow behavior", () => {
  const menu = [MENU_OPTION_LIBRARY.rename, MENU_OPTION_LIBRARY.start, MENU_OPTION_LIBRARY.edit];
  const layout = getResponsiveWorkspaceMenu(2, menu);
  assert.deepEqual(ids(layout.visible), ["rename", "start"]);
  assert.deepEqual(ids(layout.overflow), ["edit"]);
});


test("Auto Run keeps Start primary and places every other workspace action in More", () => {
  const boundaryIndex = AUTO_RUN_WORKSPACE_MENU_OPTIONS.indexOf(MORE_MENU_MARKER);
  assert.notEqual(boundaryIndex, -1, "Auto Run must define an explicit More boundary");
  assert.deepEqual(
    ids(AUTO_RUN_WORKSPACE_MENU_OPTIONS.slice(0, boundaryIndex)),
    ["start"],
  );
  assert.deepEqual(
    ids(AUTO_RUN_WORKSPACE_MENU_OPTIONS.slice(boundaryIndex + 1)),
    ["edit", "bulk-edit", "rename", "move"],
  );

  const layout = getResponsiveWorkspaceMenu(8, AUTO_RUN_WORKSPACE_MENU_OPTIONS);
  assert.deepEqual(ids(layout.visible), ["start"]);
  assert.deepEqual(ids(layout.overflow), ["edit", "bulk-edit", "rename", "move"]);
});
