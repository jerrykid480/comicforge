const test = require("node:test");
const assert = require("node:assert/strict");
const React = require("react");
const {
  WORKSPACE_DEFINITIONS,
  validateWorkspaceDefinitions,
  getWorkspaceDefinition,
} = require("../.test-build/workspace/workspaceDefinitions.js");
const { WORKSPACE_COMPONENT_IDS } = require("../.test-build/workspace/workspaceTypes.js");
const { isRenamePreviewDisplayProps } = require("../.test-build/workspace/rename/types.js");
const { isMoveWorkspaceProps } = require("../.test-build/workspace/move/types.js");
const {
  defineWorkspaceComponent,
  createWorkspaceComponentRegistry,
  getMissingWorkspaceComponents,
} = require("../.test-build/workspace/workspaceComponentRegistry.js");

test("approved workspace definitions preserve panel and component composition", () => {
  assert.deepEqual(validateWorkspaceDefinitions(WORKSPACE_DEFINITIONS), []);
  const autoRun = getWorkspaceDefinition("auto-run");
  assert.deepEqual(autoRun.panels.map((panel) => panel.id), [
    "autorun-panel-current-identification",
    "autorun-panel-activity",
  ]);
  assert.deepEqual(autoRun.panels.map((panel) => panel.componentIds), [
    ["current-comic", "identification-stages"],
    ["activity"],
  ]);
  const identify = getWorkspaceDefinition("identify");
  assert.deepEqual(identify.panels.map((panel) => panel.label), [
    "Current Comic and Activity",
    "Identification Review",
  ]);
  assert.deepEqual(identify.panels.map((panel) => panel.id), [
    "identify-panel-current-activity",
    "identify-panel-review",
  ]);
  assert.deepEqual(identify.panels.map((panel) => panel.componentIds), [
    ["identify-current-comic", "identify-activity"],
    ["identify-three-stage-review"],
  ]);
  for (const id of ["edit", "bulk-edit", "rename", "move"]) {
    assert.equal(getWorkspaceDefinition(id).panels.length, 1, `${id} remains a one-panel workspace`);
  }
  assert.deepEqual(getWorkspaceDefinition("edit").panels.map((panel) => panel.componentIds), [["edit-metadata"]]);
  assert.deepEqual(getWorkspaceDefinition("bulk-edit").panels.map((panel) => panel.componentIds), [["bulk-editor"]]);
  assert.deepEqual(getWorkspaceDefinition("move").panels.map((panel) => panel.componentIds), [["move-destinations"]]);
  assert.deepEqual(getWorkspaceDefinition("rename").panels.map((panel) => panel.componentIds), [["rename-preview"]]);
  assert.equal(WORKSPACE_COMPONENT_IDS.length, 10);
});

test("workspace definition validation rejects invalid panel counts and duplicate identifiers", () => {
  const tooManyPanels = structuredClone(WORKSPACE_DEFINITIONS[0]);
  tooManyPanels.panels.push({ id: "identify-primary", label: "Third", componentIds: ["activity"] });
  assert.ok(validateWorkspaceDefinitions([tooManyPanels]).some((error) => error.includes("one or two panels")));

  const repeatedComponent = structuredClone(WORKSPACE_DEFINITIONS[0]);
  repeatedComponent.panels[1].componentIds = ["current-comic"];
  assert.ok(validateWorkspaceDefinitions([repeatedComponent]).some((error) => error.includes("places component more than once")));

  const unknownComponent = structuredClone(getWorkspaceDefinition("edit"));
  unknownComponent.panels[0].componentIds = ["activity"];
  assert.deepEqual(validateWorkspaceDefinitions([unknownComponent], new Set(["activity"])), []);
  assert.ok(validateWorkspaceDefinitions([unknownComponent], new Set()).some((error) => error.includes("unknown component")));

  const duplicateWorkspace = [WORKSPACE_DEFINITIONS[0], WORKSPACE_DEFINITIONS[0]];
  assert.ok(validateWorkspaceDefinitions(duplicateWorkspace).some((error) => error.includes("Duplicate workspace ID")));
});

test("typed component registration validates runtime context before rendering", () => {
  function ExampleComponent({ value }) {
    return React.createElement("span", null, value);
  }
  const registration = defineWorkspaceComponent({
    id: "activity",
    label: "Activity",
    component: ExampleComponent,
    isProps: (value) => Boolean(value && typeof value === "object" && typeof value.value === "string"),
  });
  const element = registration.render({ value: "valid context" });
  assert.equal(element.type, ExampleComponent);
  assert.deepEqual(element.props, { value: "valid context" });
  assert.throws(() => registration.render({ value: 42 }), /Invalid context/);
});

test("component registry rejects duplicate registrations and reports missing components", () => {
  const registration = defineWorkspaceComponent({
    id: "activity",
    label: "Activity",
    component: () => React.createElement("div"),
    isProps: (value) => value === undefined,
  });
  assert.throws(() => createWorkspaceComponentRegistry([registration, registration]), /Duplicate workspace component/);
  const registry = createWorkspaceComponentRegistry([registration]);
  assert.deepEqual(getMissingWorkspaceComponents(getWorkspaceDefinition("auto-run"), registry), [
    "current-comic",
    "identification-stages",
  ]);
});


test("Rename display contract accepts nullable server preview fields and rejects malformed rows", () => {
  const props = {
    format: "{series} #{issue}",
    issuePadding: "3",
    volumePadding: "0",
    settingsStatus: "saved",
    example: "Batman #001",
    error: null,
    preview: [
      { path: "Batman/Issue 1.cbz", old_name: "Issue 1.cbz", new_name: "Batman #001.cbz", ok: true, unchanged: false, error: null },
      { path: "Batman/Issue 2.cbz", old_name: "Issue 2.cbz", new_name: null, ok: false, unchanged: false, error: "Invalid filename." },
      { path: "Batman/Issue 3.cbz", old_name: "Issue 3.cbz", ok: false, error: "Archive inspection failed." },
    ],
    filenameOverrides: {},
    busy: false,
    selectedCount: 3,
    formatEditorOpen: false,
    formatInputRef: {},
    setFormatEditorOpen() {},
    onFormatChange() {},
    onIssuePaddingChange() {},
    onVolumePaddingChange() {},
    onFilenameChange() {},
    onClose() {},
  };
  assert.equal(isRenamePreviewDisplayProps(props), true);
  assert.equal(isRenamePreviewDisplayProps({ ...props, preview: [{ ok: true }] }), false);
});


test("Move workspace component contract validates workflow callbacks and selection", () => {
  const props = {
    paths: ["Batman 001.cbz", "Batman 002.cbz"],
    pendingCount: 0,
    onClose() {},
    onMoved() {},
    startRequest: 0,
    refreshRequest: 0,
  };
  assert.equal(isMoveWorkspaceProps(props), true);
  assert.equal(isMoveWorkspaceProps({ ...props, paths: ["Batman 001.cbz", 42] }), false);
  assert.equal(isMoveWorkspaceProps({ ...props, onMoved: null }), false);
});
