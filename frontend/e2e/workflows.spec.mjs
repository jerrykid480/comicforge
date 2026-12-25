import { expect, test } from "@playwright/test";

const comicPath = "Batman 001.cbz";
const inspection = {
  archive_type: "CBZ",
  metadata_source: "ComicInfo.xml",
  metadata: {
    series: "Batman",
    issue_number: "1",
    title: "Night of the Owls",
    volume: "1",
    year: "2024",
    publisher: "DC Comics",
    pages: [],
  },
  pages: [],
  file_size_bytes: 1024,
};

async function openComic(page) {
  await page.getByRole("button", { name: "Open files" }).click();
  await page.getByRole("checkbox", { name: comicPath }).check();
  await page.getByRole("button", { name: "Open selected files" }).click();
  await expect(page.getByRole("heading", { name: comicPath })).toBeVisible();
}

async function startWorkspaceAction(page, label) {
  const nav = page.locator(".desktop-workspace-nav");
  await nav.getByRole("button", { name: label, exact: true }).click();
}

async function launchApp(page, options = {}) {
  const state = {
    settings: {
      auto_repair: false,
      rename_format: "{series} #{issue} ({year})",
      issue_padding: 3,
      volume_padding: 2,
      identify_result_layout: "grid",
    },
    requests: [],
  };

  await page.addInitScript(() => {
    localStorage.setItem("comicforge:last-active-at", "1");
    localStorage.setItem("comicforge:handled-auto-run-completions", "[]");
  });

  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const method = request.method();
    const pathname = url.pathname;
    const body = method === "GET" ? null : request.postDataJSON();
    state.requests.push({ method, pathname, body });

    const json = (payload, status = 200) => route.fulfill({
      status,
      contentType: "application/json",
      body: JSON.stringify(payload),
    });

    if (pathname === "/api/status") {
      return json({
        name: "ComicForge",
        product_name: "ComicForge",
        application_id: "comicforge",
        version: "test",
        phase: "stable",
        comicinfo_schema_version: "2.0",
      });
    }
    if (pathname === "/api/jobs/latest-finished") {
      return json(options.finishedRun ?? { job: null, items: [] });
    }
    if (pathname === "/api/jobs") return json({ jobs: [] });
    if (pathname === "/api/settings" && method === "GET") {
      return json({
        settings: state.settings,
        stored_keys: Object.keys(state.settings),
        configured: true,
      });
    }
    if (pathname === "/api/settings" && method === "PUT") {
      state.settings = { ...state.settings, ...body };
      return json({ settings: state.settings });
    }
    if (pathname === "/api/cache") {
      return json({
        total_entries: 0,
        total_bytes: 0,
        database_bytes: 0,
        max_bytes: 1073741824,
        database: "/config/cache/cache.sqlite3",
        categories: {},
      });
    }
    if (pathname === "/api/files") {
      return json({
        path: ".",
        parent: null,
        session_id: "browser-test-session",
        entries: [{ name: comicPath, path: comicPath, kind: "file", size_bytes: 1024 }],
        offset: 0,
        limit: 200,
        total: 1,
        has_more: false,
        truncated: false,
      });
    }
    if (pathname === "/api/comics/inspect-mapped") {
      return json({
        results: (body?.paths ?? []).map((path) => ({ path, ok: true, inspection: structuredClone(inspection) })),
      });
    }
    if (pathname === "/api/comics/rename-preview") {
      return json({
        results: (body?.paths ?? []).map((path) => ({
          path,
          old_name: path.split("/").pop(),
          new_name: "Batman #001 (2024).cbz",
          ok: true,
          unchanged: false,
        })),
      });
    }
    if (pathname === "/api/comics/rename") {
      return json({
        ok: true,
        renamed: (body?.paths ?? []).map((path) => ({
          old_path: path,
          path: "Batman #001 (2024).cbz",
        })),
      });
    }
    if (pathname.includes("/cover")) {
      return route.fulfill({
        contentType: "image/svg+xml",
        body: '<svg xmlns="http://www.w3.org/2000/svg" width="2" height="3"><rect width="2" height="3" fill="#777"/></svg>',
      });
    }
    return json({});
  });

  await page.goto("/");
  await expect(page.getByText("API connected")).toBeVisible();
  return state;
}

test("Auto Migration setting is saved from the Inspection settings section", async ({ page }) => {
  const state = await launchApp(page);

  await page.getByRole("button", { name: "Settings" }).click();
  await page.getByRole("dialog", { name: "Settings" }).getByRole("button", { name: "Inspection" }).click();

  const toggle = page.getByRole("switch", { name: "Auto Repair" });
  await expect(toggle).not.toBeChecked();
  await toggle.click();
  await expect.poll(() => state.requests.some((request) =>
    request.method === "PUT" && request.pathname === "/api/settings" && request.body?.auto_repair === true
  )).toBe(true);
  await expect(toggle).toBeChecked();
  expect(state.requests.some((request) =>
    request.method === "PUT" &&
    request.pathname === "/api/settings" &&
    request.body?.auto_repair === true
  )).toBe(true);
});

test("unsaved metadata changes block adding a comic to a bulk action", async ({ page }) => {
  await launchApp(page);
  await openComic(page);

  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman: Revised");
  await startWorkspaceAction(page, "Rename");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const dialog = page.getByRole("dialog", { name: "Unsaved metadata changes" });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Save Changes & Select" })).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Don't Select" })).toBeVisible();
});

test("bulk edit asks for confirmation before clearing a selected field", async ({ page }) => {
  const state = await launchApp(page);
  await openComic(page);

  await startWorkspaceAction(page, "Bulk Edit");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await startWorkspaceAction(page, "Bulk Edit");

  const editor = page.getByRole("dialog", { name: "Bulk edit comics" });
  await expect(editor).toBeVisible();
  await editor.locator(".bulk-edit-field").filter({ hasText: "Issue title" }).locator('input[type="checkbox"]').check();
  await editor.getByRole("button", { name: "Apply to selected comics" }).click();

  const confirmation = page.getByRole("alertdialog", { name: "Clear metadata fields?" });
  await expect(confirmation).toBeVisible();
  await confirmation.getByRole("button", { name: "Cancel" }).click();
  await expect(confirmation).not.toBeVisible();
  expect(state.requests.some((request) => request.pathname === "/api/comics/save-metadata")).toBe(false);
});

test("rename previews filenames and requires confirmation before applying", async ({ page }) => {
  const state = await launchApp(page);
  await openComic(page);

  await startWorkspaceAction(page, "Rename");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await startWorkspaceAction(page, "Rename");

  await expect(page.getByRole("heading", { name: "Rename selected comics" })).toBeVisible();
  await expect(page.getByText("Batman #001 (2024).cbz")).toBeVisible();
  await page.getByRole("button", { name: "Apply rename" }).click();

  const confirmation = page.getByRole("alertdialog", { name: "Rename selected comic files?" });
  await expect(confirmation).toBeVisible();
  await confirmation.getByRole("button", { name: "Rename Files" }).click();

  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/comics/rename"
  )).toBe(true);
});

test("startup recovery displays the latest finished Auto Run result", async ({ page }) => {
  const finishedAt = new Date(Date.now() + 60_000).toISOString();
  const state = await launchApp(page, {
    finishedRun: {
      job: { id: 42, status: "completed", finished_at: finishedAt, total_items: 2 },
      items: [
        { id: 1, path: "Batman 001.cbz", status: "saved" },
        { id: 2, path: "Batman 002.cbz", status: "unmatched" },
      ],
    },
  });

  const notice = page.getByRole("dialog", { name: "Auto Run completed while you were away" });
  await expect(notice).toBeVisible();
  await expect(notice.getByText("2 comics processed")).toBeVisible();
  await expect(notice.getByText("XML saved")).toBeVisible();
  await expect(notice.getByText("Not identified", { exact: true })).toBeVisible();
  expect(state.requests.filter((request) => request.pathname === "/api/jobs/latest-finished")).toHaveLength(1);

  await notice.getByRole("button", { name: "Close completion notice" }).click();
  await expect(notice).not.toBeVisible();
});
