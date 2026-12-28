const assert = require("node:assert/strict");
const { test } = require("node:test");
const { createMenuContextHistory } = require("../.test-build/menuContextHistory.js");

test("menu context Back returns to the previously active context", () => {
  const history = createMenuContextHistory("main");

  assert.equal(history.navigate("edit"), "edit");
  assert.equal(history.navigate("edit-tags"), "edit-tags");
  assert.equal(history.back("main"), "edit");
  assert.equal(history.back("main"), "main");
  assert.equal(history.back("main"), "main");
});

test("menu context history supports reused contexts and replacement without adding history", () => {
  const history = createMenuContextHistory("main");

  history.navigate("edit");
  history.navigate("edit-tags");
  assert.equal(history.back("main"), "edit");

  history.navigate("identify-review");
  history.replace("identify-issues");

  assert.equal(history.back("main"), "edit");
  assert.equal(history.back("main"), "main");
  assert.equal(history.back("fallback"), "fallback");
});
