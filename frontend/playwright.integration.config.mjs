import { copyFileSync, mkdirSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "@playwright/test";

const frontendRoot = dirname(fileURLToPath(import.meta.url));
const repositoryRoot = resolve(frontendRoot, "..");
const integrationRoot = mkdtempSync(join(tmpdir(), "comicforge-e2e-"));
const comicsRoot = join(integrationRoot, "comics");
const configRoot = join(integrationRoot, "config");
mkdirSync(comicsRoot, { recursive: true });
mkdirSync(configRoot, { recursive: true });
copyFileSync(
  join(repositoryRoot, "backend/tests/fixtures/archives/comicforge-test.cbz"),
  join(comicsRoot, "comicforge-test.cbz"),
);
process.env.COMICFORGE_E2E_ROOT = integrationRoot;

const backendBootstrap = [
  "from pathlib import Path",
  "from archive_manager.services import storage_paths",
  `storage_paths.default_data_root = lambda: Path(${JSON.stringify(configRoot)})`,
  "import uvicorn",
  "uvicorn.run('archive_manager.main:app', host='127.0.0.1', port=8000)",
].join("; ");
const shellQuote = (value) => "'" + value.replaceAll("'", "'\\''") + "'";

export default defineConfig({
  testDir: "./e2e-integration",
  testMatch: "**/*.spec.mjs",
  fullyParallel: false,
  reporter: "list",
  timeout: 45_000,
  expect: { timeout: 10_000 },
  globalTeardown: "./e2e-integration/global-teardown.mjs",
  use: {
    baseURL: "http://127.0.0.1:4174",
    browserName: "chromium",
    headless: true,
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: `python -c ${shellQuote(backendBootstrap)}`,
      url: "http://127.0.0.1:8000/api/health",
      reuseExistingServer: false,
      timeout: 60_000,
      env: {
        ...process.env,
        PYTHONPATH: join(repositoryRoot, "backend"),
        ARCHIVE_MANAGER_COMICS_DIR: comicsRoot,
      },
    },
    {
      command: "npm run preview -- --config vite.integration.config.mjs --host 127.0.0.1 --port 4174 --strictPort",
      url: "http://127.0.0.1:4174",
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
});
