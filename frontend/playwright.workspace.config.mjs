import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e-workspace",
  testMatch: "**/*.spec.mjs",
  fullyParallel: true,
  reporter: "list",
  timeout: 30_000,
  expect: { timeout: 5_000 },
  use: {
    baseURL: "http://127.0.0.1:4175",
    browserName: "chromium",
    headless: true,
    hasTouch: true,
    viewport: { width: 1280, height: 900 },
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npm run dev -- --host 127.0.0.1 --port 4175 --strictPort",
    url: "http://127.0.0.1:4175/workspace-shell-test.html",
    reuseExistingServer: !process.env.CI,
    timeout: 30_000,
  },
});
