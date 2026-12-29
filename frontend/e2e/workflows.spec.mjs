import { expect, test } from "@playwright/test";

const comicPath = "Batman 001.cbz";
const secondComicPath = "Batman 002.cbz";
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

async function ensureFileDrawerOpen(page) {
  if ((page.viewportSize()?.width ?? 1280) <= 680
      && !(await page.locator(".selected-files-panel").isVisible())) {
    await page.getByRole("button", { name: "Open file selection" }).click();
  }
}

async function openComics(page, paths = [comicPath]) {
  await ensureFileDrawerOpen(page);
  await page.getByRole("button", { name: "Open files" }).click();
  for (const path of paths) await page.getByRole("checkbox", { name: path }).check();
  await page.getByRole("button", { name: "Open selected files" }).click();
  if ((page.viewportSize()?.width ?? 1280) <= 680) {
    await page.locator(".mobile-file-drawer-handle[aria-label='Close file selection']").click();
  }
  if (!(await hasWorkspaceOption(page, "Identify"))) {
    await clickWorkspaceOption(page, "Edit");
  }
  await expect(page.locator(".detail-heading .eyebrow")).toBeVisible();
}

async function openComic(page, path = comicPath) {
  await openComics(page, [path]);
}

const workspaceOptionIds = {
  "Edit": "edit",
  "Identify": "identify",
  "Tags": "tags",
  "Save": "save",
  "Auto Run": "auto-run",
  "Bulk Edit": "bulk-edit",
  "Rename": "rename",
  "Move": "move",
  "Start": "start",
  "Refresh Preview": "refresh-preview",
};

function workspaceNavigation(page) {
  return (page.viewportSize()?.width ?? 1280) <= 680
    ? page.locator(".mobile-bottom-nav")
    : page.locator(".desktop-workspace-nav");
}

function workspaceOptionSelector(label) {
  const optionId = workspaceOptionIds[label];
  if (!optionId) throw new Error(`No stable workspace option ID registered for: ${label}`);
  return `[data-workspace-option="${optionId}"]`;
}
function visibleWorkspaceOptionSelector(label) {
  if (label === "Start") return ".workspace-menu-start:visible";
  return `[data-workspace-visible-option="${workspaceOptionIds[label]}"]`;
}

async function workspaceOptionLocator(page, label) {
  const nav = workspaceNavigation(page);
  const selector = workspaceOptionSelector(label);
  const directOption = nav.locator(visibleWorkspaceOptionSelector(label));
  if (await directOption.count()) return directOption;

  const menu = nav.getByRole("menu", { name: "More workspace options" });
  if (!(await menu.isVisible())) {
    const moreButton = nav.getByRole("button", { name: "More", exact: true });
    await expect(moreButton).toBeVisible();
    await moreButton.click();
  }
  const menuOption = menu.locator(selector);
  await expect(menuOption).toBeVisible();
  return menuOption;
}

async function clickWorkspaceOption(page, label) {
  const option = await workspaceOptionLocator(page, label);
  await expect(option).toBeVisible();
  await option.click();
}

async function expectWorkspaceNavigationLock(page, locked) {
  const buttons = workspaceNavigation(page).locator("button:visible");
  await expect.poll(async () => {
    const disabledStates = await buttons.evaluateAll((items) => items.map((item) => item.disabled));
    if (!disabledStates.length) return false;
    return locked
      ? disabledStates.every(Boolean)
      : disabledStates.some((disabled) => !disabled);
  }).toBe(true);
}

async function startMobileWorkspaceAction(page, label) {
  if (label === "Edit" && !(await hasWorkspaceOption(page, label))) return;
  await clickWorkspaceOption(page, label);
}

async function startWorkspaceAction(page, label) {
  if (label === "Edit" && !(await hasWorkspaceOption(page, label))) return;
  await clickWorkspaceOption(page, label);
}

async function hasWorkspaceOption(page, label) {
  const nav = workspaceNavigation(page);
  const selector = workspaceOptionSelector(label);
  if (await nav.locator(visibleWorkspaceOptionSelector(label)).count()) return true;

  const menu = nav.getByRole("menu", { name: "More workspace options" });
  const menuWasAlreadyOpen = await menu.isVisible();
  const moreButton = nav.getByRole("button", { name: "More", exact: true });
  if (!menuWasAlreadyOpen) {
    if (!(await moreButton.count())) return false;
    await moreButton.click();
  }
  const optionExists = (await menu.locator(selector).count()) > 0;
  if (!menuWasAlreadyOpen && await menu.isVisible()) await moreButton.click();
  return optionExists;
}

test("Edit Tags stays disabled until a comic is selected on desktop", async ({ page }) => {
  await launchApp(page);
  await expect(await workspaceOptionLocator(page, "Tags")).toBeDisabled();
  await openComic(page);
  await expect(await workspaceOptionLocator(page, "Tags")).toBeEnabled();
});

test("Edit Tags stays disabled until a comic is selected on mobile", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page);
  await expect(await workspaceOptionLocator(page, "Tags")).toBeDisabled();
  await openComic(page);
  await expect(await workspaceOptionLocator(page, "Tags")).toBeEnabled();
});

test("Edit returns to the one selected comic from another workspace", async ({ page }) => {
  await launchApp(page, { secondComic: true });
  await openComics(page, [comicPath, secondComicPath]);
  await startWorkspaceAction(page, "Auto Run");
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await startWorkspaceAction(page, "Edit");

  await expect(page.locator(`.selected-file[data-file-index="1"]`)).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(`.selected-file[data-file-index="0"]`)).toHaveAttribute("aria-pressed", "false");
});

test("Edit selects the first listed comic when no comic is selected in another workspace", async ({ page }) => {
  await launchApp(page, { secondComic: true });
  await openComics(page, [comicPath, secondComicPath]);
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await startWorkspaceAction(page, "Auto Run");
  await startWorkspaceAction(page, "Edit");

  await expect(page.locator(`.selected-file[data-file-index="0"]`)).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(`.selected-file[data-file-index="1"]`)).toHaveAttribute("aria-pressed", "false");
});

test("Edit selects the first listed comic when multiple comics are selected", async ({ page }) => {
  await launchApp(page, { secondComic: true });
  await openComics(page, [comicPath, secondComicPath]);
  await startWorkspaceAction(page, "Auto Run");
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await startWorkspaceAction(page, "Edit");

  await expect(page.locator(`.selected-file[data-file-index="0"]`)).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(`.selected-file[data-file-index="1"]`)).toHaveAttribute("aria-pressed", "false");
});

test("Edit returns to a clean empty workspace when the file list is empty", async ({ page }) => {
  await launchApp(page);
  await startWorkspaceAction(page, "Auto Run");
  const nav = page.locator(".desktop-workspace-nav");
  await expect(await workspaceOptionLocator(page, "Edit")).toBeEnabled();
  await startWorkspaceAction(page, "Edit");

  await expect(page.locator(".metadata-empty-state strong")).toHaveText("Choose comics to edit");
  await expect(page.locator(".edit-workspace-layout")).toHaveCount(0);
  await expect(page.locator(".selected-file-row")).toHaveCount(0);
});

async function launchApp(page, options = {}) {
  const state = {
    settings: {
      auto_repair: false,
      rename_format: "{series} #{issue} ({year})",
      issue_padding: 3,
      volume_padding: 2,
      identify_result_layout: "grid",
      comicvine_search_include_title: true,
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
    let body = null;
    if (method !== "GET") {
      try { body = request.postDataJSON(); } catch { /* Multipart cover uploads are not JSON. */ }
    }
    state.requests.push({ method, pathname, search: url.search, body });

    const json = (payload, status = 200) => route.fulfill({
      status,
      contentType: "application/json",
      body: JSON.stringify(payload),
    });

    if (pathname === "/api/comics/metadata-fields") {
      const makeFields = (group, fields) => fields.map(([field, label, control = "text", multiline = false, options = []]) => ({
        field, label, group, xml_tag: field, control, multiline, editable: true, bulk_editable: true, ...(options.length ? { options } : {}),
      }));
      const groups = [
        { name: "Issue", bulk_title: "Issue", fields: makeFields("Issue", [["series","Series"],["issue_number","Issue number"],["title","Issue title"],["volume","Volume"],["count","Series issue count"],["publisher","Publisher"],["imprint","Imprint"],["year","Year"],["month","Month"],["day","Day"],["format","Format","select",false,["Annual","Graphic Novel"]],["language","Language (ISO)"],["age_rating","Age rating","select",false,["Unknown","Teen"]],["alternate_series","Alternate series"],["alternate_number","Alternate number"],["alternate_count","Alternate count"]]) },
        { name: "Credits", bulk_title: "Credits", fields: makeFields("Credits", [["writer","Writer"],["penciller","Penciller"],["inker","Inker"],["colorist","Colorist"],["letterer","Letterer"],["cover_artist","Cover artist"],["editor","Editor"]]) },
        { name: "Story & Content", bulk_title: "Story & Content", fields: makeFields("Story & Content", [["summary","Summary","richtext",true],["genre","Genre"],["characters","Characters"],["teams","Teams"],["locations","Locations"],["story_arc","Story arc"],["series_group","Series group"],["main_character_or_team","Main character or team"],["review","Review","textarea",true]]) },
        { name: "Notes & Sources", bulk_title: "Notes & Sources", fields: makeFields("Notes & Sources", [["notes","Notes","textarea",true],["web","Web URL"],["community_rating","Community rating (0 to 5)"]]) },
        { name: "Technical & Pages", bulk_title: "Technical", fields: makeFields("Technical & Pages", [["black_and_white","Black and white","select",false,["Unknown","No","Yes"]],["manga","Manga","select",false,["Unknown","No","Yes","YesAndRightToLeft"]],["scan_information","Scan information","textarea",true]]) },
      ];
      const bulk_groups = groups.map(group => ({ title: group.bulk_title, fields: group.fields }));
      const editor_groups = [groups[0], groups[1], groups[2], groups[4], groups[3]];
      return json({ schema_version: "2.0", groups: editor_groups, bulk_groups, fields: [...groups.flatMap(group => group.fields), { field: "official_series", label: "Official series name", group: "Series identity", xml_tag: "OfficialSeries", control: "text", multiline: false, editable: true, bulk_editable: false, comicforge_extension: true }], page_types: ["FrontCover","InnerCover","Roundup","Story","Advertisement","Editorial","Letters","Preview","BackCover","Other","Deleted"], options: { format: ["Annual","Graphic Novel"], age_rating: ["Unknown","Teen"], black_and_white: ["Unknown","No","Yes"], manga: ["Unknown","No","Yes","YesAndRightToLeft"] } });
    }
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
    if (pathname === "/api/jobs" && method === "POST" && options.autoRunCompleted) {
      return json({ job_id: "browser-test-job" });
    }
    if (pathname === "/api/jobs/browser-test-job/updates" && options.autoRunCompleted) {
      const status = options.autoRunRetried ? "running" : options.autoRunStatus ?? "unmatched";
      return json({
        job: { id: "browser-test-job", status: options.autoRunRetried ? "running" : "completed", options: { dry_run: false, remove_completed_from_selection: false } },
        items: [{ id: 1, path: comicPath, status, ...(status === "failed" ? { error: "Mock processing failure." } : {}) }],
        events: [],
        next_after_id: 0,
        has_more: false,
        reset_required: false,
      });
    }
    if (pathname === "/api/jobs/browser-test-job/items/1/retry" && method === "POST" && options.autoRunCompleted) {
      options.autoRunRetried = true;
      return json({ status: "queued" });
    }
    if (pathname === "/api/jobs/browser-test-job" && method === "GET" && options.autoRunCompleted) {
      return json({
        job: { id: "browser-test-job", status: "queued", options: { dry_run: false, remove_completed_from_selection: false } },
        items: [{ id: 1, path: comicPath, status: "pending" }],
        events: [],
        last_event_id: 0,
        next_after_id: 0,
        has_more: false,
        reset_required: false,
      });
    }
    if (pathname === "/api/jobs" && method === "POST" && options.autoRunRunning) {
      return json({ job_id: "active-test-job" });
    }
    if (pathname === "/api/jobs/active-test-job/updates" && options.autoRunRunning) {
      return json({
        job: { id: "active-test-job", status: "running", options: { dry_run: false, remove_completed_from_selection: false } },
        items: [{ id: 1, path: comicPath, status: "running" }],
        events: [
          { id: 1, event_type: "item_started", payload: { item_id: 1 } },
          { id: 2, event_type: "item_activity", payload: { item_id: 1, message: "Series candidates retrieved" } },
          { id: 3, event_type: "item_activity", payload: { item_id: 1, message: "Series matched" } },
          { id: 4, event_type: "item_activity", payload: { item_id: 1, message: "Issue candidates compared" } },
          { id: 5, event_type: "item_activity", payload: { item_id: 1, message: "Checking cover evidence" } },
          { id: 6, event_type: "item_activity", payload: { item_id: 1, message: "Previous comic saved successfully" } },
        ],
        next_after_id: 6,
        has_more: false,
        reset_required: false,
      });
    }
    if (pathname === "/api/jobs" && method === "GET" && options.autoRunHistory) {
      return json({ jobs: options.autoRunHistory.jobs });
    }
    if (pathname === "/api/jobs/activity-history-job" && method === "GET" && options.autoRunHistory) {
      return json(options.autoRunHistory.snapshot);
    }
    if (pathname === "/api/jobs/activity-history-job/items/3/retry" && method === "POST" && options.autoRunHistory) {
      options.autoRunHistory.snapshot.job.status = "queued";
      options.autoRunHistory.snapshot.items = options.autoRunHistory.snapshot.items.map((item) =>
        item.id === 3 ? { ...item, status: "pending", error: undefined } : item
      );
      options.autoRunHistory.jobs = options.autoRunHistory.jobs.map((job) => ({
        ...job,
        status: "queued",
        failed_item_count: 0,
        pending_items: 1,
        updated_at: new Date().toISOString(),
      }));
      return json({ status: "queued" });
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
      const requestedPath = url.searchParams.get("path") ?? ".";
      const entries = options.directoryInspection
        ? requestedPath === "."
          ? [{ name: "Y The Last Man", path: "Y The Last Man", kind: "directory" }]
          : [{ name: "Issue 001.cbz", path: "Y The Last Man/Issue 001.cbz", kind: "file", size_bytes: 1024 }]
        : options.moveFolderPicker && requestedPath === "."
          ? [
            { name: "Batman", path: "Batman", kind: "directory" },
            { name: "Custom", path: "Custom", kind: "directory" },
            { name: comicPath, path: comicPath, kind: "file", size_bytes: 1024 },
            ...(options.secondComic ? [{ name: secondComicPath, path: secondComicPath, kind: "file", size_bytes: 1024 }] : []),
          ]
          : [
            { name: comicPath, path: comicPath, kind: "file", size_bytes: 1024 },
            ...(options.secondComic ? [{ name: secondComicPath, path: secondComicPath, kind: "file", size_bytes: 1024 }] : []),
          ];
      const currentEntries = options.directoryEntries?.[requestedPath];
      const visibleEntries = currentEntries ?? entries;
      return json({
        path: requestedPath,
        parent: requestedPath === "." ? null : ".",
        session_id: "browser-test-session",
        entries: visibleEntries,
        offset: Number(url.searchParams.get("offset") ?? 0),
        limit: 200,
        total: visibleEntries.length,
        has_more: false,
        truncated: false,
      });
    }
    if (pathname === "/api/comics/discover-folder" && options.directoryInspection) {
      return json({
        path: "Y The Last Man",
        recursive: false,
        session_id: "browser-discovery-session",
        offset: 0,
        limit: 500,
        total: 1,
        paths: ["Y The Last Man/Issue 001.cbz"],
        has_more: false,
      });
    }
    if (pathname === "/api/comics/inspect-mapped") {
      if (options.inspectMappedNonJson) {
        return route.fulfill({
          status: 502,
          contentType: "text/html",
          body: "<!doctype html><html><body>upstream inspection failure</body></html>",
        });
      }
      return json({
        results: (body?.paths ?? []).map((path) => options.inspectionErrors?.[path]
          ? { path, ok: false, error: options.inspectionErrors[path] }
          : { path, ok: true, inspection: structuredClone(options.inspection ?? inspection) }),
      });
    }
    if (pathname === "/api/providers/comicvine/search") {
      return json(options.seriesSearchResponse ?? { candidates: [] });
    }
    if (pathname === "/api/providers/comicvine/issues") {
      const response = typeof options.issueSearchResponse === "function"
        ? options.issueSearchResponse(body)
        : options.issueSearchResponse ?? { candidates: [] };
      return json(response);
    }
    if (pathname === "/api/providers/comicvine/issue-metadata") {
      const response = typeof options.issueMetadataResponse === "function"
        ? options.issueMetadataResponse(body)
        : options.issueMetadataResponse ?? { metadata: {} };
      return json(response);
    }
    if (pathname === "/api/providers/comicvine/cross-volume") {
      return json(options.crossVolumeSearchResponse ?? {
        candidate_count: 0,
        cross_volume_selection: null,
        searched: false,
      });
    }
    if (pathname === "/api/comics/metadata-comparison" && method === "POST") {
      const updates = body?.updates ?? {};
      const filenameFields = body?.filename_derived_fields ?? [];
      return json({
        changed_fields: Object.keys(updates),
        has_changes: Object.keys(updates).length > 0,
        filename_fields_to_write: filenameFields,
        needs_filename_fields_saved: filenameFields.length > 0,
      });
    }
    if (pathname === "/api/comics/save-metadata-with-cover" && method === "POST") {
      const result = options.saveMetadataWithCoverResult ?? {
        path: comicPath,
        cover_replaced: true,
        xml_action: "updated",
        write_method: "CBZ copy-and-patch",
        write_priority: "Preferred",
        inspection: structuredClone(inspection),
      };
      return route.fulfill({
        status: 200,
        contentType: "application/x-ndjson",
        body: JSON.stringify({ type: "complete", data: result }) + "\n",
      });
    }
    if (pathname === "/api/comics/save-metadata" && method === "POST") {
      const result = options.saveMetadataResult ?? {
        path: comicPath,
        xml_action: "updated",
        write_method: "CBZ copy-and-patch",
        write_priority: "Preferred",
        inspection: structuredClone(inspection),
      };
      if (options.pendingMetadataJson) return json(result);
      return route.fulfill({
        status: 200,
        contentType: "application/x-ndjson",
        body: `${JSON.stringify({ type: "complete", data: result })}\n`,
      });
    }
    if (pathname === "/api/comics/rename-preview") {
      return json({
        results: (body?.paths ?? []).map((path) => ({
          path,
          old_name: path.split("/").pop(),
          new_name: (body?.filename_overrides?.[path] ?? "Batman #001 (2024)") + ".cbz",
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
          path: (body?.filename_overrides?.[path] ?? "Batman #001 (2024)") + ".cbz",
        })),
      });
    }
    if (pathname === "/api/comics/move-preview") {
      return json({
        results: (body?.paths ?? []).map((path) => {
          const rememberedDestination = options.moveRememberedDestination ?? null;
          const destination = body?.destinations?.[path] ?? rememberedDestination;
          const filename = path.split("/").pop();
          return {
            path,
            old_name: filename,
            series: options.moveSeriesByPath?.[path] ?? "Batman",
            remembered_destination: rememberedDestination,
            destination,
            new_path: destination ? `${destination}/${filename}` : null,
            ok: Boolean(destination),
            unchanged: false,
            error: destination ? null : "Choose a destination folder.",
          };
        }),
      });
    }
    if (pathname === "/api/comics/move") {
      return json({
        ok: true,
        moved: (body?.paths ?? []).map((path) => ({
          old_path: path,
          path: `Batman/${path.split("/").pop()}`,
        })),
        unchanged: [],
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


test("file selection heading follows the active single-file or multi-file workspace", async ({ page }) => {
  await launchApp(page);
  const selectionHeading = page.locator(".selected-files-heading h2");
  await expect(selectionHeading).toHaveText("Select File for Edit");
  await expect(page.locator(".metadata-empty-state strong")).toHaveText("Choose comics to edit");

  await startWorkspaceAction(page, "Auto Run");
  await expect(selectionHeading).toHaveText("Select Files for Action");
});

test("comic selection rows show lazy cover previews and inspected metadata", async ({ page }) => {
  await launchApp(page);
  await openComic(page);

  const row = page.locator(".selected-file-row").filter({ hasText: comicPath });
  await expect(row.locator(".selected-file-copy strong")).toHaveText(comicPath);
  await expect(row.locator(".selected-file-copy small")).toHaveText("Batman · #1 · 2024");

  const cover = row.locator(".selected-file-thumbnail img");
  await expect(cover).toHaveAttribute("loading", "lazy");
  await expect.poll(() => cover.evaluate((image) => image.complete && image.naturalWidth > 0)).toBe(true);
  await expect(cover).toHaveAttribute("src", new RegExp("/api/comics/cover-preview\\?path="));
});


test("Edit workspace places the cover preview beside the metadata editor and removes the duplicate summary", async ({ page }) => {
  await launchApp(page);
  await openComic(page);

  const layout = page.locator(".edit-workspace-layout");
  const cover = layout.locator(".edit-comic-identity");
  const editor = layout.locator(".edit-metadata-content");
  const shell = page.locator('.workspace-shell[data-workspace-id="edit"]');
  await expect(shell).toBeVisible();
  await expect(shell.locator(".workspace-shell__panel")).toHaveCount(1);
  await expect(shell.locator(".workspace-shell__navigation")).toHaveCount(0);
  await expect(shell.locator(".workspace-shell__header .detail-heading")).toBeVisible();
  await expect(page.locator(".detail-heading .eyebrow")).toHaveText("COMIC EDITING");
  await expect(layout.locator(".detail-facts")).toHaveCount(0);
  await expect(cover).toBeVisible();
  await expect(editor).toBeVisible();
  await expect(layout.locator(".edit-comic-title")).toHaveText("Batman #1");
  await expect(layout.locator(".edit-source-legend")).toBeVisible();

  const coverBounds = await cover.boundingBox();
  const editorBounds = await editor.boundingBox();
  expect(coverBounds).not.toBeNull();
  expect(editorBounds).not.toBeNull();
  expect(Math.abs(editorBounds.y - coverBounds.y)).toBeLessThan(80);
  expect(editorBounds.x).toBeGreaterThan(coverBounds.x + coverBounds.width - 1);

  await expect(editor.locator(".edit-group-nav button")).toHaveText([
    "Issue",
    "Credits",
    "Story & Content",
    "Notes & Sources",
    "Technical & Pages",
  ]);
  const fieldGrid = editor.locator('.edit-group-content:not([hidden]) .edit-metadata-fields');
  await expect.poll(() => fieldGrid.evaluate((element) =>
    getComputedStyle(element).gridTemplateColumns.trim().split(" ").filter(Boolean).length
  )).toBe(2);

  const groupTabs = editor.getByRole("tablist", { name: "Metadata groups" });
  const issueTab = groupTabs.getByRole("tab", { name: "Issue", exact: true });
  const creditsTab = groupTabs.getByRole("tab", { name: "Credits", exact: true });
  await issueTab.focus();
  await issueTab.press("ArrowRight");
  await expect(creditsTab).toHaveAttribute("aria-selected", "true");
  await expect(creditsTab).toBeFocused();
  await creditsTab.press("End");
  await expect(groupTabs.getByRole("tab", { name: "Technical & Pages", exact: true })).toHaveAttribute("aria-selected", "true");
  await shell.locator(".workspace-shell__panel-content").evaluate((element) => {
    element.style.width = "560px";
    element.style.flex = "0 0 560px";
  });
  await expect.poll(() => layout.evaluate((element) =>
    getComputedStyle(element).gridTemplateColumns.trim().split(" ").filter(Boolean).length
  )).toBe(1);
  const activeFieldGrid = editor.locator('.edit-group-content:not([hidden]) .edit-metadata-fields');
  await expect.poll(() => activeFieldGrid.evaluate((element) =>
    getComputedStyle(element).gridTemplateColumns.trim().split(" ").filter(Boolean).length
  )).toBe(1);
});


test("Edit workspace header does not repeat comic series, issue, publisher, or year", async ({ page }) => {
  await launchApp(page);
  await openComic(page);

  const heading = page.locator(".detail-heading");
  await expect(heading.locator(".eyebrow")).toHaveText("COMIC EDITING");
  await expect(heading.locator("h2")).toHaveText("Edit Workspace");
  await expect(heading.locator(".detail-heading-subtitle")).toHaveCount(0);
  const workspace = page.locator('.workspace-shell[data-workspace-id="edit"]');
  await expect(workspace).toBeVisible();
  await expect(workspace.locator(".workspace-shell__panel")).toHaveCount(1);
  await expect(workspace.locator(".workspace-shell__navigation")).toHaveCount(0);
  await expect(page.locator(".edit-metadata-content")).toBeVisible();
});

test("desktop keeps file selection beside the workspace without a drawer handle", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await launchApp(page);
  await openComic(page);

  await expect(page.locator(".selected-files-panel")).toBeVisible();
  await expect(page.getByRole("button", { name: "Open file selection" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Close file selection" })).toHaveCount(0);
  const files = await page.locator(".selected-files-panel").boundingBox();
  const workspace = await page.locator(".metadata-panel").boundingBox();
  expect(files).not.toBeNull();
  expect(workspace).not.toBeNull();
  expect(workspace.x).toBeGreaterThan(files.x + files.width);
});

test("mobile file selection opens as a left overlay drawer with an edge handle", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page);

  const panel = page.locator(".selected-files-panel");
  const handle = page.locator(".mobile-file-drawer-handle");
  const backdrop = page.locator(".mobile-file-drawer-backdrop");
  await expect(panel).toBeHidden();
  await expect(handle).toBeVisible();
  await expect(backdrop).toHaveCount(0);

  await handle.click();
  await expect(panel).toBeVisible();
  await expect(backdrop).toBeVisible();
  await expect(handle).toBeVisible();
  await expect(handle).toHaveAttribute("aria-label", "Close file selection");
  await expect(page.locator(".metadata-panel")).toBeVisible();
  await expect.poll(async () => (await panel.boundingBox())?.x).toBe(0);
  const panelBounds = await panel.boundingBox();
  expect(panelBounds).not.toBeNull();
  expect(panelBounds.width).toBeLessThanOrEqual(360);
  expect(panelBounds.width).toBeGreaterThan(300);

  await backdrop.click({ position: { x: 380, y: 420 } });
  await expect(panel).toBeHidden();
  await expect(handle).toBeVisible();
  await expect(handle).toHaveAttribute("aria-label", "Open file selection");

  await handle.click();
  await panel.evaluate((element) => {
    const start = new Touch({ identifier: 1, target: element, clientX: 220, clientY: 420 });
    const end = new Touch({ identifier: 1, target: element, clientX: 120, clientY: 425 });
    element.dispatchEvent(new TouchEvent("touchstart", { bubbles: true, touches: [start], changedTouches: [start] }));
    element.dispatchEvent(new TouchEvent("touchend", { bubbles: true, touches: [], changedTouches: [end] }));
  });
  await expect(panel).toBeHidden();
  await expect(handle).toBeVisible();
});

test("mobile Edit keeps the cover and metadata in one section without the duplicate summary", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page);
  await openComic(page);

  const shell = page.locator('.workspace-shell[data-workspace-id="edit"]');
  await expect(shell).toBeVisible();
  await expect(shell.locator(".workspace-shell__panel")).toHaveCount(1);
  await expect(shell.locator(".workspace-shell__navigation")).toHaveCount(0);
  const layout = page.locator(".edit-workspace-layout");
  await expect(layout.locator(".detail-facts")).toHaveCount(0);
  await expect(layout.locator(".edit-comic-identity")).toBeVisible();
  await expect(layout.locator(".edit-metadata-content")).toBeVisible();
  const coverBounds = await layout.locator(".edit-comic-identity").boundingBox();
  const editorBounds = await layout.locator(".edit-metadata-content").boundingBox();
  expect(coverBounds).not.toBeNull();
  expect(editorBounds).not.toBeNull();
  expect(editorBounds.y).toBeGreaterThan(coverBounds.y + coverBounds.height - 1);
});

test("mobile drawer opens and closes with horizontal swipes", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page);
  await expect(page.locator(".selected-files-panel")).toBeHidden();

  await page.locator(".workspace-columns").evaluate((element) => {
    const touch = (x) => new Touch({ identifier: 1, target: element, clientX: x, clientY: 300 });
    element.dispatchEvent(new TouchEvent("touchstart", { bubbles: true, touches: [touch(10)], changedTouches: [touch(10)] }));
    element.dispatchEvent(new TouchEvent("touchend", { bubbles: true, touches: [], changedTouches: [touch(110)] }));
  });
  await expect(page.locator(".mobile-file-drawer-handle")).toHaveAttribute("aria-expanded", "true");
  await expect(page.locator(".selected-files-panel")).toBeVisible();

  await page.locator(".workspace-columns").evaluate((element) => {
    const touch = (x) => new Touch({ identifier: 2, target: element, clientX: x, clientY: 300 });
    element.dispatchEvent(new TouchEvent("touchstart", { bubbles: true, touches: [touch(140)], changedTouches: [touch(140)] }));
    element.dispatchEvent(new TouchEvent("touchend", { bubbles: true, touches: [], changedTouches: [touch(30)] }));
  });
  await expect(page.locator(".mobile-file-drawer-handle")).toHaveAttribute("aria-expanded", "false");
  await expect(page.locator(".selected-files-panel")).toBeHidden();
});

test("mobile Edit preserves swipe-to-next-comic inside its one-panel shell", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page, { secondComic: true });
  await openComics(page, [comicPath, secondComicPath]);

  const firstRow = page.locator(".selected-file-row").filter({ hasText: comicPath });
  const secondRow = page.locator(".selected-file-row").filter({ hasText: secondComicPath });
  await expect(firstRow).toHaveClass(/active/);

  const layout = page.locator(".edit-workspace-layout");
  await layout.evaluate((element) => {
    const start = new Touch({ identifier: 31, target: element, clientX: 280, clientY: 400 });
    const end = new Touch({ identifier: 31, target: element, clientX: 145, clientY: 402 });
    element.dispatchEvent(new TouchEvent("touchstart", { bubbles: true, touches: [start], changedTouches: [start] }));
    element.dispatchEvent(new TouchEvent("touchend", { bubbles: true, touches: [], changedTouches: [end] }));
  });

  await expect(secondRow).toHaveClass(/active/);
});

test("mobile Edit-first navigation keeps Open files and Open dir actions visible and usable", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page);
  await expect(page.locator(".selected-files-panel")).toBeHidden();
  await expect(page.getByRole("button", { name: "Open file selection" })).toHaveAttribute("aria-expanded", "false");
  await expect(page.locator(".mobile-bottom-nav").getByRole("button", { name: "Back", exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "Open file selection" }).click();
  await expect(page.locator(".selected-files-heading h2")).toHaveText("Select File for Edit");

  const openFiles = page.getByRole("button", { name: "Open files", exact: true });
  const openDirectory = page.getByRole("button", { name: "Open dir", exact: true });
  await expect(openFiles).toBeVisible();
  await expect(openDirectory).toBeVisible();

  await openFiles.click();
  await expect(page.getByRole("dialog", { name: "Open files" })).toBeVisible();
  await page.getByRole("button", { name: "Close file picker" }).click();

  await openDirectory.click();
  await expect(page.getByRole("dialog", { name: "Open directory" })).toBeVisible();
});

test("Open Files reopens and refreshes the root directory from a fresh snapshot", async ({ page }) => {
  const options = {
    directoryEntries: {
      ".": [{ name: "First.cbz", path: "First.cbz", kind: "file", size_bytes: 10 }],
    },
  };
  const state = await launchApp(page, options);

  await ensureFileDrawerOpen(page);
  await page.getByRole("button", { name: "Open files" }).click();
  const picker = page.getByRole("dialog", { name: "Open files" });
  await expect(picker.getByText("First.cbz")).toBeVisible();
  await picker.getByRole("button", { name: "Close file picker" }).click();

  options.directoryEntries["."] = [
    { name: "Second.cbz", path: "Second.cbz", kind: "file", size_bytes: 20 },
  ];
  await page.getByRole("button", { name: "Open files" }).click();
  await expect(picker.getByText("Second.cbz")).toBeVisible();
  await expect(picker.getByText("First.cbz")).toHaveCount(0);

  options.directoryEntries["."] = [
    { name: "Third.cbz", path: "Third.cbz", kind: "file", size_bytes: 30 },
  ];
  await picker.getByRole("button", { name: "Refresh" }).click();
  await expect(picker.getByText("Third.cbz")).toBeVisible();
  await expect(picker.getByText("Second.cbz")).toHaveCount(0);

  const browseRequests = state.requests.filter((request) => request.pathname === "/api/files");
  expect(browseRequests).toHaveLength(3);
  for (const request of browseRequests) {
    expect(new URLSearchParams(request.search).has("session_id")).toBe(false);
  }
});

test("Auto Run uses configuration and activity panels without duplicating selected comics", async ({ page }) => {
  const state = await launchApp(page, { autoRunCompleted: true });
  await openComic(page);
  await startWorkspaceAction(page, "Auto Run");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const autoRun = page.getByRole("region", { name: "Auto Run Workspace" });
  await expect(autoRun.getByText("Run configuration", { exact: true })).toBeVisible();
  await expect(autoRun.locator(".workspace-shell")).toBeVisible();
  await expect(autoRun.locator('[data-workspace-panel-id="autorun-panel-current-identification"]')).toBeVisible();
  await expect(autoRun.locator('[data-workspace-panel-id="autorun-panel-activity"]')).toBeVisible();
  await expect(autoRun.getByRole("heading", { name: "Current Comic Activity" })).toBeVisible();
  await expect(autoRun.getByText("1 selected comic(s)", { exact: true })).toBeVisible();
  await expect(autoRun.locator(".auto-run-file-column")).toHaveCount(0);
  await expect(autoRun.locator(".auto-run-file-row")).toHaveCount(0);
  await expect(autoRun.getByText(comicPath, { exact: true })).toHaveCount(0);
  await clickWorkspaceOption(page, "Start");

  await expect(autoRun.locator(".auto-run-summary")).toBeVisible();
  await expect(autoRun.getByRole("progressbar")).toHaveCount(0);
  await expect(autoRun.getByText(/completed · \d+%/)).toHaveCount(0);
  await expect(autoRun.locator(".workspace-panel")).toHaveCount(2);
  await expect(autoRun.locator(".workspace-panel-heading")).toHaveCount(2);
  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/jobs"
      && request.body?.items?.[0]?.path === comicPath
      && request.body?.options?.dry_run === false
  )).toBe(true);
});

test("Auto Run completed Activity panel can retry a failed comic", async ({ page }) => {
  await launchApp(page, { autoRunCompleted: true, autoRunStatus: "failed" });
  await openComic(page);
  await startWorkspaceAction(page, "Auto Run");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await clickWorkspaceOption(page, "Start");

  const autoRun = page.getByRole("region", { name: "Auto Run Workspace" });
  const failedList = autoRun.locator(".auto-run-failed-list");
  await expect(failedList).toBeVisible();
  await expect(failedList.getByText("Mock processing failure.")).toBeVisible();
  page.on("dialog", (dialog) => dialog.accept());
  await failedList.getByRole("button", { name: "Retry" }).click();

  await expect(autoRun.locator(".auto-run-running-state")).toHaveText("Running");
  await expectWorkspaceNavigationLock(page, true);
});

test("Auto Run running view focuses on the current comic and keeps workspace navigation locked", async ({ page }) => {
  await launchApp(page, { autoRunRunning: true });
  await openComic(page);
  await startWorkspaceAction(page, "Auto Run");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await clickWorkspaceOption(page, "Start");

  const autoRun = page.getByRole("region", { name: "Auto Run Workspace" });
  await expect(autoRun).toBeVisible();
  await expect(autoRun.locator(".auto-run-running-state")).toHaveText("Running");
  await expect(autoRun.getByText("Current Comic", { exact: true })).toBeVisible();
  const currentFileName = comicPath.split(/[\\/]/).pop();
  await expect(autoRun.locator(".auto-run-current-comic").getByRole("heading", { name: currentFileName })).toBeVisible();
  await expect(autoRun.locator(".auto-run-activity-summary").getByText(currentFileName, { exact: true })).toBeVisible();
  await expect(autoRun.locator(".auto-run-current-comic").getByText("Series matched", { exact: true })).toBeVisible();
  await expect(autoRun.getByText("Checking issues", { exact: true })).toBeVisible();
  await expect(autoRun.getByRole("heading", { name: "Identification Stages" })).toBeVisible();
  await expect(autoRun.locator(".auto-run-running-stage")).toHaveCount(3);
  await expect(autoRun.getByText("Done", { exact: true })).toBeVisible();
  await expect(autoRun.getByText("In Progress", { exact: true })).toBeVisible();
  await expect(autoRun.getByText("Pending", { exact: true })).toBeVisible();
  await expect(autoRun.locator(".auto-run-running-stage").filter({ hasText: "Compare & Save" })).toContainText("Pending");
  await expect(autoRun.getByRole("heading", { name: "Current Comic Activity" })).toBeVisible();
  await expect(autoRun.getByText("Checking cover evidence", { exact: true })).toBeVisible();
  await expect(autoRun.getByText("Previous comic saved successfully", { exact: true })).toBeVisible();
  await expect(autoRun.getByText("Run configuration", { exact: true })).toHaveCount(0);
  await expect(autoRun.getByRole("progressbar")).toHaveCount(0);
  await expect(autoRun.getByText(/completed · \d+%/)).toHaveCount(0);
  await expect(autoRun.locator(".workspace-shell")).toHaveAttribute("data-layout", "wide");
  await expect(autoRun.getByRole("tablist")).toHaveCount(0);
  await expect(autoRun.locator('[data-workspace-panel-id="autorun-panel-current-identification"]')).toBeVisible();
  await expect(autoRun.locator('[data-workspace-panel-id="autorun-panel-activity"]')).toBeVisible();
  await expectWorkspaceNavigationLock(page, true);
});

test("Auto Run active workspace uses narrow shared panel navigation", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page, { autoRunRunning: true });
  await openComic(page);
  await startWorkspaceAction(page, "Auto Run");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await clickWorkspaceOption(page, "Start");
  await page.locator(".mobile-file-drawer-handle.is-open").click();

  const autoRun = page.getByRole("region", { name: "Auto Run Workspace" });
  const shell = autoRun.locator(".workspace-shell");
  const currentPanel = shell.locator('[data-workspace-panel-id="autorun-panel-current-identification"]');
  const activityPanel = shell.locator('[data-workspace-panel-id="autorun-panel-activity"]');
  await expect(shell).toHaveAttribute("data-layout", "narrow");
  await expect(autoRun.getByRole("tablist")).toBeVisible();
  await expect(currentPanel).toBeVisible();
  await expect(activityPanel).toBeHidden();
  await expect(currentPanel.getByText("Current Comic", { exact: true })).toBeVisible();
  await expect(currentPanel.getByRole("heading", { name: "Identification Stages" })).toBeVisible();

  await autoRun.getByRole("tab", { name: /Activity/ }).click();
  await expect(activityPanel).toBeVisible();
  await expect(currentPanel).toBeHidden();
  await expect(activityPanel.getByRole("heading", { name: "Current Comic Activity" })).toBeVisible();
  await expect(autoRun.getByRole("heading", { name: "Auto Run Workspace" })).toBeVisible();
  await expectWorkspaceNavigationLock(page, true);
});

test("Auto Run status labels are cleared when leaving its workspace", async ({ page }) => {
  await launchApp(page, { autoRunCompleted: true });
  await openComic(page);
  await startWorkspaceAction(page, "Auto Run");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const autoRun = page.getByRole("region", { name: "Auto Run Workspace" });
  await expect(autoRun).toBeVisible();
  await clickWorkspaceOption(page, "Start");

  const fileRow = page.locator(".selected-file-row").filter({ hasText: comicPath });
  const statusLabel = fileRow.locator(".auto-run-file-status");
  await expect(statusLabel).toHaveText("Unmatched");
  await expect(statusLabel).toHaveCSS("max-width", "none");
  await expect(statusLabel).toHaveCSS("overflow", "visible");
  await expect(statusLabel).toHaveCSS("text-overflow", "clip");
  await expect(statusLabel).toHaveCSS("white-space", "nowrap");

  await startWorkspaceAction(page, "Edit");
  await expect(fileRow.locator(".auto-run-file-status")).toHaveCount(0);
});

test("Selected Files status labels stay separate from inspection checkmarks on desktop and mobile", async ({ page }) => {
  const assertRowLayout = async (testPage, width) => {
    await testPage.setViewportSize({ width, height: 844 });
    await launchApp(testPage, { autoRunCompleted: true, autoRunStatus: "unchanged" });
    await openComic(testPage);
    await startWorkspaceAction(testPage, "Auto Run");
    await ensureFileDrawerOpen(testPage);
    await testPage.locator(".selected-file").filter({ hasText: comicPath }).click();
    await clickWorkspaceOption(testPage, "Start");

    const row = testPage.locator(".selected-file-row").filter({ hasText: comicPath });
    const statusLabel = row.locator(".auto-run-file-status");
    const checkmark = row.locator(".file-valid");
    await expect(statusLabel).toHaveText("Unchanged");
    await expect(statusLabel).toHaveCSS("max-width", "none");
    await expect(statusLabel).toHaveCSS("overflow", "visible");
    await expect(statusLabel).toHaveCSS("white-space", "nowrap");
    await expect(checkmark).toBeVisible();
    await expect(row.locator('.selected-file input[type="checkbox"]')).toHaveCount(0);

    const statusBounds = await statusLabel.boundingBox();
    const checkmarkBounds = await checkmark.boundingBox();
    const buttonBounds = await row.locator(".selected-file").boundingBox();
    expect(statusBounds).not.toBeNull();
    expect(checkmarkBounds).not.toBeNull();
    expect(buttonBounds).not.toBeNull();
    expect(statusBounds.x + statusBounds.width).toBeLessThanOrEqual(checkmarkBounds.x);
    expect(checkmarkBounds.x + checkmarkBounds.width).toBeLessThanOrEqual(buttonBounds.x + buttonBounds.width);
  };

  await assertRowLayout(page, 1280);
  const mobilePage = await page.context().newPage();
  try {
    await assertRowLayout(mobilePage, 390);
  } finally {
    await mobilePage.close();
  }
});

test("Replace Cover accepts modal-wide paste without focus and preserves browse and drag-and-drop", async ({ page }) => {
  await launchApp(page);
  await openComic(page);
  await startWorkspaceAction(page, "Edit");
  await page.getByRole("tab", { name: "Technical & Pages" }).click();
  await page.getByRole("button", { name: "Replace Cover" }).click();
  const modal = page.getByRole("dialog", { name: "Replace Cover" });
  await expect(modal).toBeVisible();
  await expect(modal.getByRole("button", { name: "Done" })).toHaveCount(0);
  await expect(modal.getByAltText("Current comic cover")).toBeVisible();
  const imageBytes = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jXioAAAAASUVORK5CYII=", "base64");
  const [chooser] = await Promise.all([page.waitForEvent("filechooser"), modal.getByRole("button", { name: "Browse Image" }).click()]);
  await chooser.setFiles({ name: "replacement.png", mimeType: "image/png", buffer: imageBytes });
  await expect(modal.getByAltText("Selected replacement cover")).toBeVisible();
  const coverActionRow = page.locator(".metadata-cover-action");
  await expect(coverActionRow).toHaveClass(/has-replacement/);
  await modal.getByRole("button", { name: "Close Replace Cover" }).click();
  await expect(modal).not.toBeVisible();
  await page.getByRole("button", { name: "Replace Cover" }).click();
  const reopened = page.getByRole("dialog", { name: "Replace Cover" });
  await expect(reopened.getByAltText("Selected replacement cover")).toBeVisible();
  const dropzone = reopened.getByRole("group", { name: /Drop an image here/ });
  await reopened.getByRole("button", { name: "Remove pending replacement" }).click();
  await expect(reopened.locator(".modal-footer").getByText("No replacement selected")).toBeVisible();
  const unexpectedChooser = page.waitForEvent("filechooser", { timeout: 300 }).then(() => true).catch(() => false);
  const pasteHandled = await page.evaluate(() => {
    const transfer = new DataTransfer();
    transfer.items.add(new File(["pasted immediately"], "pasted-immediately.png", { type: "image/png" }));
    const pasteEvent = new Event("paste", { bubbles: true, cancelable: true });
    Object.defineProperty(pasteEvent, "clipboardData", { value: transfer });
    document.dispatchEvent(pasteEvent);
    return pasteEvent.defaultPrevented;
  });
  expect(await unexpectedChooser).toBe(false);
  expect(pasteHandled).toBe(true);
  await expect(reopened.getByText("Selected: pasted-immediately.png")).toBeVisible();
  await page.evaluate(() => {
    const target = document.querySelector(".replace-cover-dropzone");
    const transfer = new DataTransfer();
    transfer.items.add(new File(["dragged image"], "dragged.png", { type: "image/png" }));
    target.dispatchEvent(new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: transfer }));
  });
  await expect(reopened.getByText("Selected: dragged.png")).toBeVisible();
  await page.evaluate(() => {
    const transfer = new DataTransfer();
    transfer.items.add(new File(["pasted image"], "pasted.png", { type: "image/png" }));
    document.dispatchEvent(new ClipboardEvent("paste", { bubbles: true, cancelable: true, clipboardData: transfer }));
  });
  await expect(reopened.getByText("Selected: pasted.png")).toBeVisible();
  await reopened.getByRole("button", { name: "Remove pending replacement" }).click();
  await expect(reopened.locator(".modal-footer").getByText("No replacement selected")).toBeVisible();
  await expect(reopened.getByAltText("Selected replacement cover")).toHaveCount(0);
  await expect(coverActionRow).not.toHaveClass(/has-replacement/);
  await page.keyboard.press("Escape");
  await expect(reopened).not.toBeVisible();
  await page.evaluate(() => {
    const transfer = new DataTransfer();
    transfer.items.add(new File(["late paste"], "late.png", { type: "image/png" }));
    document.dispatchEvent(new ClipboardEvent("paste", { bubbles: true, cancelable: true, clipboardData: transfer }));
  });
  await expect(coverActionRow).not.toHaveClass(/has-replacement/);
});

test("failed comic inspection keeps the red X visible without a popup or enabling selection", async ({ page }) => {
  const state = await launchApp(page, {
    inspectionErrors: { [comicPath]: "Unexpected inspection error. Check the server logs for details." },
  });

  await page.getByRole("button", { name: "Open files" }).click();
  await page.getByRole("checkbox", { name: comicPath }).check();
  await page.getByRole("button", { name: "Open selected files" }).click();

  const fileRow = page.locator(".selected-file-row").filter({ hasText: comicPath });
  await expect(fileRow.locator(".selected-file")).toBeDisabled();
  const indicator = fileRow.getByRole("img", { name: "Inspection failed" });
  await expect(indicator).toBeVisible();
  await indicator.hover();
  await expect(page.getByRole("dialog", { name: new RegExp("Inspection error") })).toHaveCount(0);
  expect(state.requests.some((request) => request.pathname === "/api/comics/inspect-mapped")).toBe(true);
});

test("saved cover replacement refreshes the workspace cover preview thumbnail and clears pending metadata", async ({ page }) => {
  const savedInspection = structuredClone(inspection);
  savedInspection.metadata.series = "Batman Revised";
  const state = await launchApp(page, {
    secondComic: true,
    saveMetadataWithCoverResult: {
      path: comicPath,
      cover_replaced: true,
      xml_action: "updated",
      write_method: "CBZ copy-and-patch",
      write_priority: "Preferred",
      inspection: savedInspection,
    },
  });
  await openComic(page);
  await startWorkspaceAction(page, "Edit");
  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman Revised");
  await page.getByRole("tab", { name: "Technical & Pages" }).click();

  const coverPreview = page.locator("img.cover-preview.edit-cover-image");
  const originalSrc = await coverPreview.getAttribute("src");
  await page.getByRole("button", { name: "Replace Cover" }).click();
  const modal = page.getByRole("dialog", { name: "Replace Cover" });
  const imageBytes = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jXioAAAAASUVORK5CYII=", "base64");
  const [chooser] = await Promise.all([page.waitForEvent("filechooser"), modal.getByRole("button", { name: "Browse Image" }).click()]);
  await chooser.setFiles({ name: "replacement.png", mimeType: "image/png", buffer: imageBytes });
  await expect(modal.getByAltText("Selected replacement cover")).toBeVisible();
  await modal.getByRole("button", { name: "Close Replace Cover" }).click();

  const coverActionRow = page.locator(".metadata-cover-action");
  await expect(coverActionRow).toHaveClass(/has-replacement/);
  // Save is a canonical Edit navigation option, not a detail-header toolbar action.
  const saveButton = await workspaceOptionLocator(page, "Save");
  await expect(saveButton).toBeEnabled();
  await saveButton.click();
  await expect.poll(() => coverPreview.getAttribute("src")).not.toBe(originalSrc);
  await expect(coverPreview).toHaveAttribute("src", /&v=1$/);
  await expect.poll(() => coverPreview.evaluate((image) => image.naturalWidth)).toBe(2);

  // A successful XML + cover save must clear the old draft before another
  // comic is opened, rather than prompting to save/discard already-saved data.
  await openComic(page, secondComicPath);
  await expect(page.getByRole("dialog", { name: "Unsaved metadata changes" })).toHaveCount(0);
  expect(state.requests.some((request) => request.pathname === "/api/comics/save-metadata-with-cover")).toBe(true);
});

test("individual metadata save locks workspace navigation until the archive write completes", async ({ page }) => {
  const state = await launchApp(page);
  let releaseSave, signalSaveStarted;
  const saveStarted = new Promise((resolve) => { signalSaveStarted = resolve; });
  const saveGate = new Promise((resolve) => { releaseSave = resolve; });
  await page.route("**/api/comics/save-metadata*", async (route) => { signalSaveStarted(); await saveGate; await route.fallback(); });
  await openComic(page);
  await startWorkspaceAction(page, "Edit");
  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman Saved");
  await clickWorkspaceOption(page, "Save");
  await saveStarted;
  const nav = page.getByRole("navigation", { name: "Desktop workspace" });
  for (const label of ["Identify", "Tags", "Save"]) await expect(nav.getByRole("button", { name: label, exact: true })).toBeDisabled();
  await expect(nav.getByRole("button", { name: "Back", exact: true })).toHaveCount(0);
  releaseSave();
  await expect(await workspaceOptionLocator(page, "Identify")).toBeEnabled();
});

test("Edit actions stay disabled during an individual metadata save without an Edit Back button", async ({ page }) => {
  await launchApp(page);
  await openComic(page);
  await page.setViewportSize({ width: 390, height: 844 });
  const nav = page.getByRole("navigation", { name: "Mobile navigation" });
  await expect(await workspaceOptionLocator(page, "Identify")).toBeVisible();

  let releaseSave, signalSaveStarted;
  const saveStarted = new Promise((resolve) => { signalSaveStarted = resolve; });
  const saveGate = new Promise((resolve) => { releaseSave = resolve; });
  await page.route("**/api/comics/save-metadata*", async (route) => { signalSaveStarted(); await saveGate; await route.fallback(); });
  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman Mobile Saved");
  await clickWorkspaceOption(page, "Save");
  await saveStarted;
  await expect(nav.getByRole("button", { name: "Back", exact: true })).toHaveCount(0);
  await expect(await workspaceOptionLocator(page, "Identify")).toBeDisabled();
  releaseSave();
  await expect(await workspaceOptionLocator(page, "Identify")).toBeEnabled();
});

test("Bulk Edit uses five metadata tabs and preserves field selections across tabs", async ({ page }) => {
  await launchApp(page);
  await openComic(page);
  await startWorkspaceAction(page, "Bulk Edit");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const editor = page.getByRole("region", { name: "Bulk Edit Workspace" });
  const tabs = editor.getByRole("tablist", { name: "Bulk edit metadata groups" });
  const issueTab = tabs.getByRole("tab", { name: "Issue", exact: true });
  await expect(tabs.getByRole("tab")).toHaveCount(5);
  await expect(issueTab).toHaveAttribute("aria-selected", "true");
  await expect(editor.locator(".bulk-edit-field").filter({ hasText: "Issue title" })).toBeVisible();
  await expect(editor.locator(".bulk-edit-field").filter({ hasText: "Writer" })).toHaveCount(0);

  const issueTitle = editor.locator(".bulk-edit-field").filter({ hasText: "Issue title" });
  await issueTitle.locator('input[type="checkbox"]').check();
  await issueTitle.locator('input:not([type="checkbox"])').fill("Preserved across tabs");

  await tabs.getByRole("tab", { name: "Credits", exact: true }).click();
  await expect(tabs.getByRole("tab", { name: "Credits", exact: true })).toHaveAttribute("aria-selected", "true");
  await expect(editor.locator(".bulk-edit-field").filter({ hasText: "Writer" })).toBeVisible();
  await expect(editor.locator(".bulk-edit-field").filter({ hasText: "Issue title" })).toHaveCount(0);

  await tabs.getByRole("tab", { name: "Story & Content", exact: true }).click();
  await expect(editor.locator(".bulk-edit-field").filter({ hasText: "Summary" })).toBeVisible();
  await tabs.getByRole("tab", { name: "Notes & Sources", exact: true }).click();
  await expect(editor.locator(".bulk-edit-field").filter({ hasText: "Notes" })).toBeVisible();
  await tabs.getByRole("tab", { name: "Technical", exact: true }).click();
  await expect(editor.locator(".bulk-edit-field").filter({ hasText: "Black and white" })).toBeVisible();

  await issueTab.click();
  await expect(issueTitle.locator('input:not([type="checkbox"])')).toHaveValue("Preserved across tabs");
  await expect(issueTitle.locator('input[type="checkbox"]')).toBeChecked();
});

test("Bulk Edit locks workspace navigation during its archive writes", async ({ page }) => {
  await launchApp(page);
  let releaseSave, signalSaveStarted;
  const saveStarted = new Promise((resolve) => { signalSaveStarted = resolve; });
  const saveGate = new Promise((resolve) => { releaseSave = resolve; });
  await page.route("**/api/comics/save-metadata*", async (route) => { signalSaveStarted(); await saveGate; await route.fallback(); });
  await openComic(page);
  await startWorkspaceAction(page, "Bulk Edit");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  const editor = page.getByRole("region", { name: "Bulk Edit Workspace" });
  const workspaceShell = page.locator('.workspace-shell[data-workspace-id="bulk-edit"]');
  await expect(workspaceShell).toBeVisible();
  await expect(workspaceShell.locator(".workspace-shell__panel")).toHaveCount(1);
  await expect(workspaceShell.locator(".workspace-shell__navigation")).toHaveCount(0);
  await expect.poll(() => workspaceShell.locator(".workspace-shell__panel").evaluate(
    (panel) => panel.getBoundingClientRect().width / panel.closest(".workspace-shell").getBoundingClientRect().width,
  )).toBeGreaterThan(0.9);
  await editor.locator(".bulk-edit-field").filter({ hasText: "Issue title" }).locator('input[type="checkbox"]').check();
  await editor.locator(".bulk-edit-field").filter({ hasText: "Issue title" }).locator('input:not([type="checkbox"])').fill("Updated title");
  await clickWorkspaceOption(page, "Start");
  await saveStarted;
  await expectWorkspaceNavigationLock(page, true);
  releaseSave();
  await expectWorkspaceNavigationLock(page, false);
});

test("Rename filename settings expand inline in the workspace", async ({ page }) => {
  await launchApp(page);
  await openComic(page);
  await startWorkspaceAction(page, "Rename");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const workspace = page.getByRole("region", { name: "Rename Workspace" });
  const shell = page.locator('.workspace-shell[data-workspace-id="rename"]');
  await expect(shell).toBeVisible();
  await expect(workspace.locator(".detail-modal")).toHaveCount(0);
  await expect(workspace.locator(".rename-workspace-footer")).toContainText("ready to rename");
  await expect(shell.locator(".workspace-shell__panel")).toHaveCount(1);
  await expect(shell.locator(".workspace-shell__navigation")).toHaveCount(0);
  await expect.poll(() => shell.locator(".workspace-shell__panel").evaluate(
    (panel) => panel.getBoundingClientRect().width / panel.closest(".workspace-shell").getBoundingClientRect().width,
  )).toBeGreaterThan(0.9);
  const settingsButton = workspace.getByRole("button", { name: "Filename settings" });
  await expect(settingsButton).toHaveAttribute("aria-expanded", "false");
  await expect(settingsButton).toContainText("Filename format");
  await expect(settingsButton).toContainText("{series} #{issue} ({year})");
  await settingsButton.click();

  const settings = workspace.locator("#rename-format-editor");
  await expect(settings).toBeVisible();
  await expect(settings.getByRole("textbox", { name: "Format" })).toHaveValue("{series} #{issue} ({year})");
  await expect(settings.locator(".rename-field-tokens")).toBeVisible();
  await expect(settings.locator(".cache-location").filter({ hasText: "Live example:" })).toBeVisible();
  await expect(workspace.getByRole("dialog", { name: "Edit filename format" })).toHaveCount(0);
  await expect(settingsButton).toHaveAttribute("aria-expanded", "true");
});

test("Rename locks workspace navigation until all path updates finish", async ({ page }) => {
  await launchApp(page);
  let releaseRename, signalRenameStarted;
  const renameStarted = new Promise((resolve) => { signalRenameStarted = resolve; });
  const renameGate = new Promise((resolve) => { releaseRename = resolve; });
  await page.route("**/api/comics/rename", async (route) => { signalRenameStarted(); await renameGate; await route.fallback(); });
  await openComic(page);
  await startWorkspaceAction(page, "Rename");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await clickWorkspaceOption(page, "Start");
  const confirmation = page.getByRole("alertdialog", { name: "Rename selected comic files?" });
  await confirmation.getByRole("button", { name: "Rename Files" }).click();
  await renameStarted;
  await expectWorkspaceNavigationLock(page, true);
  releaseRename();
  await expectWorkspaceNavigationLock(page, false);
});

test("Move locks workspace navigation until browser path metadata is updated", async ({ page }) => {
  await launchApp(page, { moveRememberedDestination: "Batman", secondComic: true });
  await page.getByRole("button", { name: "Open files" }).click();
  const picker = page.getByRole("dialog", { name: "Open files" });
  await picker.getByRole("checkbox", { name: comicPath }).check();
  await picker.getByRole("checkbox", { name: secondComicPath }).check();
  await picker.getByRole("button", { name: "Open selected files" }).click();
  await expect(page.locator(".detail-heading .eyebrow")).toBeVisible();
  let releaseMove, signalMoveStarted;
  const moveStarted = new Promise((resolve) => { signalMoveStarted = resolve; });
  const moveGate = new Promise((resolve) => { releaseMove = resolve; });
  await page.route("**/api/comics/move", async (route) => { signalMoveStarted(); await moveGate; await route.fallback(); });
  await startWorkspaceAction(page, "Move");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  const workspace = page.getByRole("region", { name: "Move Workspace" });
  await expect(workspace.getByText("Destination: Batman")).toBeVisible();
  await clickWorkspaceOption(page, "Start");
  const confirmation = page.getByRole("dialog", { name: "Move selected comics?" });
  if (await confirmation.count()) await confirmation.getByRole("button", { name: "Move comics" }).click();
  await moveStarted;
  await expectWorkspaceNavigationLock(page, true);
  releaseMove();
  await expectWorkspaceNavigationLock(page, false);
});

test("individual metadata save reports the archive method and priority in Activity Center", async ({ page }) => {
  const state = await launchApp(page);
  await openComic(page);
  await startWorkspaceAction(page, "Edit");
  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman Revised");
  await clickWorkspaceOption(page, "Save");

  const activityButton = page.getByRole("button", { name: /Open Activity Center/ });
  await activityButton.click();
  const activity = page.getByRole("dialog", { name: "Activity Center" });
  const result = activity.locator(".activity-item").filter({ hasText: "Save ComicInfo.xml" });
  await expect(result).toContainText("XML updated");
  await expect(result).toContainText("Method: CBZ copy-and-patch (Preferred)");
  expect(state.requests.some((request) => request.pathname === "/api/comics/save-metadata")).toBe(true);
});

test("directory inspection reports non-JSON batch responses inside the folder picker", async ({ page }) => {
  const state = await launchApp(page, {
    directoryInspection: true,
    inspectMappedNonJson: true,
  });

  await page.getByRole("button", { name: "Open dir" }).click();
  const picker = page.getByRole("dialog", { name: "Open directory" });
  await picker.getByRole("button", { name: "Y The Last Man", exact: true }).click();
  await picker.getByRole("button", { name: "Open this directory" }).click();

  await expect(picker.getByRole("alert")).toContainText(
    "Inspection request returned a non-JSON response (HTTP 502, text/html)",
  );
  expect(state.requests.some((request) =>
    request.pathname === "/api/comics/discover-folder"
  )).toBe(true);
  expect(state.requests.some((request) =>
    request.pathname === "/api/comics/inspect-mapped"
      && request.body?.paths?.[0] === "Y The Last Man/Issue 001.cbz"
  )).toBe(true);
});

test("Identify opens inline beside the desktop file list and marks its menu option active", async ({ page }) => {
  await launchApp(page);
  await openComic(page);

  const nav = page.locator(".desktop-workspace-nav");
  await clickWorkspaceOption(page, "Identify");

  const workspace = page.locator(".identify-workspace");
  await expect(workspace).toBeVisible();
  await expect(workspace.getByRole("heading", { name: "Identify Workspace" })).toBeVisible();
  await expect(page.getByRole("dialog", { name: "Identify comic" })).toHaveCount(0);
  await expect(page.locator(".selected-files-panel")).toBeVisible();
  await expect(page.locator(".metadata-editor")).toHaveCount(0);
  await expect(await workspaceOptionLocator(page, "Identify")).toHaveAttribute("aria-current", "page");
  await expect(workspace.locator(".identify-workflow-steps")).toContainText("Series");
  await expect(workspace.locator(".identify-workflow-steps")).toContainText("Issue");
  await expect(workspace.locator(".identify-workflow-steps")).toContainText("Final Review");
  const identifyShell = workspace.locator(".workspace-shell");
  const currentActivityPanel = identifyShell.locator('[data-workspace-panel-id="identify-panel-current-activity"]');
  const reviewPanel = identifyShell.locator('[data-workspace-panel-id="identify-panel-review"]');
  await expect(currentActivityPanel).toBeVisible();
  await expect(currentActivityPanel.locator('[data-workspace-component-id="identify-current-comic"]')).toBeVisible();
  await expect(currentActivityPanel.locator('[data-workspace-component-id="identify-activity"]')).toBeVisible();
  await expect(reviewPanel).toBeVisible();
  await expect(reviewPanel.locator('[data-workspace-component-id="identify-three-stage-review"]')).toBeVisible();
  await expect(currentActivityPanel.getByRole("heading", { name: "Activity", exact: true })).toBeVisible();
  const closeButton = workspace.getByRole("button", { name: "Close identification" });
  await expect(closeButton).toHaveClass(/icon-button/);
  await expect(closeButton).not.toContainText("Close");
  await expect(closeButton.locator("svg")).toBeVisible();

  await expect(nav.getByRole("button", { name: "Back", exact: true })).toHaveCount(0);
  await closeButton.click();
  await expect(workspace).toHaveCount(0);
  await expect(await workspaceOptionLocator(page, "Tags")).toBeVisible();
  await expect(await workspaceOptionLocator(page, "Identify")).toBeEnabled();
  await expect(page.locator(".detail-heading .eyebrow")).toBeVisible();
});


test("mobile Identify opens in the workspace pane and can be closed back to Edit", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page);
  await openComic(page);

  const nav = page.locator(".mobile-bottom-nav");
  await clickWorkspaceOption(page, "Identify");
  const workspace = page.locator(".identify-workspace");
  await expect(workspace).toBeVisible();
  await expect(workspace.getByRole("button", { name: "Close identification" })).toBeVisible();
  const identifyShell = workspace.locator(".workspace-shell");
  await expect(identifyShell).toHaveAttribute("data-layout", "narrow");
  const identifyPanelTabs = identifyShell.getByRole("tab");
  await expect(identifyPanelTabs).toHaveCount(2);
  await expect(identifyPanelTabs.nth(1)).toHaveAttribute("aria-selected", "true");
  await expect(identifyPanelTabs.nth(0)).toContainText("Current Comic and Activity");
  await expect(identifyPanelTabs.nth(1)).toContainText("Identification Review");
  await expect(identifyShell.locator('[data-workspace-panel-id="identify-panel-review"]')).toBeVisible();
  await identifyPanelTabs.nth(0).click();
  await expect(identifyShell.locator('[data-workspace-panel-id="identify-panel-current-activity"]')).toBeVisible();
  await expect(identifyShell.locator('[data-workspace-component-id="identify-activity"]')).toBeVisible();
  await workspace.getByRole("button", { name: "Close identification" }).click();
  await expect(workspace).toHaveCount(0);
  const editWorkspace = page.locator('.workspace-shell[data-workspace-id="edit"]');
  await expect(editWorkspace).toBeVisible();
  await expect(editWorkspace.locator(".workspace-shell__panel")).toHaveCount(1);
  await expect(editWorkspace.locator(".workspace-shell__navigation")).toHaveCount(0);
  await expect(page.locator(".edit-metadata-editor")).toBeVisible();
});


test("Identify proposals remain available independently for multiple unsaved comics", async ({ page }) => {
  const state = await launchApp(page, {
    secondComic: true,
    seriesSearchResponse: {
      automatic_selection: { candidate: null, reason: "series candidates remain ambiguous" },
      cross_volume_candidate_ids: [],
      candidates: [
        {
          volume: {
            id: 100, name: "Batman (2024)", publisher: { name: "DC Comics" },
            start_year: "2024", count_of_issues: 12,
          },
          score: 80,
          evidence: [],
        },
        {
          volume: {
            id: 200, name: "Batman (2016)", publisher: { name: "DC Comics" },
            start_year: "2016", count_of_issues: 50,
          },
          score: 79,
          evidence: [],
        },
      ],
    },
    issueSearchResponse: (body) => ({
      candidates: [{
        issue: {
          id: Number(body.volume_id) + 1,
          issue_number: "1",
          name: "Test Issue",
          cover_date: "2024-01-01",
          image: { small_url: "https://example.test/covers/batman-issue-1.jpg" },
        },
      }],
    }),
    issueMetadataResponse: (body) => ({
      metadata: {
        series: Number(body.issue_id) === 101 ? "Batman Match One" : "Batman Match Two",
        issue_number: "1",
        title: Number(body.issue_id) === 101 ? "Match One" : "Match Two",
        year: "2024",
        publisher: "DC Comics",
      },
    }),
  });

  await page.getByRole("button", { name: "Open files" }).click();
  await page.getByRole("checkbox", { name: comicPath }).check();
  await page.getByRole("checkbox", { name: secondComicPath }).check();
  await page.getByRole("button", { name: "Open selected files" }).click();
  await expect(page.locator(".detail-heading .eyebrow")).toBeVisible();

  const identifyAndApply = async (path, volumeName, expectedSeries) => {
    await page.locator(".selected-file").filter({ hasText: path }).click();
    if (!(await hasWorkspaceOption(page, "Identify"))) {
      await clickWorkspaceOption(page, "Edit");
    }
    await clickWorkspaceOption(page, "Identify");
    const dialog = page.locator(".identify-workspace");
    await dialog.locator(".series-result-card").filter({ hasText: volumeName }).click();
    const issue = dialog.getByRole("option", { name: /#1/ });
    await expect(issue).toBeVisible();
    await expect(issue.locator("img")).toBeVisible();
    await issue.click();
    await dialog.getByRole("button", { name: "Review match", exact: true }).click();
    await expect(dialog.locator(".review-cover-pair img")).toHaveCount(2);
    await expect(dialog.getByText("This adds a proposal to the workspace only. The comic archive is not modified.")).toBeVisible();
    await dialog.getByRole("button", { name: "Accept ComicVine Match", exact: true }).click();
    await expect(dialog).toHaveCount(0);
    await expect(page.getByRole("textbox", { name: "Series", exact: true })).toHaveValue(expectedSeries);
    await expect(page.getByLabel("Use match").first()).toBeChecked();
  };

  await identifyAndApply(comicPath, "Batman (2024)", "Batman Match One");
  const firstComicMatchToggles = page.getByLabel("Use match");
  await expect(firstComicMatchToggles).toHaveCount(2);
  await firstComicMatchToggles.nth(1).uncheck();
  await expect(page.getByRole("textbox", { name: "Issue title", exact: true })).toHaveValue("Night of the Owls");

  await identifyAndApply(secondComicPath, "Batman (2016)", "Batman Match Two");

  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await expect(page.getByRole("textbox", { name: "Series", exact: true })).toHaveValue("Batman Match One");
  await expect(page.getByLabel("Use match").first()).toBeChecked();
  await expect(page.getByLabel("Use match").nth(1)).not.toBeChecked();
  await expect(page.getByRole("textbox", { name: "Issue title", exact: true })).toHaveValue("Night of the Owls");

  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await expect(page.getByRole("textbox", { name: "Series", exact: true })).toHaveValue("Batman Match Two");
  await expect(page.getByLabel("Use match").first()).toBeChecked();

  expect(state.requests.filter((request) =>
    request.pathname === "/api/providers/comicvine/issue-metadata"
  )).toHaveLength(2);
});


test("Title search preference includes Issue title in the initial query when enabled", async ({ page }) => {
  const state = await launchApp(page);
  await openComic(page);

  await clickWorkspaceOption(page, "Identify");
  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/providers/comicvine/search"
  )).toBe(true);
  const initialSearch = state.requests.find((request) =>
    request.method === "POST" && request.pathname === "/api/providers/comicvine/search"
  );
  expect(initialSearch.body.query).toBe("Batman Night of the Owls");
  expect(initialSearch.body.provider_query).toBe("Batman Night of the Owls 2024");
  expect(initialSearch.body.title).toBe("Night of the Owls");
});

test("Title search preference sits beside the Issue title label, persists, and changes only the initial query", async ({ page }) => {
  const state = await launchApp(page);
  await openComic(page);

  const searchOptions = page.getByRole("button", { name: "ComicVine search options" });
  const issueTitle = page.getByLabel("Issue title", { exact: true });
  const issueTitleLabel = page.locator('.metadata-field-name:has(label[for="metadata-field-title"])');
  const issueTitleText = issueTitleLabel.locator("label").first();
  await expect(issueTitle).toBeVisible();
  await expect(searchOptions).toBeVisible();
  expect(await issueTitleLabel.locator("button").count()).toBe(1);
  const [searchOptionsBox, labelTextBox] = await Promise.all([
    searchOptions.boundingBox(),
    issueTitleText.boundingBox(),
  ]);
  expect(searchOptionsBox).not.toBeNull();
  expect(labelTextBox).not.toBeNull();
  expect(searchOptionsBox.x).toBeGreaterThanOrEqual(labelTextBox.x + labelTextBox.width);
  expect(searchOptionsBox.x - (labelTextBox.x + labelTextBox.width)).toBeLessThanOrEqual(6);
  expect(searchOptionsBox.height).toBeLessThanOrEqual(16);
  await searchOptions.hover();
  const titleSwitch = page.getByRole("switch", { name: "Include Issue title in ComicVine search" });
  await expect(titleSwitch).toBeVisible();
  await titleSwitch.hover();
  await expect(titleSwitch).toBeVisible();
  await expect(titleSwitch).toBeChecked();
  await expect(page.getByRole("switch", { name: /Year.*ComicVine search/ })).toHaveCount(0);

  await titleSwitch.uncheck();
  await expect.poll(() => state.settings.comicvine_search_include_title).toBe(false);
  await page.mouse.move(0, 0);
  await expect(titleSwitch).not.toBeVisible();
  expect(state.requests.filter((request) =>
    request.method === "PUT" && request.pathname === "/api/settings"
      && Object.hasOwn(request.body ?? {}, "comicvine_search_include_title")
  ).map((request) => request.body)).toEqual([
    { comicvine_search_include_title: false },
  ]);
  expect(state.requests.some((request) =>
    request.pathname === "/api/comics/save-metadata"
    || request.pathname === "/api/comics/save-metadata-with-cover"
  )).toBe(false);

  await page.reload();
  await openComic(page);
  const persistedOptions = page.getByRole("button", { name: "ComicVine search options" });
  await persistedOptions.hover();
  const persistedSwitch = page.getByRole("switch", { name: "Include Issue title in ComicVine search" });
  await expect(persistedSwitch).toBeVisible();
  await expect(persistedSwitch).not.toBeChecked();

  await clickWorkspaceOption(page, "Identify");
  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/providers/comicvine/search"
  )).toBe(true);
  const initialSearch = state.requests.find((request) =>
    request.method === "POST" && request.pathname === "/api/providers/comicvine/search"
  );
  expect(initialSearch.body.query).toBe("Batman");
  await expect(page.getByLabel("Series search")).toHaveValue("Batman");
  expect(initialSearch.body.provider_query).toBe("Batman 2024");
  expect(initialSearch.body.title).toBe("Night of the Owls");
  expect(initialSearch.body).not.toHaveProperty("include_title_in_query");
});




test("Official series editor saves the custom XML field without changing Series", async ({ page }) => {
  const customInspection = structuredClone(inspection);
  customInspection.metadata.official_series = "Teenage Mutant Ninja Turtles";
  const state = await launchApp(page, { inspection: customInspection });
  await openComic(page);
  const editOfficialSeries = page.getByRole("button", { name: "Edit official series name" });
  await expect(editOfficialSeries).toBeVisible();
  await expect(editOfficialSeries).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByRole("button", { name: "Copy Series into Official series name" })).toHaveCount(0);
  await editOfficialSeries.click();
  await expect(editOfficialSeries).toHaveAttribute("aria-expanded", "true");
  const officialSeries = page.getByRole("textbox", { name: "Official series name" });
  await expect(officialSeries).toHaveValue("Teenage Mutant Ninja Turtles");
  const officialSeriesHeading = page.locator(".metadata-official-series-heading");
  const seriesFieldLabel = page.locator(".metadata-field-name").filter({ has: editOfficialSeries });
  const copySeries = seriesFieldLabel.getByRole("button", { name: "Copy Series into Official series name" });
  await expect(officialSeriesHeading.getByText("Official series name")).toBeVisible();
  await expect(copySeries).toBeVisible();
  await expect(officialSeriesHeading.getByRole("button", { name: "Copy Series into Official series name" })).toHaveCount(0);
  await expect(copySeries).toHaveText("");
  await expect(copySeries.locator("svg")).toBeVisible();
  await expect(page.locator(".metadata-official-series-input-wrap")).toHaveCount(0);
  await copySeries.click();
  await expect(officialSeries).toHaveValue("Batman");
  await officialSeries.fill("TMNT");
  await clickWorkspaceOption(page, "Save");

  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST"
    && request.pathname === "/api/comics/save-metadata"
    && request.body?.updates?.official_series === "TMNT"
  )).toBe(true);
  const save = state.requests.find((request) =>
    request.method === "POST" && request.pathname === "/api/comics/save-metadata"
  );
  expect(save.body.updates).not.toHaveProperty("series");
  expect(save.body.updates.official_series).toBe("TMNT");
});

test("manual ComicVine search prefers OfficialSeries and falls back to Series", async ({ page }) => {
  const customInspection = structuredClone(inspection);
  customInspection.metadata.series = "TMNT";
  customInspection.metadata.official_series = "Teenage Mutant Ninja Turtles";
  const state = await launchApp(page, { inspection: customInspection });
  await openComic(page);
  await clickWorkspaceOption(page, "Identify");

  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/providers/comicvine/search"
  )).toBe(true);
  const search = state.requests.find((request) =>
    request.method === "POST" && request.pathname === "/api/providers/comicvine/search"
  );
  expect(search.body.query).toBe("Teenage Mutant Ninja Turtles Night of the Owls");
  expect(search.body.provider_query).toBe("Teenage Mutant Ninja Turtles Night of the Owls 2024");
});

test("Title search preference opens by tap on mobile and closes after outside tap or selection", async ({ page }) => {
  const touchSession = await page.context().newCDPSession(page);
  await touchSession.send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 1 });
  const state = await launchApp(page);
  await openComic(page);
  await page.setViewportSize({ width: 390, height: 844 });
  const searchOptions = page.getByRole("button", { name: "ComicVine search options" });
  const titleSwitch = page.getByRole("switch", { name: "Include Issue title in ComicVine search" });
  await expect(searchOptions).toBeVisible();
  await expect(searchOptions).toHaveAttribute("aria-expanded", "false");
  await expect(titleSwitch).not.toBeVisible();
  await searchOptions.click();
  await expect(searchOptions).toHaveAttribute("aria-expanded", "true");
  await expect(titleSwitch).toBeVisible();
  await page.locator("body").click({ position: { x: 12, y: 12 } });
  await expect(searchOptions).toHaveAttribute("aria-expanded", "false");
  await expect(titleSwitch).not.toBeVisible();
  await searchOptions.click();
  await expect(titleSwitch).toBeVisible();
  await titleSwitch.click();
  await expect.poll(() => state.settings.comicvine_search_include_title).toBe(false);
  await expect(searchOptions).toHaveAttribute("aria-expanded", "false");
  await expect(titleSwitch).not.toBeVisible();
});

test("Edit navigation omits Back while the Tags submenu retains it", async ({ page }) => {
  await launchApp(page);
  await openComic(page);
  await page.setViewportSize({ width: 390, height: 844 });
  const nav = page.getByRole("navigation", { name: "Mobile navigation" });
  expect(await hasWorkspaceOption(page, "Identify")).toBe(true);
  await expect(nav.getByRole("button", { name: "Back", exact: true })).toHaveCount(0);
  await clickWorkspaceOption(page, "Tags");
  await expect(nav.getByRole("button", { name: "Back", exact: true })).toBeVisible();
  await nav.getByRole("button", { name: "Back", exact: true }).click();
  await expect(nav.getByRole("button", { name: "Back", exact: true })).toHaveCount(0);
  await ensureFileDrawerOpen(page);
  await expect(page.getByRole("button", { name: "Open files", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Open dir", exact: true })).toBeVisible();
});

test("Tags Back returns to the Edit workspace regardless of menu placement", async ({ page }) => {
  await launchApp(page);
  await openComic(page);
  await page.setViewportSize({ width: 390, height: 844 });
  const nav = page.getByRole("navigation", { name: "Mobile navigation" });
  await expect(nav.getByRole("button", { name: "Back", exact: true })).toHaveCount(0);
  await clickWorkspaceOption(page, "Tags");
  await expect(nav.getByRole("button", { name: "Back", exact: true })).toBeVisible();
  await nav.getByRole("button", { name: "Back", exact: true }).click();
  await expect(nav.getByRole("button", { name: "Back", exact: true })).toHaveCount(0);
  expect(await hasWorkspaceOption(page, "Identify")).toBe(true);
  expect(await hasWorkspaceOption(page, "Tags")).toBe(true);
});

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

  await page.reload();
  await page.getByRole("button", { name: "Settings" }).click();
  const persistedSettings = page.getByRole("dialog", { name: "Settings" });
  await persistedSettings.getByRole("button", { name: "Inspection" }).click();
  await expect(persistedSettings.getByRole("switch", { name: "Auto Repair" })).toBeChecked();
});

test("file renaming preferences persist after reloading Settings", async ({ page }) => {
  const state = await launchApp(page);
  await page.getByRole("button", { name: "Settings" }).click();
  let settings = page.getByRole("dialog", { name: "Settings" });
  await settings.getByRole("button", { name: "File renaming" }).click();

  const format = settings.getByRole("textbox", { name: "Format" });
  await format.fill("{series} Vol {volume} #{issue}");
  await settings.getByLabel("Issue number padding").selectOption("4");
  await settings.getByLabel("Volume number padding").selectOption("3");
  await expect.poll(() => state.settings.rename_format).toBe("{series} Vol {volume} #{issue}");
  await expect.poll(() => state.settings.issue_padding).toBe(4);
  await expect.poll(() => state.settings.volume_padding).toBe(3);

  await page.reload();
  await page.getByRole("button", { name: "Settings" }).click();
  settings = page.getByRole("dialog", { name: "Settings" });
  await settings.getByRole("button", { name: "File renaming" }).click();
  await expect(settings.getByRole("textbox", { name: "Format" })).toHaveValue("{series} Vol {volume} #{issue}");
  await expect(settings.getByLabel("Issue number padding")).toHaveValue("4");
  await expect(settings.getByLabel("Volume number padding")).toHaveValue("3");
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

test("bulk edit uses the header X to close after saving without a Done button", async ({ page }) => {
  await launchApp(page, { pendingMetadataJson: true });
  await openComic(page);

  await startWorkspaceAction(page, "Bulk Edit");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const editor = page.getByRole("region", { name: "Bulk Edit Workspace" });
  await editor.locator(".bulk-edit-field").filter({ hasText: "Issue title" }).locator('input[type="checkbox"]').check();
  await editor.locator(".bulk-edit-field").filter({ hasText: "Issue title" }).locator('input:not([type="checkbox"])').fill("Updated title");
  await clickWorkspaceOption(page, "Start");

  await expect(editor.getByText("Bulk edit complete")).toBeVisible();
  await expect(editor.getByRole("button", { name: "Done", exact: true })).toHaveCount(0);
  await editor.getByRole("button", { name: "Close bulk editor" }).click();
  await expect(editor).not.toBeVisible();
});

test("bulk edit asks for confirmation before clearing a selected field", async ({ page }) => {
  const state = await launchApp(page);
  await openComic(page);

  await startWorkspaceAction(page, "Bulk Edit");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const editor = page.getByRole("region", { name: "Bulk Edit Workspace" });
  await expect(editor).toBeVisible();
  await editor.locator(".bulk-edit-field").filter({ hasText: "Issue title" }).locator('input[type="checkbox"]').check();
  await clickWorkspaceOption(page, "Start");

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

  await expect(page.getByRole("heading", { name: "Rename Workspace" })).toBeVisible();
  const manualFilename = page.getByRole("textbox", { name: "New filename for Batman 001.cbz" });
  await expect(manualFilename).toHaveValue("Batman #001 (2024)");
  await manualFilename.fill("Batman Special Edition");
  await clickWorkspaceOption(page, "Refresh Preview");
  await expect(manualFilename).toHaveValue("Batman Special Edition");
  await clickWorkspaceOption(page, "Start");

  const confirmation = page.getByRole("alertdialog", { name: "Rename selected comic files?" });
  await expect(confirmation).toBeVisible();
  await confirmation.getByRole("button", { name: "Rename Files" }).click();

  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/comics/rename"
      && request.body?.filename_overrides?.[comicPath] === "Batman Special Edition"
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
  expect(state.requests.some((request) => request.pathname === "/api/jobs/latest-finished")).toBe(true);

  await notice.getByRole("button", { name: "Close completion notice" }).click();
  await expect(notice).not.toBeVisible();
});


test("previously tagged unverified series is first in manual choices and excluded from automatic ranking", async ({ page }) => {
  const savedVolume = {
    id: 100,
    name: "Batman",
    publisher: { name: "DC Comics" },
    start_year: "2016",
    count_of_issues: 125,
    image: { medium_url: "https://images.example.test/batman-saved-cover.jpg" },
  };
  const evidence = [
    { code: "series_title", status: "exact", score: 20, explanation: "Exact series title." },
    { code: "publisher", status: "exact", score: 10, explanation: "Publisher matches." },
  ];
  const state = await launchApp(page, {
    seriesSearchResponse: {
      query: "Batman",
      saved_id_verification: {
        status: "mismatch",
        verified: false,
        reason: "Local cover strongly differs from the saved ComicVine issue cover.",
      },
      saved_cover_verification: {
        status: "mismatch",
        reason: "Local cover strongly differs from the saved ComicVine issue cover.",
      },
      previously_tagged_candidate: {
        volume: savedVolume,
        saved_issue_id: 9001,
        saved_volume_id: 100,
        verification: {
          status: "mismatch",
          verified: false,
          reason: "Local cover strongly differs from the saved ComicVine issue cover.",
        },
      },
      candidates: [
        { volume: savedVolume, score: 99, evidence },
        {
          volume: {
            id: 200, name: "Batman (2016)", publisher: { name: "DC Comics" },
            start_year: "2016", image: { medium_url: "https://images.example.test/batman-2016.jpg" },
          },
          score: 88, evidence,
        },
        {
          volume: {
            id: 300, name: "Batman (2025)", publisher: { name: "DC Comics" },
            start_year: "2025", image: { medium_url: "https://images.example.test/batman-2025.jpg" },
          },
          score: 84, evidence,
        },
      ],
    },
    issueSearchResponse: { candidates: [] },
  });

  await openComic(page);
  await clickWorkspaceOption(page, "Identify");

  const dialog = page.locator(".identify-workspace");
  await expect(dialog.getByRole("button", { name: "Close identification" })).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Cancel", exact: true })).toHaveCount(0);
  const previouslyTagged = dialog.getByTestId("previously-tagged-series-candidate");
  await expect(previouslyTagged).toBeVisible();
  await expect(previouslyTagged).toContainText("Previously tagged");
  await expect(previouslyTagged).toContainText("Failed verification");
  await expect(previouslyTagged).toContainText("ComicVine #100");
  await expect(previouslyTagged).toContainText("Saved issue ID 9001");
  await expect(previouslyTagged).toContainText("Local cover strongly differs");
  await expect(previouslyTagged.locator("img")).toHaveAttribute("src", savedVolume.image.medium_url);

  const cards = dialog.locator(".series-result-card");
  await expect(cards).toHaveCount(3);
  await expect(cards.nth(1)).toContainText("Batman (2016)");
  await expect(cards.nth(2)).toContainText("Batman (2025)");
  await expect(dialog.getByRole("heading", { name: "Choose the correct series" })).toBeVisible();

  const comicVineSearchCount = state.requests.filter((request) =>
    request.pathname === "/api/providers/comicvine/search"
  ).length;
  await dialog.getByRole("button", { name: "Filter series results" }).click();
  const resultFilter = dialog.getByRole("searchbox", { name: "Filter displayed series results" });
  await expect(resultFilter).toBeVisible();
  const filterToggle = dialog.getByRole("button", { name: "Close result filter" });
  const filterToggleBox = await filterToggle.boundingBox();
  const filterInputBox = await resultFilter.boundingBox();
  expect(filterInputBox.x).toBeGreaterThan(filterToggleBox.x + filterToggleBox.width);
  await expect(dialog.locator(".series-search-form")).toBeVisible();
  await resultFilter.fill("2025");
  await expect(cards).toHaveCount(2);
  await expect(previouslyTagged).toBeVisible();
  await expect(cards.filter({ hasText: "Batman (2016)" })).toHaveCount(0);
  await expect(cards.filter({ hasText: "Batman (2025)" })).toHaveCount(1);
  expect(state.requests.filter((request) =>
    request.pathname === "/api/providers/comicvine/search"
  )).toHaveLength(comicVineSearchCount);

  await dialog.getByRole("button", { name: "Dismiss result filter" }).click();
  await expect(resultFilter).toHaveCount(0);
  await expect(cards).toHaveCount(3);
  expect(state.requests.some((request) =>
    request.pathname === "/api/providers/comicvine/search"
  )).toBe(true);

  await previouslyTagged.click();
  await expect.poll(() => state.requests.some((request) =>
    request.pathname === "/api/providers/comicvine/issues" && request.body?.volume_id === 100
  )).toBe(true);
  await dialog.getByRole("button", { name: "Close identification" }).click();
  await expect(dialog).toHaveCount(0);
});



test("Move previews XML series destinations and supports a per-comic folder override", async ({ page }) => {
  const state = await launchApp(page, { moveFolderPicker: true });
  await openComic(page);

  await startWorkspaceAction(page, "Move");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const workspace = page.getByRole("region", { name: "Move Workspace" });
  const shell = page.locator('.workspace-shell[data-workspace-id="move"]');
  await expect(shell.locator(".workspace-shell__panel")).toHaveCount(1);
  await expect(shell.locator(".workspace-shell__navigation")).toHaveCount(0);
  await expect.poll(() => shell.locator(".workspace-shell__panel").evaluate(
    (panel) => panel.getBoundingClientRect().width / panel.closest(".workspace-shell").getBoundingClientRect().width,
  )).toBeGreaterThan(0.9);
  await expect(workspace.getByText("Series: Batman")).toBeVisible();
  await expect(workspace.getByText("Destination: Choose a destination folder")).toBeVisible();
  await workspace.getByRole("button", { name: "Choose folder" }).click();

  const picker = page.getByRole("dialog", { name: "Choose destination folder" });
  await expect(picker).toBeVisible();
  await picker.getByRole("button", { name: "Batman", exact: true }).click();
  await picker.getByRole("button", { name: "Use this folder" }).click();

  await expect(workspace.getByText("Destination: Batman")).toBeVisible();
  const moveButton = await workspaceOptionLocator(page, "Start");
  await expect(moveButton).toBeEnabled();
  await moveButton.click();

  const confirmation = page.getByRole("dialog", { name: "Move selected comics?" });
  await expect(confirmation).toBeVisible();
  await confirmation.getByRole("button", { name: "Move comics" }).click();

  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/comics/move"
      && request.body?.destinations?.[comicPath] === "Batman"
  )).toBe(true);

  await expect(workspace.getByRole("heading", { name: "Completed moves" })).toBeVisible();
  const completed = workspace.locator(".move-completed-list");
  await expect(completed).toContainText("Batman 001.cbz");
  await expect(completed).toContainText("Moved");
  await expect(completed).toContainText("Moved to: Batman/Batman 001.cbz");
  await expect(completed.getByRole("button", { name: "Choose folder" })).toHaveCount(0);
  await expect(await workspaceOptionLocator(page, "Start")).toBeDisabled();
  await expect(page.locator(".selected-file").filter({ hasText: comicPath })).toHaveCount(0);
  await expect(page.locator(".selected-file-row")).toHaveCount(0);
  await workspace.getByRole("button", { name: "Close Move workspace" }).click();

  await page.locator(".activity-summary").click();
  const activity = page.getByRole("dialog", { name: "Activity Center" });
  const moveActivity = activity.locator(".activity-job").filter({ hasText: "Move completed: 1 comic(s) moved" });
  await expect(moveActivity).toBeVisible();
  await expect(moveActivity.locator(".activity-job-details")).toHaveCount(0);
  await moveActivity.getByRole("button").click();
  await expect(moveActivity.locator(".activity-job-details")).toContainText("Batman 001.cbz");
  await expect(moveActivity.locator(".activity-job-details")).toContainText("Batman/Batman 001.cbz");
});


test("Move folder choice applies to every selected comic in the matching series and refreshes preview automatically", async ({ page }) => {
  const state = await launchApp(page, {
    moveFolderPicker: true,
    secondComic: true,
    moveSeriesByPath: { [comicPath]: "Batman", [secondComicPath]: "  batman   " },
  });
  await openComics(page, [comicPath, secondComicPath]);
  await startWorkspaceAction(page, "Move");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();

  const workspace = page.getByRole("region", { name: "Move Workspace" });
  await expect(workspace.getByText("Series: Batman").first()).toBeVisible();
  const previewsBeforeFolderChoice = state.requests.filter((request) =>
    request.method === "POST" && request.pathname === "/api/comics/move-preview"
  ).length;

  await workspace.getByRole("button", { name: "Choose folder" }).first().click();
  const picker = page.getByRole("dialog", { name: "Choose destination folder" });
  const applyAll = picker.getByRole("checkbox", { name: 'Apply this folder to all 2 selected comics in series "Batman"' });
  await expect(applyAll).toBeVisible();
  await applyAll.check();
  await picker.getByRole("button", { name: "Batman", exact: true }).click();
  await picker.getByRole("button", { name: "Use this folder" }).click();

  await expect.poll(() => state.requests.filter((request) =>
    request.method === "POST" && request.pathname === "/api/comics/move-preview"
  ).length).toBeGreaterThan(previewsBeforeFolderChoice);
  await expect.poll(() => {
    const preview = state.requests.filter((request) =>
      request.method === "POST" && request.pathname === "/api/comics/move-preview"
    ).at(-1);
    return [preview?.body?.destinations?.[comicPath], preview?.body?.destinations?.[secondComicPath]];
  }).toEqual(["Batman", "Batman"]);
  await expect(workspace.getByText("Destination: Batman")).toHaveCount(2);
});


test("deselecting a comic clears its manual Move folder override", async ({ page }) => {
  const state = await launchApp(page, {
    moveFolderPicker: true,
    moveRememberedDestination: "Batman",
  });
  await openComic(page);
  await startWorkspaceAction(page, "Move");
  const selectedComic = page.locator(".selected-file").filter({ hasText: comicPath });
  await selectedComic.click();

  const workspace = page.getByRole("region", { name: "Move Workspace" });
  await expect(workspace.getByText("Destination: Batman")).toBeVisible();
  await workspace.getByRole("button", { name: "Choose folder" }).click();
  const picker = page.getByRole("dialog", { name: "Choose destination folder" });
  await picker.getByRole("button", { name: "Custom", exact: true }).click();
  await picker.getByRole("button", { name: "Use this folder" }).click();
  await expect(workspace.getByText("Destination: Custom", { exact: true })).toBeVisible();

  await expect(workspace.getByRole("button", { name: /Clear override|Use saved destination/ })).toHaveCount(0);
  await selectedComic.click();
  await expect(workspace.getByText("Select comics to move")).toBeVisible();

  await selectedComic.click();
  await expect(workspace.getByText("Destination: Batman")).toBeVisible();
  const previews = state.requests.filter((request) =>
    request.method === "POST" && request.pathname === "/api/comics/move-preview"
  );
  expect(previews.at(-1)?.body?.destinations?.[comicPath]).toBeUndefined();
  await expect(workspace.getByRole("button", { name: /Clear override|Use saved destination/ })).toHaveCount(0);
});


test("Move selection uses the existing save-before-select confirmation for pending metadata", async ({ page }) => {
  const state = await launchApp(page, { pendingMetadataJson: true });
  await openComic(page);

  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman: Revised");
  await startWorkspaceAction(page, "Move");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const dialog = page.getByRole("dialog", { name: "Unsaved metadata changes" });
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText("Move selection");
  await dialog.getByRole("button", { name: "Save Changes & Select" }).click();

  await expect(dialog).not.toBeVisible();
  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/comics/save-metadata"
  )).toBe(true);
  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/comics/move-preview"
  )).toBe(true);
});


test("Open Files double-click inspects one comic and closes the picker", async ({ page }) => {
  const state = await launchApp(page, { secondComic: true });

  await page.getByRole("button", { name: "Open files" }).click();
  const picker = page.getByRole("dialog", { name: "Open files" });
  await expect(picker).toBeVisible();
  await picker.locator(".file-row").filter({ hasText: comicPath }).dblclick();

  await expect(picker).not.toBeVisible();
  await expect(page.locator(".detail-heading .eyebrow")).toBeVisible();
  const inspectionRequests = state.requests.filter((request) =>
    request.method === "POST" && request.pathname === "/api/comics/inspect-mapped"
  );
  expect(inspectionRequests).toHaveLength(1);
  expect(inspectionRequests[0].body.paths).toEqual([comicPath]);
  expect(state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/comics/inspect-mapped"
      && request.body?.paths?.includes(secondComicPath)
  )).toBe(false);
});


test("mobile Activity Center opens as a full-screen overlay outside the sticky header", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page);

  await page.getByRole("button", { name: /Open Activity Center/ }).click();

  const backdrop = page.locator(".activity-backdrop");
  const dialog = page.getByRole("dialog", { name: "Activity Center" });
  await expect(dialog).toBeVisible();
  expect(await backdrop.evaluate((element) => element.parentElement === document.body)).toBe(true);

  const backdropBounds = await backdrop.boundingBox();
  const dialogBounds = await dialog.boundingBox();
  expect(backdropBounds).toMatchObject({ x: 0, y: 0, width: 390, height: 844 });
  expect(dialogBounds).toMatchObject({ x: 0, y: 0, width: 390, height: 844 });

  await dialog.getByRole("button", { name: "Close Activity Center" }).click();
  await expect(dialog).not.toBeVisible();
});


test("Activity Center styles Auto Run outcomes and filters one run's history", async ({ page }) => {
  const startedAt = new Date(Date.now() - 90_000).toISOString();
  const finishedAt = new Date().toISOString();
  const items = [
    { id: 1, path: "Batman 001.cbz", status: "saved" },
    { id: 2, path: "Batman 002.cbz", status: "unmatched" },
    { id: 3, path: "Batman 003.cbz", status: "failed", error: "Mock processing failure" },
  ];
  await launchApp(page, {
    autoRunHistory: {
      jobs: [{
        id: "activity-history-job",
        status: "completed_with_errors",
        started_at: startedAt,
        finished_at: finishedAt,
        updated_at: finishedAt,
        total_items: 3,
        saved_items: 1,
        unchanged_items: 0,
        unmatched_items: 1,
        failed_item_count: 1,
        skipped_items: 0,
        pending_items: 0,
        running_items: 0,
        options: { dry_run: false },
      }],
      snapshot: {
        job: { id: "activity-history-job", status: "completed_with_errors", options: { dry_run: false } },
        items,
        last_event_id: 0,
      },
    },
  });

  await page.getByRole("button", { name: /Open Activity Center/ }).click();
  const activity = page.getByRole("dialog", { name: "Activity Center" });
  const run = activity.locator(".activity-job").filter({ hasText: "Auto Run" });
  const unmatchedCount = run.getByRole("button", { name: "Filter Auto Run history by Unmatched (1)" });
  await expect(unmatchedCount.locator(".auto-run-file-status")).toHaveText("Unmatched");
  await unmatchedCount.click();

  await expect(unmatchedCount).toHaveAttribute("aria-pressed", "true");
  await expect(run.locator(".activity-job-details")).toBeVisible();
  await expect(run.locator(".activity-job-item")).toHaveCount(1);
  await expect(run.locator(".activity-job-item").first()).toContainText("Batman 002.cbz");
  await expect(run.locator(".activity-job-item").first().locator(".auto-run-file-status")).toHaveText("Unmatched");
  await expect(run.locator(".activity-job-item").first().locator(".auto-run-file-status")).toHaveClass(/unmatched/);
  await expect(run.locator(".activity-job-item").filter({ hasText: "Batman 001.cbz" })).toHaveCount(0);

  await unmatchedCount.click();
  await expect(unmatchedCount).toHaveAttribute("aria-pressed", "false");
  await expect(run.locator(".activity-job-item")).toHaveCount(3);

  await unmatchedCount.click();
  await expect(unmatchedCount).toHaveAttribute("aria-pressed", "true");
  await expect(run.locator(".activity-job-item")).toHaveCount(1);
  await run.getByRole("button", { name: "Show all" }).click();
  await expect(unmatchedCount).toHaveAttribute("aria-pressed", "false");
  await expect(run.locator(".activity-job-item")).toHaveCount(3);
  await expect(run.locator(".activity-job-item").filter({ hasText: "Batman 001.cbz" }).locator(".auto-run-file-status")).toHaveClass(/saved/);
  await expect(run.locator(".activity-job-item").filter({ hasText: "Batman 003.cbz" }).locator(".auto-run-file-status")).toHaveClass(/failed/);
});


test("Activity Center can retry a failed Auto Run item from persisted history", async ({ page }) => {
  const startedAt = new Date(Date.now() - 90_000).toISOString();
  const finishedAt = new Date().toISOString();
  const state = await launchApp(page, {
    autoRunHistory: {
      jobs: [{
        id: "activity-history-job",
        status: "completed_with_errors",
        started_at: startedAt,
        finished_at: finishedAt,
        updated_at: finishedAt,
        total_items: 3,
        saved_items: 1,
        unchanged_items: 0,
        unmatched_items: 1,
        failed_item_count: 1,
        skipped_items: 0,
        pending_items: 0,
        running_items: 0,
        options: { dry_run: false },
      }],
      snapshot: {
        job: { id: "activity-history-job", status: "completed_with_errors", options: { dry_run: false } },
        items: [
          { id: 1, path: "Batman 001.cbz", status: "saved" },
          { id: 2, path: "Batman 002.cbz", status: "unmatched" },
          { id: 3, path: "Batman 003.cbz", status: "failed", error: "Mock processing failure" },
        ],
        last_event_id: 0,
      },
    },
  });
  page.on("dialog", (dialog) => dialog.accept());

  await page.getByRole("button", { name: /Open Activity Center/ }).click();
  const activity = page.getByRole("dialog", { name: "Activity Center" });
  const run = activity.locator(".activity-job").filter({ hasText: "Auto Run" });
  await run.locator(".activity-job-toggle").click();
  const failedItem = run.locator(".activity-job-item").filter({ hasText: "Batman 003.cbz" });
  await expect(failedItem).toContainText("Mock processing failure");
  await failedItem.getByRole("button", { name: "Retry Batman 003.cbz" }).click();

  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST"
      && request.pathname === "/api/jobs/activity-history-job/items/3/retry"
  )).toBe(true);
  await expect(activity.getByText("Active operations", { exact: true })).toBeVisible();
  await expect(activity.getByText("Auto Run", { exact: true })).toBeVisible();
});

test("Activity Center separates dry-run Changes from Unchanged outcomes", async ({ page }) => {
  const startedAt = new Date(Date.now() - 90_000).toISOString();
  const finishedAt = new Date().toISOString();
  await launchApp(page, {
    autoRunHistory: {
      jobs: [{
        id: "activity-history-job",
        status: "completed",
        started_at: startedAt,
        finished_at: finishedAt,
        updated_at: finishedAt,
        total_items: 2,
        saved_items: 0,
        unchanged_items: 2,
        unmatched_items: 0,
        failed_item_count: 0,
        skipped_items: 0,
        pending_items: 0,
        running_items: 0,
        options: { dry_run: true },
      }],
      snapshot: {
        job: { id: "activity-history-job", status: "completed", options: { dry_run: true } },
        items: [
          { id: 1, path: "Batman Changes.cbz", status: "unchanged", result: { outcome: "changes" } },
          { id: 2, path: "Batman Unchanged.cbz", status: "unchanged", result: { outcome: "unchanged" } },
        ],
        last_event_id: 0,
      },
    },
  });

  await page.getByRole("button", { name: /Open Activity Center/ }).click();
  const activity = page.getByRole("dialog", { name: "Activity Center" });
  const run = activity.locator(".activity-job").filter({ hasText: "Auto Run" });
  await run.locator(".activity-job-toggle").click();

  const changesCount = run.getByRole("button", { name: "Filter Auto Run history by Changes (1)" });
  const unchangedCount = run.getByRole("button", { name: "Filter Auto Run history by Unchanged (1)" });
  await expect(changesCount.locator(".auto-run-file-status")).toHaveClass(/changes/);
  await expect(unchangedCount.locator(".auto-run-file-status")).toHaveClass(/unchanged/);
  await expect(run.locator(".activity-job-item").filter({ hasText: "Batman Changes.cbz" }).locator(".auto-run-file-status")).toHaveText("Changes");
  await expect(run.locator(".activity-job-item").filter({ hasText: "Batman Unchanged.cbz" }).locator(".auto-run-file-status")).toHaveText("Unchanged");

  await changesCount.click();
  await expect(run.locator(".activity-job-item")).toHaveCount(1);
  await expect(run.locator(".activity-job-item").first()).toContainText("Batman Changes.cbz");
});


test("mobile workspace actions remain usable at narrow and wider widths", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 844 });
  await launchApp(page, { secondComic: true });
  await openComics(page, [comicPath, secondComicPath]);

  await startMobileWorkspaceAction(page, "Move");
  await expect(page.getByRole("heading", { name: "Select Files for Action" })).toBeVisible();
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await expect(page.getByRole("region", { name: "Move Workspace" })).toHaveCount(1);
  const shell = page.locator('.workspace-shell[data-workspace-id="move"]');
  await expect(shell.locator(".workspace-shell__panel")).toHaveCount(1);
  await expect(shell.locator(".workspace-shell__navigation")).toHaveCount(0);

  await page.setViewportSize({ width: 680, height: 844 });
  await expect(page.getByRole("region", { name: "Move Workspace" })).toBeVisible();
  await page.locator(".mobile-file-drawer-handle[aria-label='Close file selection']").click();
  await expect(page.getByRole("region", { name: "Move Workspace" })).toBeVisible();
  await expect(page.locator(".selected-files-panel")).toBeHidden();
});

test("mobile Auto Run and Bulk Edit open in the shared detail workspace", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page, { secondComic: true });
  await openComics(page, [comicPath, secondComicPath]);
  const nav = page.locator(".mobile-bottom-nav");

  await startMobileWorkspaceAction(page, "Auto Run");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await page.locator(".mobile-file-drawer-handle[aria-label='Close file selection']").click();
  const autoRunWorkspace = page.getByRole("region", { name: "Auto Run Workspace" });
  await expect(autoRunWorkspace).toBeVisible();
  await expect(autoRunWorkspace.getByText("Run configuration", { exact: true })).toBeVisible();
  await expect(autoRunWorkspace.locator(".auto-run-config-column")).toBeVisible();
  await expect(autoRunWorkspace.locator(".workspace-shell")).toBeVisible();
  await expect(autoRunWorkspace.locator('[data-workspace-panel-id="autorun-panel-current-identification"]')).toBeVisible();
  await expect(autoRunWorkspace.locator('[data-workspace-panel-id="autorun-panel-activity"]')).toHaveCount(1);
  await expect(autoRunWorkspace.locator('[data-workspace-panel-id="autorun-panel-activity"]')).toBeHidden();
  await expect(autoRunWorkspace.locator(".auto-run-file-column")).toHaveCount(0);
  await expect(page.locator(".selected-files-panel")).toBeHidden();
  await expect(page.getByRole("dialog", { name: "Auto Run" })).toHaveCount(0);
  await page.getByRole("button", { name: "Close Auto Run" }).click();

  await startMobileWorkspaceAction(page, "Bulk Edit");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await page.locator(".mobile-file-drawer-handle[aria-label='Close file selection']").click();
  await expect(page.getByRole("region", { name: "Bulk Edit Workspace" })).toBeVisible();
  const bulkWorkspaceShell = page.locator('.workspace-shell[data-workspace-id="bulk-edit"]');
  await expect(bulkWorkspaceShell.locator(".workspace-shell__panel")).toHaveCount(1);
  await expect(bulkWorkspaceShell.locator(".workspace-shell__navigation")).toHaveCount(0);
  await expect(page.locator(".selected-files-panel")).toBeHidden();
  await expect(page.getByRole("dialog", { name: "Bulk edit comics" })).toHaveCount(0);
});

test("mobile Rename filename settings expand inside the shared workspace", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page);
  await openComic(page);

  const nav = page.locator(".mobile-bottom-nav");
  await startMobileWorkspaceAction(page, "Rename");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await page.locator(".mobile-file-drawer-handle[aria-label='Close file selection']").click();

  const workspace = page.getByRole("region", { name: "Rename Workspace" });
  await expect(workspace).toBeVisible();
  const shell = page.locator('.workspace-shell[data-workspace-id="rename"]');
  await expect(shell.locator(".workspace-shell__panel")).toHaveCount(1);
  await expect(shell.locator(".workspace-shell__navigation")).toHaveCount(0);
  const settingsButton = workspace.getByRole("button", { name: "Filename settings" });
  await expect(settingsButton).toContainText("Filename format");
  await settingsButton.click();
  await expect(workspace.locator(".rename-format-editor")).toBeVisible();
  await expect(settingsButton).toHaveAttribute("aria-expanded", "true");
  await expect(workspace.getByRole("dialog", { name: "Edit filename format" })).toHaveCount(0);
});

test("mobile Move waits for file selection before opening its existing workspace", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page, { secondComic: true });
  await openComics(page, [comicPath, secondComicPath]);
  const nav = page.locator(".mobile-bottom-nav");
  await startMobileWorkspaceAction(page, "Move");
  await expect(page.getByRole("heading", { name: "Select Files for Action" })).toBeVisible();
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await expect(page.getByRole("region", { name: "Move Workspace" })).toHaveCount(1);
  await expect(page.locator(".mobile-file-drawer-backdrop")).toBeVisible();

  await page.locator(".mobile-file-drawer-handle[aria-label='Close file selection']").click();
  await expect(page.getByRole("region", { name: "Move Workspace" })).toBeVisible();
  await expect(page.locator(".selected-files-panel")).toBeHidden();
  await expect(page.getByRole("dialog", { name: "Move selected comics" })).toHaveCount(0);
});


test("mobile Identify switches between the current comic/activity and three-stage review panels", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page);
  await openComic(page);
  await clickWorkspaceOption(page, "Identify");

  const workspace = page.locator(".identify-workspace");
  const shell = workspace.locator('.workspace-shell[data-workspace-id="identify"]');
  await expect(shell).toBeVisible();
  const reviewTab = shell.getByRole("tab", { name: /Identification Review/ });
  const currentTab = shell.getByRole("tab", { name: /Current Comic and Activity/ });
  await expect(reviewTab).toHaveAttribute("aria-selected", "true");
  await expect(shell.locator(".identify-workflow-steps")).toBeVisible();

  await currentTab.click();
  await expect(currentTab).toHaveAttribute("aria-selected", "true");
  const currentActivityPanel = shell.locator('[data-workspace-panel-id="identify-panel-current-activity"]');
  await expect(currentActivityPanel).toBeVisible();
  await expect(currentActivityPanel.locator('[data-workspace-component-id="identify-current-comic"]')).toBeVisible();
  await expect(currentActivityPanel.locator('[data-workspace-component-id="identify-activity"]')).toBeVisible();
  await expect(currentActivityPanel.getByRole("heading", { name: "Activity", exact: true })).toBeVisible();

  await reviewTab.click();
  await expect(reviewTab).toHaveAttribute("aria-selected", "true");
  await expect(shell.locator(".identify-workflow-steps")).toBeVisible();
});
