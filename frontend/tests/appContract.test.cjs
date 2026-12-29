const test = require("node:test");
const assert = require("node:assert/strict");
const { FALLBACK_APP_CONTRACT } = require("../.test-build/appContract.js");

test("application contract fallback preserves supported offline defaults", () => {
  assert.equal(FALLBACK_APP_CONTRACT.limits.max_bulk_comic_items, 500);
  assert.deepEqual(FALLBACK_APP_CONTRACT.rename, {
    default_format: "{series} #{issue} ({year})",
    default_issue_padding: 3,
    default_volume_padding: 2,
    padding_values: [0, 2, 3, 4, 5],
    format_max_length: 240,
  });
});

test("application contract fallback includes the persisted Auto Run lifecycle", () => {
  assert.deepEqual(FALLBACK_APP_CONTRACT.auto_run.job_statuses, [
    "queued", "running", "completed", "completed_with_errors", "failed", "cancel_requested", "cancelled",
  ]);
  assert.deepEqual(FALLBACK_APP_CONTRACT.auto_run.active_job_statuses, [
    "queued", "running", "cancel_requested",
  ]);
  assert.deepEqual(FALLBACK_APP_CONTRACT.auto_run.terminal_job_statuses, [
    "completed", "completed_with_errors", "failed", "cancelled",
  ]);
  assert.deepEqual(FALLBACK_APP_CONTRACT.auto_run.error_job_statuses, [
    "completed_with_errors", "failed", "cancelled",
  ]);
  assert.deepEqual(FALLBACK_APP_CONTRACT.auto_run.item_statuses, [
    "pending", "running", "saved", "unchanged", "unmatched", "failed", "skipped",
  ]);
});
