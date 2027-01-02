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

async function openRedesignedWorkspaceWithComic(page, workspace) {
  await page.setViewportSize({ width: 1440, height: 960 });
  await launchApp(page, { route: "/redesigned/" });
  await page.getByRole("button", { name: "Open files" }).click();
  await page.getByRole("checkbox", { name: comicPath }).check();
  await page.getByRole("button", { name: "Open selected files" }).click();
  await expect(page.locator(".selected-file").filter({ hasText: comicPath })).toBeVisible();
  await page.getByRole("button", { name: "Open menu" }).click();
  const drawer = page.getByRole("dialog", { name: "Navigation" });
  await drawer.getByRole("menuitem", { name: workspace, exact: true }).click();
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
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
  await expect(page.locator(".comic-summary-layout")).toHaveCount(0);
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
      const officialSeriesField = { field: "official_series", label: "Official series name", group: "Series identity", xml_tag: "OfficialSeries", control: "text", multiline: false, editable: true, bulk_editable: true, comicforge_extension: true };
      const officialIssueField = { field: "official_issue", label: "Official issue number", group: "Issue identity", xml_tag: "OfficialIssue", control: "text", multiline: false, editable: true, bulk_editable: true, comicforge_extension: true };
      const bulk_groups = [...groups.map(group => ({ title: group.bulk_title, fields: group.fields })), { title: "Series identity", fields: [officialSeriesField] }, { title: "Issue identity", fields: [officialIssueField] }];
      const editor_groups = [groups[0], groups[1], groups[2], groups[4], groups[3]];
      return json({ schema_version: "2.0", groups: editor_groups, bulk_groups, fields: [...groups.flatMap(group => group.fields), officialSeriesField, officialIssueField], page_types: ["FrontCover","InnerCover","Roundup","Story","Advertisement","Editorial","Letters","Preview","BackCover","Other","Deleted"], options: { format: ["Annual","Graphic Novel"], age_rating: ["Unknown","Teen"], black_and_white: ["Unknown","No","Yes"], manga: ["Unknown","No","Yes","YesAndRightToLeft"] } });
    }
    if (pathname === "/api/app-contract") {
      return json({
        version: 1,
        limits: { max_bulk_comic_items: 500 },
        rename: {
          default_format: "{series} #{issue} ({year})",
          default_issue_padding: 3,
          default_volume_padding: 2,
          padding_values: [0, 2, 3, 4, 5],
          format_max_length: 240,
        },
        auto_run: {
          job_statuses: ["queued", "running", "completed", "completed_with_errors", "failed", "cancel_requested", "cancelled"],
          active_job_statuses: ["queued", "running", "cancel_requested"],
          terminal_job_statuses: ["completed", "completed_with_errors", "failed", "cancelled"],
          error_job_statuses: ["completed_with_errors", "failed", "cancelled"],
          item_statuses: ["pending", "running", "saved", "unchanged", "unmatched", "failed", "skipped"],
        },
      });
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
    if (pathname === "/api/jobs" && method === "POST" && options.autoRunCompleted) {
      return json({ job_id: "browser-test-job" });
    }
    if (pathname === "/api/jobs/browser-test-job/updates" && options.autoRunCompleted) {
      const dryRun = Boolean(options.autoRunDryRun);
      return json({
        job: { id: "browser-test-job", status: "completed", options: { dry_run: dryRun, remove_completed_from_selection: false } },
        items: [{
          id: 1,
          path: options.autoRunItemPath ?? comicPath,
          status: dryRun ? "unchanged" : options.autoRunStatus ?? "unmatched",
          ...(dryRun ? { result: {
            outcome: "changes",
            proposed_updates: options.autoRunProposedUpdates ?? {},
            series_year: options.autoRunSeriesYear ?? "2024",
          } } : {}),
        }],
        events: [],
        next_after_id: 0,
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
          ? [
            { name: "Y The Last Man", path: "Y The Last Man", kind: "directory" },
            { name: comicPath, path: comicPath, kind: "file", size_bytes: 1024 },
          ]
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
    if (pathname === "/api/comics/save-metadata-with-cover" && method === "POST") {
      const result = options.saveMetadataWithCoverResult ?? {
        path: comicPath,
        cover_replaced: true,
        xml_action: "updated",
        write_method: "CBZ copy-and-patch",
        write_priority: "Preferred",
        inspection: structuredClone(inspection),
      };
      return json(result);
    }
    if (pathname === "/api/comics/save-metadata" && method === "POST") {
      const result = options.saveMetadataResult ?? {
        path: comicPath,
        xml_action: "updated",
        write_method: "CBZ copy-and-patch",
        write_priority: "Preferred",
        inspection: structuredClone(inspection),
      };
      return json(result);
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
            series: "Batman",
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
    if (pathname === "/api/comics/detect-double-pages") {
      return json({
        pages: [
          { archive_index: 0, image_size: 100, image_width: 900, image_height: 1400, double_page: true },
          { archive_index: 1, image_size: 200, image_width: 1800, image_height: 1200, double_page: true },
        ],
        scanned_count: 2,
        skipped_count: 0,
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
    if (pathname.includes("/cover") || pathname.includes("/page-preview") || pathname.includes("/page-lightbox")) {
      return route.fulfill({
        contentType: "image/svg+xml",
        body: '<svg xmlns="http://www.w3.org/2000/svg" width="2" height="3"><rect width="2" height="3" fill="#777"/></svg>',
      });
    }
    return json({});
  });

  await page.goto(options.route ?? "/");
  await expect(page.getByText("API connected")).toBeVisible();
  return state;
}


test("redesigned Auto Run is a direct workspace surface, not a modal", async ({ page }) => {
  await openRedesignedWorkspaceWithComic(page, "Auto Run");
  const surface = page.locator(".workspace-auto-run-surface");
  await expect(surface).toBeVisible();
  await expect(surface).toHaveAttribute("role", "region");
  await expect(surface).toHaveCSS("display", "flex");
  await expect(surface).toHaveCSS("flex-direction", "column");
  await expect(surface.locator(".workspace-tool-header")).toBeVisible();
  await expect(surface.getByRole("button", { name: "Close Auto Run" })).toHaveCount(0);
  await expect(surface.locator(".detail-modal, .workspace-embedded-modal")).toHaveCount(0);
});

test("redesigned Bulk Edit is a direct workspace surface, not a modal", async ({ page }) => {
  await openRedesignedWorkspaceWithComic(page, "Bulk Edit");
  const surface = page.locator(".workspace-bulk-edit-surface");
  await expect(surface).toBeVisible();
  await expect(surface).toHaveAttribute("role", "region");
  await expect(surface).toHaveCSS("display", "flex");
  await expect(surface).toHaveCSS("flex-direction", "column");
  await expect(surface.locator(".workspace-tool-header")).toBeVisible();
  await expect(surface.getByRole("button", { name: "Close bulk editor" })).toHaveCount(0);
  await expect(surface.locator(".detail-modal, .workspace-embedded-modal")).toHaveCount(0);
});

test("redesigned Rename is a direct workspace surface while its formatter remains a dialog", async ({ page }) => {
  await openRedesignedWorkspaceWithComic(page, "Rename");
  const surface = page.locator(".workspace-rename-surface");
  await expect(surface).toBeVisible();
  await expect(surface).toHaveAttribute("role", "region");
  await expect(surface).toHaveCSS("display", "flex");
  await expect(surface).toHaveCSS("flex-direction", "column");
  await expect(surface.locator(".workspace-tool-header")).toBeVisible();
  await expect(surface.getByRole("button", { name: "Close rename preview" })).toHaveCount(0);
  await expect(surface.locator(".detail-modal, .workspace-embedded-modal")).toHaveCount(0);
  await surface.getByRole("button", { name: "Open filename formatter" }).click();
  await expect(page.getByRole("dialog", { name: "Filename formatter" })).toBeVisible();
});

test("production Auto Run keeps its existing embedded modal presentation", async ({ page }) => {
  await launchApp(page);
  await openComic(page);
  await startWorkspaceAction(page, "Auto Run");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  const modal = page.locator(".detail-modal.auto-run-modal");
  await expect(modal).toBeVisible();
  await expect(modal.getByRole("button", { name: "Close Auto Run" })).toBeVisible();
  await expect(page.locator(".workspace-auto-run-surface")).toHaveCount(0);
});

test("Pages workspace edits display order and page fields through the shared ComicRecord", async ({ page }) => {
  const inspected = structuredClone(inspection);
  inspected.pages = ["001.jpg", "002.jpg"];
  inspected.metadata.pages = [
    { image: 0, type: "FrontCover", double_page: true, image_size: 0, image_width: -1, image_height: -1 },
    { image: 1, type: "Story", double_page: false, image_size: 0, image_width: -1, image_height: -1 },
  ];

  const state = await launchApp(page, { inspection: inspected });
  await openComic(page);
  await page.getByRole("button", { name: "Technical & Pages" }).click();

  await expect(page.getByText("2 page record(s)", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Open Pages workspace" }).click();
  const workspace = page.locator(".metadata-pages-editor");
  await expect(workspace).toBeVisible();
  await expect(workspace.getByRole("button", { name: "Back to Edit" })).toHaveCount(1);
  await expect(workspace.getByText("Archive image 1")).toBeVisible();
  await expect(workspace.getByText("Archive image 2")).toBeVisible();
  await expect(workspace.getByText("2 pages · 1 double-page spread", { exact: true })).toBeVisible();
  expect(state.requests.filter((request) => request.method === "POST" && request.pathname === "/api/comics/detect-double-pages")).toHaveLength(0);
  await workspace.getByRole("button", { name: "Auto Detect Double Pages" }).click();
  await expect(workspace.getByLabel("Double page for page 1")).toBeChecked();
  await expect(workspace.getByLabel("Double page for page 2")).toBeChecked();
  await expect(workspace.getByText("2 pages · 2 double-page spreads", { exact: true })).toBeVisible();
  await expect(workspace.getByText("Auto Detect: 1 new", { exact: true })).toBeVisible();
  await workspace.getByRole("button", { name: "Auto Detect Double Pages" }).click();
  await expect(workspace.getByText("Auto Detect: 0 new", { exact: true })).toBeVisible();
  await expect(workspace.getByText("2 pages · 2 double-page spreads", { exact: true })).toBeVisible();
  const pageThumbnail = workspace.getByRole("button", { name: "Enlarge preview for page 1" });
  await expect(pageThumbnail.locator("img")).toHaveAttribute("src", /\/api\/comics\/page-preview\?/);
  await pageThumbnail.click();
  const pageLightbox = workspace.getByRole("dialog", { name: "Enlarged page preview for archive image 1" });
  await expect(pageLightbox.locator("img")).toHaveAttribute("src", /\/api\/comics\/page-lightbox\?/);
  await pageLightbox.getByRole("button", { name: "Close enlarged page preview" }).click();

  await workspace.getByRole("button", { name: "Move page 1 down" }).click();
  await expect(workspace.locator(".metadata-pages-row").first()).toContainText("Archive image 2");
  await workspace.getByLabel("Type for page 1").selectOption("Advertisement");
  await workspace.getByLabel("Bookmark for page 1").fill("Midpoint");
  await workspace.getByLabel("Double page for page 1").check();

  await workspace.getByRole("button", { name: "Back to Edit" }).click();
  await expect(page.getByRole("button", { name: "Issue" })).toBeVisible();
  await clickWorkspaceOption(page, "Save");
  await expect.poll(() => state.requests.filter((request) =>
    request.method === "POST" && request.pathname === "/api/comics/save-metadata"
  ).length).toBe(1);

  const saveRequest = state.requests.find((request) =>
    request.method === "POST" && request.pathname === "/api/comics/save-metadata"
  );
  expect(saveRequest.body.updates.pages.map((item) => item.image)).toEqual([1, 0]);
  expect(saveRequest.body.updates.pages[1]).toMatchObject({
    type: "Advertisement",
    bookmark: "Midpoint",
    double_page: true,
    image_size: 200,
    image_width: 1800,
    image_height: 1200,
  });
  expect(saveRequest.body.updates.pages[0]).toMatchObject({
    double_page: true,
    image_size: 100,
    image_width: 900,
    image_height: 1400,
  });
});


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

  const layout = page.locator(".comic-summary-layout");
  const cover = layout.locator(".cover-column");
  const editor = layout.locator(".comic-metadata");
  await expect(page.locator(".detail-heading .eyebrow")).toHaveText("INDIVIDUAL EDITING");
  await expect(layout.locator(".detail-facts")).toHaveCount(0);
  await expect(cover).toBeVisible();
  await expect(editor).toBeVisible();

  const coverBounds = await cover.boundingBox();
  const editorBounds = await editor.boundingBox();
  expect(coverBounds).not.toBeNull();
  expect(editorBounds).not.toBeNull();
  expect(Math.abs(editorBounds.y - coverBounds.y)).toBeLessThan(80);
  expect(editorBounds.x).toBeGreaterThan(coverBounds.x + coverBounds.width - 1);

  await expect(editor.locator(".metadata-editor-tabs button")).toHaveText([
    "Issue",
    "Credits",
    "Story & Content",
    "Notes & Sources",
    "Technical & Pages",
  ]);
});


test("Edit workspace header does not repeat comic series, issue, publisher, or year", async ({ page }) => {
  await launchApp(page);
  await openComic(page);

  const heading = page.locator(".detail-heading");
  await expect(heading.locator(".eyebrow")).toHaveText("INDIVIDUAL EDITING");
  await expect(heading.locator("h2")).toHaveCount(0);
  await expect(heading.locator(".detail-heading-subtitle")).toHaveCount(0);
  await expect(page.locator(".comic-metadata")).toBeVisible();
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

  const layout = page.locator(".comic-summary-layout");
  await expect(layout.locator(".detail-facts")).toHaveCount(0);
  await expect(layout.locator(".cover-column")).toBeVisible();
  await expect(layout.locator(".comic-metadata")).toBeVisible();
  const coverBounds = await layout.locator(".cover-column").boundingBox();
  const editorBounds = await layout.locator(".comic-metadata").boundingBox();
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

  const autoRun = page.getByRole("region", { name: "BATCH IDENTIFY" });
  await expect(autoRun.getByText("Run configuration", { exact: true })).toBeVisible();
  await expect(autoRun.getByText("1 selected comic(s)", { exact: true })).toBeVisible();
  await expect(autoRun.locator(".auto-run-file-column")).toHaveCount(0);
  await expect(autoRun.locator(".auto-run-file-row")).toHaveCount(0);
  await expect(autoRun.getByText(comicPath, { exact: true })).toHaveCount(0);
  await autoRun.getByRole("button", { name: "Normal Run", exact: true }).click();
  const startButton = await workspaceOptionLocator(page, "Start");
  await expect(startButton).toBeEnabled();
  await expect(startButton).toHaveClass(/is-ready/);
  await startButton.click();

  await expect(autoRun.getByText("Run complete", { exact: true })).toBeVisible();
  await expect(startButton).toBeDisabled();
  await expect(startButton).toHaveCSS("box-shadow", "none");
  await expect(autoRun.locator(".auto-run-summary")).toBeVisible();
  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/jobs"
      && request.body?.items?.[0]?.path === comicPath
      && request.body?.options?.dry_run === false
  )).toBe(true);
});

test("Auto Run Dry Run proposals share pending changes with Edit and preserve per-comic drafts", async ({ page }) => {
  const inspected = structuredClone(inspection);
  inspected.pages = ["001.jpg", "002.jpg"];
  inspected.metadata.pages = [
    { image: 0, type: "FrontCover", double_page: true, image_size: 100, image_width: 900, image_height: 1400 },
    { image: 1, type: "Story", double_page: false, image_size: 200, image_width: 1800, image_height: 1200 },
  ];
  const state = await launchApp(page, {
    inspection: inspected,
    secondComic: true,
    autoRunCompleted: true,
    autoRunDryRun: true,
    autoRunItemPath: secondComicPath,
    autoRunProposedUpdates: {
      series: "Batman Dry Run Match",
      title: "The New Night",
      year: "2025",
      genre: "Superhero",
      characters: "Batman, Robin",
      pages: inspected.metadata.pages,
    },
    autoRunSeriesYear: "2025",
  });
  await openComics(page, [comicPath, secondComicPath]);
  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman Manual Draft");
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await startWorkspaceAction(page, "Auto Run");
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();

  const autoRun = page.getByRole("region", { name: "BATCH IDENTIFY" });
  await expect(autoRun).toBeVisible();
  await expect(autoRun.getByRole("button", { name: "Dry Run", exact: true })).toHaveClass(/active/);
  await expect(autoRun.getByRole("button", { name: "Normal Run", exact: true })).not.toHaveClass(/active/);
  await clickWorkspaceOption(page, "Start");
  await expect(autoRun.getByText("Run complete", { exact: true })).toBeVisible();
  await expect(autoRun.locator(".auto-run-summary")).toContainText("1 Changes");
  expect(state.requests.some((request) => request.method === "POST"
    && request.pathname === "/api/jobs" && request.body?.options?.dry_run === true)).toBe(true);

  await clickWorkspaceOption(page, "Edit");
  const pendingRow = page.locator(".selected-file-row").filter({ hasText: secondComicPath });
  const manualRow = page.locator(".selected-file-row").filter({ hasText: comicPath });
  await expect(pendingRow).toHaveClass(/pending-save/);
  await expect(pendingRow.locator(".file-status-label")).toHaveText("Changes");
  await expect(pendingRow).not.toHaveCSS("box-shadow", /rgb\(67, 189, 133\)/);
  await expect(manualRow).toHaveClass(/pending-save/);
  await expect(manualRow.locator(".file-status-label")).toHaveText("Changes");

  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await expect(page.getByRole("textbox", { name: "Series", exact: true })).toHaveValue("Batman Dry Run Match");
  await expect(page.getByRole("textbox", { name: "Series", exact: true })).toHaveClass(/metadata-value-replaced/);
  await page.getByRole("button", { name: "Technical & Pages" }).click();
  await expect(page.getByText("2 page record(s)", { exact: true })).toBeVisible();
  const pagesButton = page.getByRole("button", { name: "Open Pages workspace" });
  await expect(pagesButton).toBeEnabled();
  await pagesButton.click();
  const pagesWorkspace = page.locator(".metadata-pages-editor");
  await expect(pagesWorkspace).toBeVisible();
  await expect(pagesWorkspace.getByText("2 pages · 1 double-page spread", { exact: true })).toBeVisible();
  await pagesWorkspace.getByRole("button", { name: "Back to Edit" }).click();
  await page.getByRole("button", { name: "Issue" }).click();
  await expect(page.getByRole("textbox", { name: "Issue title", exact: true })).toHaveValue("The New Night");
  let proposalToggles = page.getByLabel("Use match");
  await expect(proposalToggles).toHaveCount(3);
  await expect(proposalToggles.nth(0)).toBeChecked();
  await expect(proposalToggles.nth(1)).toBeChecked();
  await proposalToggles.nth(1).uncheck();

  await page.locator(".metadata-editor-tabs button").filter({ hasText: /^Story & Content$/ }).click();
  await expect(page.getByRole("textbox", { name: "Genre", exact: true })).toHaveValue("Superhero");
  await expect(page.getByRole("textbox", { name: "Genre", exact: true })).toHaveClass(/metadata-value-new/);
  await expect(page.getByRole("textbox", { name: "Characters", exact: true })).toHaveValue("Batman, Robin");
  await expect(page.getByRole("textbox", { name: "Characters", exact: true })).toHaveClass(/metadata-value-new/);
  proposalToggles = page.getByLabel("Use match");
  await expect(proposalToggles).toHaveCount(2);
  await expect(proposalToggles.nth(0)).toBeChecked();
  await expect(proposalToggles.nth(1)).toBeChecked();

  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await expect(page.getByRole("textbox", { name: "Series", exact: true })).toHaveValue("Batman Manual Draft");
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await expect(page.getByRole("textbox", { name: "Series", exact: true })).toHaveValue("Batman Dry Run Match");
  proposalToggles = page.getByLabel("Use match");
  await expect(proposalToggles.nth(0)).toBeChecked();
  await expect(proposalToggles.nth(1)).not.toBeChecked();

  await clickWorkspaceOption(page, "Tags");
  await page.getByRole("button", { name: "Reject Changes", exact: true }).click();
  await expect(pendingRow).not.toHaveClass(/pending-save/);
  await expect(manualRow).toHaveClass(/pending-save/);
  await expect(page.getByRole("textbox", { name: "Series", exact: true })).toHaveValue("Batman");

  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await expect(page.getByRole("textbox", { name: "Series", exact: true })).toHaveValue("Batman Manual Draft");
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await expect(pendingRow).not.toHaveClass(/pending-save/);
  await expect(page.getByRole("textbox", { name: "Series", exact: true })).toHaveValue("Batman");
  await expect(page.getByRole("textbox", { name: "Issue title", exact: true })).toHaveValue("Night of the Owls");
  proposalToggles = page.getByLabel("Use match");
  for (const toggle of await proposalToggles.all()) await expect(toggle).not.toBeChecked();
});
test("Auto Run status labels are cleared when leaving its workspace", async ({ page }) => {
  await launchApp(page, { autoRunCompleted: true });
  await openComic(page);
  await startWorkspaceAction(page, "Auto Run");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const autoRun = page.getByRole("region", { name: "BATCH IDENTIFY" });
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
  const technicalPagesTab = page.getByRole("button", { name: "Technical & Pages" });
  await technicalPagesTab.click();
  await expect(technicalPagesTab.locator(".metadata-tab-change-dot")).toHaveCount(0);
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
  await expect(technicalPagesTab.locator(".metadata-tab-change-dot")).toHaveCount(1);
  await modal.getByRole("button", { name: "Close Replace Cover" }).click();
  await expect(modal).not.toBeVisible();
  await page.getByRole("button", { name: "Replace Cover" }).click();
  const reopened = page.getByRole("dialog", { name: "Replace Cover" });
  await expect(reopened.getByAltText("Selected replacement cover")).toBeVisible();
  const dropzone = reopened.getByRole("group", { name: /Drop an image here/ });
  await reopened.getByRole("button", { name: "Remove pending replacement" }).click();
  await expect(reopened.locator(".modal-footer").getByText("No replacement selected")).toBeVisible();
  await expect(technicalPagesTab.locator(".metadata-tab-change-dot")).toHaveCount(0);

  // The cover exception must not mask or replace an XML-driven indicator.
  await page.getByLabel("Black and white").selectOption("Yes");
  await expect(technicalPagesTab.locator(".metadata-tab-change-dot")).toHaveCount(1);
  const [coverChooserAfterMetadataChange] = await Promise.all([
    page.waitForEvent("filechooser"),
    reopened.getByRole("button", { name: "Browse Image" }).click(),
  ]);
  await coverChooserAfterMetadataChange.setFiles({ name: "replacement-again.png", mimeType: "image/png", buffer: imageBytes });
  await expect(reopened.getByAltText("Selected replacement cover")).toBeVisible();
  await reopened.getByRole("button", { name: "Remove pending replacement" }).click();
  await expect(technicalPagesTab.locator(".metadata-tab-change-dot")).toHaveCount(1);

  const unexpectedChooser = page.waitForEvent("filechooser", { timeout: 300 }).then(() => true).catch(() => false);
  await page.evaluate(() => {
    const transfer = new DataTransfer();
    transfer.items.add(new File(["pasted immediately"], "pasted-immediately.png", { type: "image/png" }));
    document.dispatchEvent(new ClipboardEvent("paste", { bubbles: true, cancelable: true, clipboardData: transfer }));
  });
  expect(await unexpectedChooser).toBe(false);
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
  await page.getByRole("button", { name: "Technical & Pages" }).click();

  const coverPreview = page.locator("img.cover-preview.large-cover");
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

test("Save All refreshes the active cover preview when a staged replacement is saved", async ({ page }) => {
  const savedInspection = structuredClone(inspection);
  savedInspection.metadata.series = "Batman Cover Updated";
  const state = await launchApp(page, {
    secondComic: true,
    saveMetadataWithCoverResult: {
      path: secondComicPath,
      cover_replaced: true,
      xml_action: "updated",
      write_method: "CBZ copy-and-patch",
      write_priority: "Preferred",
      inspection: savedInspection,
    },
  });
  await openComics(page, [comicPath, secondComicPath]);
  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman First");
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman Cover Updated");
  await page.getByRole("button", { name: "Technical & Pages" }).click();
  const coverPreview = page.locator("img.cover-preview.large-cover");
  const originalSrc = await coverPreview.getAttribute("src");
  await page.getByRole("button", { name: "Replace Cover" }).click();
  const modal = page.getByRole("dialog", { name: "Replace Cover" });
  const imageBytes = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jXioAAAAASUVORK5CYII=", "base64");
  const [chooser] = await Promise.all([page.waitForEvent("filechooser"), modal.getByRole("button", { name: "Browse Image" }).click()]);
  await chooser.setFiles({ name: "replacement.png", mimeType: "image/png", buffer: imageBytes });
  await modal.getByRole("button", { name: "Close Replace Cover" }).click();

  await page.getByRole("button", { name: "Save All (2)" }).click();
  await expect.poll(() => coverPreview.getAttribute("src")).not.toBe(originalSrc);
  await expect(coverPreview).toHaveAttribute("src", /&v=1$/);
  expect(state.requests.some((request) => request.pathname === "/api/comics/save-metadata-with-cover")).toBe(true);
  await expect(page.getByRole("button", { name: "Save All (2)" })).toHaveCount(0);
});

test("Save All writes each comic's complete current record through the shared save action", async ({ page }) => {
  const state = await launchApp(page, { secondComic: true });
  await openComics(page, [comicPath, secondComicPath]);

  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman First Record");
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman Second Record");

  const saveAll = page.getByRole("button", { name: "Save All (2)" });
  await expect(saveAll).toBeVisible();
  await saveAll.click();

  await expect.poll(() => state.requests.filter((request) =>
    request.method === "POST" && request.pathname === "/api/comics/save-metadata"
  ).length).toBe(2);
  const saves = state.requests.filter((request) =>
    request.method === "POST" && request.pathname === "/api/comics/save-metadata"
  );
  expect(saves.map((request) => request.body.updates.series).sort()).toEqual([
    "Batman First Record",
    "Batman Second Record",
  ]);
  for (const save of saves) {
    expect(save.body.updates.issue_number).toBe("1");
    expect(save.body.updates.title).toBe("Night of the Owls");
    expect(save.body.updates.writer).toBeNull();
    expect(save.body.updates.pages).toEqual([]);
  }
  await expect(page.getByRole("button", { name: "Save All (2)" })).toHaveCount(0);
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

test("Bulk Edit uses seven metadata tabs and preserves field selections across tabs", async ({ page }) => {
  await launchApp(page);
  await openComic(page);
  await startWorkspaceAction(page, "Bulk Edit");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const editor = page.getByRole("region", { name: "BATCH METADATA EDITING" });
  const tabs = editor.getByRole("tablist", { name: "Bulk edit metadata groups" });
  const issueTab = tabs.getByRole("tab", { name: "Issue", exact: true });
  await expect(tabs.getByRole("tab")).toHaveCount(7);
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


test("Bulk Edit exposes Official Series and sends it in the metadata update", async ({ page }) => {
  const state = await launchApp(page);
  await openComic(page);
  await startWorkspaceAction(page, "Bulk Edit");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const editor = page.getByRole("region", { name: "BATCH METADATA EDITING" });
  const tabs = editor.getByRole("tablist", { name: "Bulk edit metadata groups" });
  await tabs.getByRole("tab", { name: "Series identity", exact: true }).click();
  const officialSeries = editor.locator(".bulk-edit-field").filter({ hasText: "Official series name" });
  await expect(officialSeries).toBeVisible();
  await officialSeries.locator('input[type="checkbox"]').check();
  await officialSeries.locator('input:not([type="checkbox"])').fill("Batman Official");
  await tabs.getByRole("tab", { name: "Issue identity", exact: true }).click();
  const officialIssue = editor.locator(".bulk-edit-field").filter({ hasText: "Official issue number" });
  await expect(officialIssue).toBeVisible();
  await officialIssue.locator('input[type="checkbox"]').check();
  await officialIssue.locator('input:not([type="checkbox"])').fill("2");
  const startButton = await workspaceOptionLocator(page, "Start");
  await expect(startButton).toBeEnabled();
  await startButton.click();
  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/comics/save-metadata"
      && request.body?.updates?.official_series === "Batman Official"
      && request.body?.updates?.official_issue === "2"
  )).toBe(true);
  const save = state.requests.find((request) =>
    request.method === "POST" && request.pathname === "/api/comics/save-metadata"
  );
  expect(save.body.updates.series).toBe("Batman");
  expect(save.body.updates.official_issue).toBe("2");
  expect(save.body.updates.writer).toBeNull();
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
  const editor = page.getByRole("region", { name: "BATCH METADATA EDITING" });
  await editor.locator(".bulk-edit-field").filter({ hasText: "Issue title" }).locator('input[type="checkbox"]').check();
  await editor.locator(".bulk-edit-field").filter({ hasText: "Issue title" }).locator('input:not([type="checkbox"])').fill("Updated title");
  const startButton = await workspaceOptionLocator(page, "Start");
  await expect(startButton).toBeEnabled();
  await expect(startButton).toHaveClass(/is-ready/);
  await startButton.click();
  await saveStarted;
  await expectWorkspaceNavigationLock(page, true);
  releaseSave();
  await expectWorkspaceNavigationLock(page, false);
});

test("Rename filename formatter opens in a modal from the workspace header", async ({ page }) => {
  await launchApp(page);
  await openComic(page);
  await startWorkspaceAction(page, "Rename");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const workspace = page.getByRole("region", { name: "BATCH COMIC RENAMER" });
  await expect(workspace.locator(".rename-format-summary")).toHaveCount(0);
  const headerActions = workspace.locator(".rename-head-actions");
  await expect(headerActions.getByRole("button")).toHaveCount(2);
  const settingsButton = headerActions.getByRole("button", { name: "Open filename formatter" });
  await expect(settingsButton).toHaveAttribute("aria-expanded", "false");
  await settingsButton.click();

  const dialog = page.getByRole("dialog", { name: "Filename formatter" });
  await expect(dialog).toBeVisible();
  const settings = dialog.locator("#rename-format-editor");
  await expect(settings.getByRole("textbox", { name: "Format" })).toHaveValue("{series} #{issue} ({year})");
  await expect(settings.locator(".rename-field-tokens")).toBeVisible();
  await expect(settings.locator(".cache-location").filter({ hasText: "Live example:" })).toBeVisible();
  await expect(workspace).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(workspace).toBeVisible();

  await settingsButton.click();
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: "Done" }).click();
  await expect(dialog).toHaveCount(0);

  await settingsButton.click();
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: "Close filename formatter" }).click();
  await expect(dialog).toHaveCount(0);

  await settingsButton.click();
  await expect(dialog).toBeVisible();
  await page.locator(".rename-format-backdrop").click({ position: { x: 2, y: 2 } });
  await expect(dialog).toHaveCount(0);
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
  const startButton = await workspaceOptionLocator(page, "Start");
  await expect(startButton).toBeEnabled();
  await expect(startButton).toHaveClass(/is-ready/);
  await startButton.click();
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
  const workspace = page.getByRole("region", { name: "FILE MANAGEMENT" });
  await expect(workspace.getByText("Batman → Batman")).toBeVisible();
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
  const saveRequest = state.requests.find((request) => request.pathname === "/api/comics/save-metadata");
  expect(saveRequest).toBeTruthy();
  expect(saveRequest.search).toBe("");
  expect(saveRequest.body.updates.series).toBe("Batman Revised");
  expect("official_series" in saveRequest.body.updates).toBe(true);
  expect("pages" in saveRequest.body.updates).toBe(true);
  expect(state.requests.some((request) => request.pathname === "/api/comics/metadata-comparison")).toBe(false);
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

test("file and directory inspection show visible activity while requests are running", async ({ page }) => {
  const state = await launchApp(page, { directoryInspection: true });
  const delayRequest = async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 350));
    await route.fallback();
  };
  await page.route("**/api/comics/inspect-mapped", delayRequest);
  await page.route("**/api/comics/discover-folder**", delayRequest);

  await page.getByRole("button", { name: "Open files" }).click();
  let picker = page.getByRole("dialog", { name: "Open files" });
  await picker.getByRole("checkbox", { name: comicPath }).check();
  await picker.getByRole("button", { name: "Open selected files" }).click();
  await expect(picker.getByTestId("inspection-loading")).toBeVisible();
  await expect(picker.getByTestId("inspection-loading")).toContainText("Inspecting selected comics");
  await expect(picker.getByTestId("inspection-loading")).toBeHidden();
  await expect(page.locator(".detail-heading")).toBeVisible();

  await page.getByRole("button", { name: "Open dir" }).click();
  picker = page.getByRole("dialog", { name: "Open directory" });
  await picker.getByRole("button", { name: "Y The Last Man", exact: true }).click();
  await picker.getByRole("button", { name: "Open this directory" }).click();
  await expect(picker.getByTestId("inspection-loading")).toBeVisible();
  await expect(picker.getByTestId("inspection-loading")).toContainText("Finding and inspecting comics");
  await expect(picker.getByTestId("inspection-loading")).toBeHidden();
  await expect(page.locator(".detail-heading")).toBeVisible();

  await page.getByRole("button", { name: "Open files" }).click();
  picker = page.getByRole("dialog", { name: "Open files" });
  await picker.locator(".file-row").filter({ hasText: comicPath }).dblclick();
  await expect(page.locator(".inspection-loading")).toBeVisible();
  await expect(page.locator(".inspection-loading")).toContainText("Inspecting selected comics");
  await expect(page.locator(".inspection-loading")).toBeHidden();
  await expect(page.locator(".detail-heading")).toBeVisible();

  expect(state.requests.some((request) => request.pathname === "/api/comics/inspect-mapped")).toBe(true);
  expect(state.requests.some((request) => request.pathname === "/api/comics/discover-folder")).toBe(true);
});

test("Identify opens inline beside the desktop file list and marks its menu option active", async ({ page }) => {
  await launchApp(page);
  await openComic(page);

  const nav = page.locator(".desktop-workspace-nav");
  await clickWorkspaceOption(page, "Identify");

  const workspace = page.locator(".identify-workspace");
  await expect(workspace).toBeVisible();
  await expect(workspace.locator(".identify-head .eyebrow")).toHaveText("STEP 1 - Choose the correct series");
  await expect(page.getByRole("dialog", { name: "Identify comic" })).toHaveCount(0);
  await expect(page.locator(".selected-files-panel")).toBeVisible();
  await expect(page.locator(".metadata-editor")).toHaveCount(0);
  await expect(await workspaceOptionLocator(page, "Identify")).toHaveAttribute("aria-current", "page");
  await expect(workspace.locator(".identify-workflow-steps")).toContainText("Series");
  await expect(workspace.locator(".identify-workflow-steps")).toContainText("Issues");
  await expect(workspace.locator(".identify-workflow-steps")).toContainText("Review");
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
  await workspace.getByRole("button", { name: "Close identification" }).click();
  await expect(workspace).toHaveCount(0);
  await expect(page.locator(".metadata-editor")).toBeVisible();
});


test("Identify proposals remain available independently for multiple unsaved comics", async ({ page }) => {
  await page.setViewportSize({ width: 1536, height: 1024 });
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
    await expect(dialog.locator(".series-result-card").first()).toBeVisible();
    await expect(dialog.locator(".identify-context-strip")).toHaveCount(0);
    await expect(dialog.locator(".activity-toggle")).toHaveCount(0);
    await expect(dialog.locator(".identify-workflow-steps")).toContainText("Series");
    await expect(dialog.locator(".identify-workflow-steps")).toContainText("Issues");
    await expect(dialog.locator(".identify-workflow-steps")).toContainText("Review");
    const activityButton = page.locator(".activity-summary");
    await expect(activityButton).toContainText("Choose series");
    await activityButton.click();
    const activityCenter = page.getByRole("dialog", { name: "Activity Center" });
    const identifyActivity = activityCenter.locator(".activity-item").filter({ hasText: "Identify" }).first();
    await expect(identifyActivity).toContainText("Choose series");
    await expect(identifyActivity.locator(".activity-detail")).toContainText("Using metadata extracted when the file was opened.");
    await activityCenter.getByRole("button", { name: "Close Activity Center" }).click();
    await dialog.locator(".series-result-card").filter({ hasText: volumeName }).click();
    const issue = dialog.getByRole("option", { name: /#1/ });
    await expect(issue).toBeVisible();
    await issue.click();
    await expect(dialog.locator(".identify-head .eyebrow")).toHaveText("COMICVINE IDENTIFICATION");
    await expect(dialog.getByRole("button", { name: "Back to series", exact: true })).toHaveCount(0);
    await expect(dialog.locator(".identify-footer").getByRole("button")).toHaveCount(0);
    const stageTwoHeaderActions = dialog.locator(".identify-head-actions");
    await expect(stageTwoHeaderActions.getByRole("button")).toHaveCount(2);
    await expect(stageTwoHeaderActions.getByRole("button", { name: "Review match", exact: true })).toBeEnabled();
    await expect(stageTwoHeaderActions.getByRole("button", { name: "Close identification", exact: true })).toBeVisible();
    await stageTwoHeaderActions.getByRole("button", { name: "Review match", exact: true }).click();
    await expect(dialog.locator(".identify-head .eyebrow")).toHaveText("STEP 3 - Review candidate match");
    await expect(dialog.getByRole("button", { name: "Back to issues", exact: true })).toHaveCount(0);
    await expect(dialog.locator(".identify-footer").getByRole("button")).toHaveCount(0);
    const stageThreeHeaderActions = dialog.locator(".identify-head-actions");
    await expect(stageThreeHeaderActions.getByRole("button")).toHaveCount(2);
    const reviewCovers = dialog.locator(".review-cover-pair > div");
    await expect(reviewCovers).toHaveCount(2);
    const coverBounds = await reviewCovers.last().boundingBox();
    const acceptButton = stageThreeHeaderActions.getByRole("button", { name: "Accept", exact: true });
    const actionBounds = await acceptButton.boundingBox();
    expect(coverBounds).not.toBeNull();
    expect(actionBounds).not.toBeNull();
    expect(coverBounds.y + coverBounds.height).toBeLessThanOrEqual(1024);
    expect(actionBounds.y + actionBounds.height).toBeLessThanOrEqual(1024);
    await acceptButton.click();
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
  await expect(editOfficialSeries).toHaveClass(/metadata-value-replaced/);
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
  expect(save.body.updates.series).toBe("Batman");
  expect(save.body.updates.official_series).toBe("TMNT");
});

test("saving a visible field retains the hidden Official Series value", async ({ page }) => {
  const customInspection = structuredClone(inspection);
  customInspection.metadata.official_series = "Teenage Mutant Ninja Turtles";
  const state = await launchApp(page, { inspection: customInspection });
  await openComic(page);
  const editOfficialSeries = page.getByRole("button", { name: "Edit official series name" });
  await expect(editOfficialSeries).toHaveAttribute("aria-expanded", "false");
  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman Revised");
  await clickWorkspaceOption(page, "Save");

  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/comics/save-metadata"
  )).toBe(true);
  const save = state.requests.find((request) =>
    request.method === "POST" && request.pathname === "/api/comics/save-metadata"
  );
  expect(save.body.updates.series).toBe("Batman Revised");
  expect(save.body.updates.official_series).toBe("Teenage Mutant Ninja Turtles");
});


test("Official series pencil reflects pending field color", async ({ page }) => {
  const customInspection = structuredClone(inspection);
  customInspection.metadata.official_series = "";
  await launchApp(page, { inspection: customInspection });
  await openComic(page);
  const editOfficialSeries = page.getByRole("button", { name: "Edit official series name" });
  await expect(editOfficialSeries).not.toHaveClass(/metadata-value-new|metadata-value-replaced/);
  await editOfficialSeries.click();
  await page.getByRole("button", { name: "Copy Series into Official series name" }).click();
  await expect(page.getByRole("textbox", { name: "Official series name" })).toHaveValue("Batman");
  await expect(editOfficialSeries).toHaveClass(/metadata-value-new/);
  await page.getByRole("textbox", { name: "Official series name" }).fill("Detective Comics");
  await expect(editOfficialSeries).toHaveClass(/metadata-value-new/);
});

test("Official issue editor mirrors Official Series pencil, copy, and save behavior", async ({ page }) => {
  const customInspection = structuredClone(inspection);
  customInspection.metadata.issue_number = "1-2";
  customInspection.metadata.official_issue = "2";
  const state = await launchApp(page, { inspection: customInspection });
  await openComic(page);
  const editOfficialIssue = page.getByRole("button", { name: "Edit official issue number" });
  await expect(editOfficialIssue).toBeVisible();
  await expect(editOfficialIssue).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByRole("button", { name: "Copy Issue number into Official issue number" })).toHaveCount(0);
  await editOfficialIssue.click();
  const officialIssue = page.getByRole("textbox", { name: "Official issue number" });
  await expect(officialIssue).toHaveValue("2");
  const copyIssue = page.getByRole("button", { name: "Copy Issue number into Official issue number" });
  await expect(copyIssue).toBeVisible();
  await copyIssue.click();
  await expect(officialIssue).toHaveValue("1-2");
  await expect(editOfficialIssue).toHaveClass(/metadata-value-replaced/);
  await officialIssue.fill("3");
  await clickWorkspaceOption(page, "Save");
  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/comics/save-metadata"
      && request.body?.updates?.official_issue === "3"
  )).toBe(true);
  const save = state.requests.find((request) =>
    request.method === "POST" && request.pathname === "/api/comics/save-metadata"
  );
  expect(save.body.updates.issue_number).toBe("1-2");
  expect(save.body.updates.official_issue).toBe("3");
});


test("manual ComicVine search prefers OfficialIssue and falls back to Number", async ({ page }) => {
  const customInspection = structuredClone(inspection);
  customInspection.metadata.issue_number = "1-2";
  customInspection.metadata.official_issue = "2";
  const state = await launchApp(page, { inspection: customInspection });
  await openComic(page);
  await clickWorkspaceOption(page, "Identify");
  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/providers/comicvine/search"
  )).toBe(true);
  const search = state.requests.find((request) =>
    request.method === "POST" && request.pathname === "/api/providers/comicvine/search"
  );
  expect(search.body.issue_number).toBe("2");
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

test("legacy migration notice names its source and only mentions retained MetronInfo", async ({ page }) => {
  const metronInspection = structuredClone(inspection);
  metronInspection.repairs_applied = ["legacy_metadata"];
  metronInspection.legacy_metadata_migration = { migrated: true, source_formats: ["MetronInfo"] };
  await launchApp(page, { inspection: metronInspection });
  await openComic(page);

  const notice = page.locator(".inspection-repair-notice");
  await expect(notice).toContainText("Embedded metadata from MetronInfo was moved into the current ComicInfo.xml standard.");
  await expect(notice).toContainText("The MetronInfo file was retained in the archive.");

  const cometPage = await page.context().newPage();
  const cometInspection = structuredClone(inspection);
  cometInspection.repairs_applied = ["legacy_metadata"];
  cometInspection.legacy_metadata_migration = { migrated: true, source_formats: ["CoMet"] };
  await launchApp(cometPage, { inspection: cometInspection });
  await openComic(cometPage);

  const cometNotice = cometPage.locator(".inspection-repair-notice");
  await expect(cometNotice).toContainText("Embedded metadata from CoMet was moved into the current ComicInfo.xml standard.");
  await expect(cometNotice).not.toContainText("retained in the archive");
  await cometPage.close();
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
  const latestSettingsWrite = () => state.requests
    .filter((request) => request.method === "PUT" && request.pathname === "/api/settings")
    .at(-1)?.body;
  await expect.poll(latestSettingsWrite).toMatchObject({
    rename_format: "{series} Vol {volume} #{issue}",
    issue_padding: 4,
    volume_padding: 3,
  });
  await expect(settings.getByText("Settings: Saved", { exact: true })).toBeVisible();

  const settingsReadsBeforeReload = state.requests.filter((request) =>
    request.method === "GET" && request.pathname === "/api/settings"
  ).length;
  const settingsWritesBeforeReload = state.requests.filter((request) =>
    request.method === "PUT" && request.pathname === "/api/settings"
  ).length;
  const reloadedSettingsResponse = page.waitForResponse((response) =>
    response.url().endsWith("/api/settings") && response.request().method() === "GET"
  );
  await page.reload();
  const settingsResponse = await reloadedSettingsResponse;
  expect((await settingsResponse.json()).settings).toMatchObject({
    rename_format: "{series} Vol {volume} #{issue}",
    issue_padding: 4,
    volume_padding: 3,
  });
  await expect.poll(() => state.requests.filter((request) =>
    request.method === "GET" && request.pathname === "/api/settings"
  ).length).toBe(settingsReadsBeforeReload + 1);
  await page.getByRole("button", { name: "Settings" }).click();
  settings = page.getByRole("dialog", { name: "Settings" });
  await settings.getByRole("button", { name: "File renaming" }).click();
  await expect(settings.getByText("Settings: Saved", { exact: true })).toBeVisible();
  await expect(settings.getByRole("textbox", { name: "Format" })).toHaveValue("{series} Vol {volume} #{issue}");
  await expect(settings.getByLabel("Issue number padding")).toHaveValue("4");
  await expect(settings.getByLabel("Volume number padding")).toHaveValue("3");
  await page.waitForTimeout(600);
  expect(state.requests.filter((request) =>
    request.method === "PUT" && request.pathname === "/api/settings"
  )).toHaveLength(settingsWritesBeforeReload);
});

test("Rename workspace formatting is temporary and does not change saved defaults", async ({ page }) => {
  const state = await launchApp(page);
  await openComic(page);
  await startWorkspaceAction(page, "Rename");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await page.getByRole("button", { name: "Open filename formatter" }).click();

  const formatter = page.getByRole("dialog", { name: "Filename formatter" });
  await expect(formatter.getByText("These settings apply only to this rename job.", { exact: false })).toBeVisible();
  await formatter.getByRole("textbox", { name: "Format" }).fill("{series} TEMP #{issue}");
  await expect(formatter.getByText("Applies to this rename job only.", { exact: true })).toBeVisible();
  await expect.poll(() => state.requests.some((request) =>
    request.method === "POST" && request.pathname === "/api/comics/rename-preview"
      && request.body?.format === "{series} TEMP #{issue}"
  )).toBe(true);

  await page.waitForTimeout(700);
  expect(state.settings.rename_format).toBe("{series} #{issue} ({year})");
  expect(state.requests.some((request) =>
    request.method === "PUT" &&
    request.pathname === "/api/settings" &&
    request.body?.rename_format === "{series} TEMP #{issue}"
  )).toBe(false);

  await formatter.getByRole("button", { name: "Done" }).click();
  await page.getByRole("button", { name: "Settings" }).click();
  const settings = page.getByRole("dialog", { name: "Settings" });
  await settings.getByRole("button", { name: "File renaming" }).click();
  await expect(settings.getByRole("textbox", { name: "Format" })).toHaveValue("{series} #{issue} ({year})");
});

test("unsaved metadata changes block adding a comic to Rename or Move", async ({ page }) => {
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

test("Bulk Edit can select comics with pending Edit changes", async ({ page }) => {
  await launchApp(page, { secondComic: true });
  await openComics(page, [comicPath, secondComicPath]);

  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman: Pending Edit");
  await startWorkspaceAction(page, "Bulk Edit");
  await page.getByRole("button", { name: "Select All" }).click();

  await expect(page.locator(".selected-file").filter({ hasText: comicPath })).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".selected-file").filter({ hasText: secondComicPath })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("dialog", { name: "Unsaved metadata changes" })).not.toBeVisible();
  await expect(page.getByRole("region", { name: "BATCH METADATA EDITING" })).toBeVisible();
});

test("pending Edit drafts show Changes labels on their comic after returning from Auto Run", async ({ page }) => {
  await launchApp(page, { secondComic: true });
  await openComics(page, [comicPath, secondComicPath]);

  const pendingRow = page.locator(".selected-file-row").filter({ hasText: secondComicPath });
  const cleanRow = page.locator(".selected-file-row").filter({ hasText: comicPath });
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await page.getByRole("textbox", { name: "Series", exact: true }).fill("Batman: Unsaved Draft");

  await expect(pendingRow).toHaveClass(/pending-save/);
  await expect(pendingRow.locator(".file-status-label")).toHaveText("Changes");
  await expect(pendingRow).not.toHaveCSS("background-color", "rgb(27, 58, 48)");
  await expect(cleanRow).not.toHaveClass(/pending-save/);

  await clickWorkspaceOption(page, "Auto Run");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await clickWorkspaceOption(page, "Edit");

  // The multi-comic return activates the first row, while the Changes label
  // remains attached to the second comic that still has an unsaved draft.
  await expect(page.locator(`.selected-file[data-file-index="0"]`)).toHaveAttribute("aria-pressed", "true");
  await expect(pendingRow).toHaveClass(/pending-save/);
  await expect(pendingRow.locator(".file-status-label")).toHaveText("Changes");
  await expect(pendingRow).not.toHaveCSS("background-color", "rgb(23, 51, 41)");
  await expect(cleanRow).not.toHaveClass(/pending-save/);

  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await expect(page.getByRole("textbox", { name: "Series", exact: true })).toHaveValue("Batman: Unsaved Draft");
});

test("bulk edit uses the header X to close after saving without a Done button", async ({ page }) => {
  await launchApp(page);
  await openComic(page);

  await startWorkspaceAction(page, "Bulk Edit");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const editor = page.getByRole("region", { name: "BATCH METADATA EDITING" });
  await editor.locator(".bulk-edit-field").filter({ hasText: "Issue title" }).locator('input[type="checkbox"]').check();
  await editor.locator(".bulk-edit-field").filter({ hasText: "Issue title" }).locator('input:not([type="checkbox"])').fill("Updated title");
  await clickWorkspaceOption(page, "Start");

  await expect(editor.getByText("Bulk edit complete")).toBeVisible();
  await expect(editor.getByRole("button", { name: "Done", exact: true })).toHaveCount(0);
  await expect(editor.getByRole("button", { name: "Cancel", exact: true })).toHaveCount(0);
  await editor.getByRole("button", { name: "Close bulk editor" }).click();
  await expect(editor).not.toBeVisible();
});

test("bulk edit asks for confirmation before clearing a selected field", async ({ page }) => {
  const state = await launchApp(page);
  await openComic(page);

  await startWorkspaceAction(page, "Bulk Edit");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();

  const editor = page.getByRole("region", { name: "BATCH METADATA EDITING" });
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

  await expect(page.locator(".rename-modal .eyebrow")).toHaveText("BATCH COMIC RENAMER");
  const manualFilename = page.getByRole("textbox", { name: "New filename for Batman 001.cbz" });
  await expect(manualFilename).toHaveValue("Batman #001 (2024)");
  const previewsBeforeTyping = state.requests.filter((request) =>
    request.method === "POST" && request.pathname === "/api/comics/rename-preview"
  ).length;
  await manualFilename.fill("Batman Special");
  await manualFilename.fill("Batman Special Edition");
  await expect.poll(() => state.requests.filter((request) =>
    request.method === "POST" && request.pathname === "/api/comics/rename-preview"
      && request.body?.filename_overrides?.[comicPath] === "Batman Special Edition"
  ).length).toBe(1);
  expect(state.requests.filter((request) =>
    request.method === "POST" && request.pathname === "/api/comics/rename-preview"
  ).length - previewsBeforeTyping).toBe(1);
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

test("startup does not show a missed Auto Run completion popup", async ({ page }) => {
  const state = await launchApp(page);
  await openComic(page);

  await expect(page.getByRole("dialog", { name: "Auto Run completed while you were away" })).not.toBeVisible();
  expect(state.requests.some((request) => request.pathname === "/api/jobs/latest-finished")).toBe(false);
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
  await expect(dialog.locator(".identify-head .eyebrow")).toHaveText("STEP 1 - Choose the correct series");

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

  const workspace = page.getByRole("region", { name: "FILE MANAGEMENT" });
  await expect(workspace.getByText("Batman → No saved destination")).toBeVisible();
  await expect(workspace.locator(".move-preview-details .rename-conflict")).toHaveCount(0);
  await expect(workspace.locator(".move-row-actions small")).toHaveCount(0);
  await workspace.getByRole("button", { name: "Choose destination folder" }).click();

  const picker = page.getByRole("dialog", { name: "Choose destination folder" });
  await expect(picker).toBeVisible();
  await picker.getByRole("button", { name: "Batman", exact: true }).click();
  await picker.getByRole("button", { name: "Use this folder" }).click();

  await expect(workspace.getByText("Batman → No saved destination")).toBeVisible();
  await expect(workspace.getByText("Proposed path: Batman/Batman 001.cbz")).toBeVisible();
  const moveButton = await workspaceOptionLocator(page, "Start");
  await expect(moveButton).toBeEnabled();
  await expect(moveButton).toHaveClass(/is-ready/);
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
  await expect(completed.getByRole("button", { name: "Choose destination folder" })).toHaveCount(0);
  await expect(await workspaceOptionLocator(page, "Start")).toBeDisabled();
  await expect(page.locator(".selected-file").filter({ hasText: comicPath })).toHaveCount(0);
  await expect(page.locator(".selected-file-row")).toHaveCount(0);
  await startWorkspaceAction(page, "Edit");

  await page.locator(".activity-summary").click();
  const activity = page.getByRole("dialog", { name: "Activity Center" });
  const moveActivity = activity.locator(".activity-job").filter({ hasText: "Move completed: 1 comic(s) moved" });
  await expect(moveActivity).toBeVisible();
  await expect(moveActivity.locator(".activity-job-details")).toHaveCount(0);
  await moveActivity.getByRole("button").click();
  await expect(moveActivity.locator(".activity-job-details")).toContainText("Batman 001.cbz");
  await expect(moveActivity.locator(".activity-job-details")).toContainText("Batman/Batman 001.cbz");
});


test("Move can apply a chosen destination to every selected comic in the same series", async ({ page }) => {
  const state = await launchApp(page, { moveFolderPicker: true, secondComic: true, moveRememberedDestination: "Saved/Batman" });
  await page.getByRole("button", { name: "Open files" }).click();
  const filePicker = page.getByRole("dialog", { name: "Open files" });
  await filePicker.getByRole("checkbox", { name: comicPath }).check();
  await filePicker.getByRole("checkbox", { name: secondComicPath }).check();
  await filePicker.getByRole("button", { name: "Open selected files" }).click();
  await expect(page.locator(".detail-heading .eyebrow")).toBeVisible();

  await startWorkspaceAction(page, "Move");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  const workspace = page.getByRole("region", { name: "FILE MANAGEMENT" });
  await expect(workspace.getByText("Batman → Saved/Batman")).toHaveCount(2);
  await workspace.getByRole("button", { name: "Choose destination folder" }).first().click();

  const picker = page.getByRole("dialog", { name: "Choose destination folder" });
  const applyToSeries = picker.getByRole("checkbox", { name: "Apply to all selected comics in this series" });
  await expect(applyToSeries).toBeChecked();
  await picker.getByRole("button", { name: "Batman", exact: true }).click();
  await picker.getByRole("button", { name: "Use this folder" }).click();

  await expect(workspace.getByText("Batman → Saved/Batman")).toHaveCount(2);
  await expect.poll(() => {
    const previews = state.requests.filter((request) =>
      request.method === "POST" && request.pathname === "/api/comics/move-preview"
    );
    const destinations = previews.at(-1)?.body?.destinations ?? {};
    return destinations[comicPath] === "Batman" && destinations[secondComicPath] === "Batman";
  }).toBe(true);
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

  const workspace = page.getByRole("region", { name: "FILE MANAGEMENT" });
  await expect(workspace.getByText("Batman → Batman")).toBeVisible();
  await workspace.getByRole("button", { name: "Choose destination folder" }).click();
  const picker = page.getByRole("dialog", { name: "Choose destination folder" });
  await picker.getByRole("button", { name: "Custom", exact: true }).click();
  await picker.getByRole("button", { name: "Use this folder" }).click();
  await expect(workspace.getByText("Batman → Batman", { exact: true })).toBeVisible();

  await expect(workspace.getByRole("button", { name: /Clear override|Use saved destination/ })).toHaveCount(0);
  await selectedComic.click();
  await expect(workspace.getByText("Select comics to move")).toBeVisible();

  await selectedComic.click();
  await expect(workspace.getByText("Batman → Batman")).toBeVisible();
  const previews = state.requests.filter((request) =>
    request.method === "POST" && request.pathname === "/api/comics/move-preview"
  );
  expect(previews.at(-1)?.body?.destinations?.[comicPath]).toBeUndefined();
  await expect(workspace.getByRole("button", { name: /Clear override|Use saved destination/ })).toHaveCount(0);
});


test("Move selection uses the existing save-before-select confirmation for pending metadata", async ({ page }) => {
  const state = await launchApp(page);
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
  await expect(page.getByRole("region", { name: "FILE MANAGEMENT" })).toHaveCount(1);

  await page.setViewportSize({ width: 680, height: 844 });
  await expect(page.getByRole("region", { name: "FILE MANAGEMENT" })).toBeVisible();
  await page.locator(".mobile-file-drawer-handle[aria-label='Close file selection']").click();
  await expect(page.getByRole("region", { name: "FILE MANAGEMENT" })).toBeVisible();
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
  const autoRunWorkspace = page.getByRole("region", { name: "BATCH IDENTIFY" });
  await expect(autoRunWorkspace).toBeVisible();
  await expect(autoRunWorkspace.getByText("Run configuration", { exact: true })).toBeVisible();
  await expect(autoRunWorkspace.locator(".auto-run-config-column")).toBeVisible();
  await expect(autoRunWorkspace.locator(".auto-run-file-column")).toHaveCount(0);
  await expect(page.locator(".selected-files-panel")).toBeHidden();
  await expect(page.getByRole("dialog", { name: "Auto Run" })).toHaveCount(0);
  await page.getByRole("button", { name: "Close Auto Run" }).click();

  await startMobileWorkspaceAction(page, "Bulk Edit");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await page.locator(".mobile-file-drawer-handle[aria-label='Close file selection']").click();
  await expect(page.getByRole("region", { name: "BATCH METADATA EDITING" })).toBeVisible();
  await expect(page.locator(".selected-files-panel")).toBeHidden();
  await expect(page.getByRole("dialog", { name: "Bulk edit comics" })).toHaveCount(0);
});

test("mobile Rename filename formatter opens in a modal", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page);
  await openComic(page);

  const nav = page.locator(".mobile-bottom-nav");
  await startMobileWorkspaceAction(page, "Rename");
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await page.locator(".mobile-file-drawer-handle[aria-label='Close file selection']").click();

  const workspace = page.getByRole("region", { name: "BATCH COMIC RENAMER" });
  await expect(workspace).toBeVisible();
  await workspace.getByRole("button", { name: "Open filename formatter" }).click();
  const formatter = page.getByRole("dialog", { name: "Filename formatter" });
  await expect(formatter).toBeVisible();
  await expect(formatter.getByRole("textbox", { name: "Format" })).toBeVisible();
  await expect(formatter.getByRole("button", { name: "{officialseries}" })).toBeVisible();
  await expect(formatter.getByRole("button", { name: "Done" })).toBeVisible();
  await formatter.getByRole("button", { name: "Done" }).click();
  await expect(formatter).toHaveCount(0);
});

test("mobile Move waits for file selection before opening its existing workspace", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page, { secondComic: true });
  await openComics(page, [comicPath, secondComicPath]);
  const handle = page.locator(".mobile-file-drawer-handle");
  const workspaceColumns = page.locator(".workspace-columns");
  const nav = page.locator(".mobile-bottom-nav");
  await startMobileWorkspaceAction(page, "Move");
  await expect(page.getByRole("heading", { name: "Select Files for Action" })).toBeVisible();
  await page.locator(".selected-file").filter({ hasText: comicPath }).click();
  await page.locator(".selected-file").filter({ hasText: secondComicPath }).click();
  await expect(page.getByRole("region", { name: "FILE MANAGEMENT" })).toHaveCount(1);
  await expect(page.locator(".mobile-file-drawer-backdrop")).toBeVisible();

  const drawer = page.locator(".selected-files-panel");
  await expect.poll(async () => {
    const drawerBox = await drawer.boundingBox();
    const handleBox = await handle.boundingBox();
    return drawerBox && handleBox
      ? Math.abs(handleBox.x + handleBox.width / 2 - drawerBox.x - drawerBox.width)
      : Number.POSITIVE_INFINITY;
  }).toBeLessThan(2);

  await handle.click();
  await expect(page.getByRole("region", { name: "FILE MANAGEMENT" })).toBeVisible();
  await expect(page.locator(".selected-files-panel")).toBeHidden();
  await expect.poll(async () => {
    const columnsBox = await workspaceColumns.boundingBox();
    const handleBox = await handle.boundingBox();
    return columnsBox && handleBox
      ? Math.abs(handleBox.x + handleBox.width / 2 - (columnsBox.x - 0.5))
      : Number.POSITIVE_INFINITY;
  }).toBeLessThan(2);
  await expect(page.getByRole("dialog", { name: "Move selected comics" })).toHaveCount(0);
});

test("desktop landscape workspace fills the visible viewport after rotating from mobile", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await launchApp(page);
  await expect(page.locator("nav.mobile-bottom-nav")).toBeVisible();

  await page.setViewportSize({ width: 844, height: 390 });
  await expect(page.locator("nav.desktop-workspace-nav")).toBeVisible();
  await expect(page.locator("nav.mobile-bottom-nav")).toBeHidden();

  const shell = page.locator(".app-shell");
  const workspace = page.locator(".workspace-content");
  const columns = page.locator(".workspace-columns");
  await expect.poll(async () => {
    const shellHeight = await shell.evaluate((element) => element.getBoundingClientRect().height);
    const visibleHeight = await page.evaluate(() => window.visualViewport?.height ?? window.innerHeight);
    return Math.abs(shellHeight - visibleHeight);
  }).toBeLessThan(2);

  await expect.poll(async () => {
    const workspaceBox = await workspace.boundingBox();
    const columnsBox = await columns.boundingBox();
    const paddingBottom = await workspace.evaluate((element) =>
      Number.parseFloat(getComputedStyle(element).paddingBottom) || 0
    );
    return workspaceBox && columnsBox
      ? Math.abs(columnsBox.y + columnsBox.height - (workspaceBox.y + workspaceBox.height - paddingBottom))
      : Number.POSITIVE_INFINITY;
  }).toBeLessThan(2);

  // Simulate a browser whose visible viewport is shorter than its layout viewport.
  await page.evaluate(() => {
    const viewport = window.visualViewport;
    if (!viewport) throw new Error("VisualViewport API is required for this regression");
    Object.defineProperty(viewport, "height", { configurable: true, get: () => 300 });
    viewport.dispatchEvent(new Event("resize"));
  });
  await expect(shell).toHaveCSS("height", "300px");

  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.locator("nav.mobile-bottom-nav")).toBeVisible();
});


test("Android mobile device rotation keeps both workspace panels inside the visible viewport", async ({ browser }) => {
  const context = await browser.newContext({
    baseURL: "http://127.0.0.1:4173",
    viewport: { width: 412, height: 915 },
    deviceScaleFactor: 3,
    isMobile: true,
    hasTouch: true,
    userAgent: "Mozilla/5.0 (Linux; Android 15; SM-S931U) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
  });
  const page = await context.newPage();
  const device = await context.newCDPSession(page);

  const setOrientation = async (width, height, type, angle) => {
    await device.send("Emulation.setDeviceMetricsOverride", {
      width,
      height,
      deviceScaleFactor: 3,
      mobile: true,
      screenOrientation: { type, angle },
    });
    const normalizedType = type.toLowerCase().replace(/([a-z]+)(primary|secondary)/, "$1-$2");
    await expect.poll(() => page.evaluate(() => screen.orientation.type)).toBe(normalizedType);
  };

  try {
    await setOrientation(412, 915, "portraitPrimary", 0);
    await launchApp(page);
    await expect(page.locator("nav.mobile-bottom-nav")).toBeVisible();

    await setOrientation(915, 412, "landscapePrimary", 90);
    await expect(page.locator("nav.desktop-workspace-nav")).toBeVisible();
    await expect(page.locator("nav.mobile-bottom-nav")).toBeHidden();

    const shell = page.locator(".app-shell");
    const workspace = page.locator(".workspace-content");
    const columns = page.locator(".workspace-columns");
    await expect.poll(async () => {
      const shellHeight = await shell.evaluate((element) => element.getBoundingClientRect().height);
      const visibleHeight = await page.evaluate(() => window.visualViewport?.height ?? window.innerHeight);
      return Math.abs(shellHeight - visibleHeight);
    }).toBeLessThan(2);

    await expect.poll(async () => {
      const workspaceBox = await workspace.boundingBox();
      const columnsBox = await columns.boundingBox();
      const paddingBottom = await workspace.evaluate((element) =>
        Number.parseFloat(getComputedStyle(element).paddingBottom) || 0
      );
      return workspaceBox && columnsBox
        ? Math.abs(columnsBox.y + columnsBox.height - (workspaceBox.y + workspaceBox.height - paddingBottom))
        : Number.POSITIVE_INFINITY;
    }).toBeLessThan(2);

    await expect.poll(async () => {
      const panelBox = await page.locator(".metadata-panel").boundingBox();
      const visibleHeight = await page.evaluate(() => window.visualViewport?.height ?? window.innerHeight);
      return panelBox ? panelBox.y + panelBox.height <= visibleHeight + 1 : false;
    }).toBe(true);

    // Both actual work areas must fill the columns, not merely remain inside the viewport.
    await expect.poll(async () => {
      const columnsBox = await columns.boundingBox();
      const filesBox = await page.locator(".selected-files-panel").boundingBox();
      const metadataBox = await page.locator(".metadata-panel").boundingBox();
      if (!columnsBox || !filesBox || !metadataBox) return Number.POSITIVE_INFINITY;
      return Math.max(
        Math.abs(filesBox.y - columnsBox.y),
        Math.abs(metadataBox.y - columnsBox.y),
        Math.abs(filesBox.height - columnsBox.height),
        Math.abs(metadataBox.height - columnsBox.height),
      );
    }).toBeLessThan(2);

    // Short landscape screens should reclaim vertical space from desktop-only chrome.
    const shortLandscapeMetrics = await page.evaluate(() => ({
      contentPaddingTop: Number.parseFloat(getComputedStyle(document.querySelector(".workspace-content")).paddingTop),
      contentPaddingBottom: Number.parseFloat(getComputedStyle(document.querySelector(".workspace-content")).paddingBottom),
      headerMarginBottom: Number.parseFloat(getComputedStyle(document.querySelector(".workspace-topbar")).marginBottom),
      navigationHeight: document.querySelector(".desktop-workspace-nav").getBoundingClientRect().height,
      columnsHeight: document.querySelector(".workspace-columns").getBoundingClientRect().height,
    }));
    expect(shortLandscapeMetrics.contentPaddingTop).toBeLessThanOrEqual(16);
    expect(shortLandscapeMetrics.contentPaddingBottom).toBeLessThanOrEqual(16);
    expect(shortLandscapeMetrics.headerMarginBottom).toBeLessThanOrEqual(12);
    expect(shortLandscapeMetrics.navigationHeight).toBeLessThanOrEqual(48);
    expect(shortLandscapeMetrics.columnsHeight).toBeGreaterThan(180);

    await setOrientation(412, 915, "portraitPrimary", 0);
    await expect(page.locator("nav.mobile-bottom-nav")).toBeVisible();
    await expect(page.locator("nav.desktop-workspace-nav")).toBeHidden();
  } finally {
    await context.close();
  }
});


test("Android desktop-site zoom keeps the workspace sized to the layout viewport", async ({ browser }) => {
  const context = await browser.newContext({
    baseURL: "http://127.0.0.1:4173",
    viewport: { width: 915, height: 412 },
    deviceScaleFactor: 3,
    isMobile: true,
    hasTouch: true,
    userAgent: "Mozilla/5.0 (Linux; Android 15; SM-S931U) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
  });
  const page = await context.newPage();
  const device = await context.newCDPSession(page);

  try {
    await launchApp(page);

    // A fixed desktop-site layout viewport is how Android browsers commonly
    // present pages after "Desktop site" is enabled on a phone.
    await page.locator('meta[name="viewport"]').evaluate((meta) => {
      meta.setAttribute("content", "width=980");
    });
    await expect.poll(() => page.evaluate(() => window.innerWidth)).toBeGreaterThanOrEqual(980);
    await expect(page.locator("nav.desktop-workspace-nav")).toBeVisible();
    await expect(page.locator("nav.mobile-bottom-nav")).toBeHidden();

    const beforeZoom = await page.evaluate(() => ({
      layoutHeight: window.innerHeight,
      visibleHeight: window.visualViewport?.height ?? window.innerHeight,
      scale: window.visualViewport?.scale ?? 1,
    }));
    expect(beforeZoom.layoutHeight).toBeGreaterThan(0);

    // Simulate pinch zoom while retaining the desktop layout viewport.
    await device.send("Emulation.setPageScaleFactor", { pageScaleFactor: 1.5 });
    await expect.poll(() => page.evaluate(() => window.visualViewport?.scale ?? 1)).toBeGreaterThan(1.4);

    const zoomed = await page.evaluate(() => ({
      layoutHeight: window.innerHeight,
      visibleHeight: window.visualViewport?.height ?? window.innerHeight,
      shellHeight: document.querySelector(".app-shell")?.getBoundingClientRect().height ?? 0,
      workspaceBottom: document.querySelector(".workspace-content")?.getBoundingClientRect().bottom ?? 0,
      columnsBottom: document.querySelector(".workspace-columns")?.getBoundingClientRect().bottom ?? 0,
      shellBottom: document.querySelector(".app-shell")?.getBoundingClientRect().bottom ?? 0,
    }));

    expect(zoomed.visibleHeight).toBeLessThan(zoomed.layoutHeight);
    expect(Math.abs(zoomed.shellHeight - zoomed.layoutHeight)).toBeLessThan(2);
    expect(zoomed.columnsBottom).toBeLessThanOrEqual(zoomed.shellBottom + 1);
    expect(zoomed.workspaceBottom).toBeLessThanOrEqual(zoomed.shellBottom + 1);

    await device.send("Emulation.setPageScaleFactor", { pageScaleFactor: 1 });
    await expect.poll(() => page.evaluate(() => window.visualViewport?.scale ?? 1)).toBeLessThan(1.1);
  } finally {
    await context.close();
  }
});


test("redesigned desktop Auto Run scrolls from the middle of the workspace", async ({ page }) => {
  await openRedesignedWorkspaceWithComic(page, "Auto Run");
  await page.setViewportSize({ width: 1440, height: 600 });
  const content = page.locator(".workspace-auto-run-content");
  const surface = page.locator(".workspace-auto-run-surface");
  const columns = surface.locator(".auto-run-columns");
  await expect(surface).toBeVisible();
  await columns.evaluate((element) => { element.style.minHeight = "1200px"; });
  await expect(content).toHaveCSS("overflow-y", "auto");
  await expect.poll(() => content.evaluate((element) => element.scrollHeight > element.clientHeight)).toBe(true);
  const box = await surface.boundingBox();
  if (!box) throw new Error("Auto Run workspace surface is not laid out");
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.wheel(0, 500);
  await expect.poll(() => content.evaluate((element) => element.scrollTop)).toBeGreaterThan(0);
  await expect(surface).toHaveCSS("overflow", "visible");
  await expect(columns).toHaveCSS("overflow", "visible");
});


test("redesigned mobile Auto Run stacks its columns and scrolls from configuration content like Edit", async ({ page }) => {
  await openRedesignedWorkspaceWithComic(page, "Auto Run");
  await page.setViewportSize({ width: 390, height: 844 });

  const drawerHandle = page.locator(".mobile-file-drawer-handle");
  if (await drawerHandle.getAttribute("aria-label") === "Close file selection") {
    await drawerHandle.click();
  }
  await expect(drawerHandle).toHaveAttribute("aria-label", "Open file selection");
  await expect(page.locator("#mobile-file-selection-drawer")).toHaveCSS("visibility", "hidden");

  const panel = page.locator(".workspace-auto-run-panel");
  const surface = page.locator(".workspace-auto-run-surface");
  const columns = surface.locator(":scope > .auto-run-columns");
  const config = surface.locator(".auto-run-config-content");
  await expect(panel).toBeVisible();
  await expect(panel).toHaveCSS("overflow-y", "auto");
  await expect(surface).toHaveCSS("overflow", "visible");
  await expect(columns).toHaveCSS("display", "grid");
  await expect.poll(() => columns.evaluate((element) => getComputedStyle(element).gridTemplateColumns.trim().split(/\s+/).length)).toBe(1);
  await expect(config).toHaveCSS("overflow-y", "visible");
  await expect(page.locator(".auto-run-log")).toHaveCSS("overflow-y", "visible");
  await config.evaluate((element) => { element.style.minHeight = "1200px"; });
  await expect.poll(() => panel.evaluate((element) => element.scrollHeight > element.clientHeight)).toBe(true);

  await panel.evaluate((element) => { element.scrollTop = 0; });
  const swipeTarget = config.locator("p").first();
  await swipeTarget.scrollIntoViewIfNeeded();
  const point = await swipeTarget.evaluate((element) => {
    const rect = element.getBoundingClientRect();
    const x = rect.left + rect.width / 2;
    const y = rect.top + rect.height / 2;
    const target = document.elementFromPoint(x, y);
    return { x, y, insideConfig: Boolean(target?.closest(".auto-run-config-content")) };
  });
  expect(point.y).toBeGreaterThan(0);
  expect(point.y).toBeLessThan(844);
  expect(point.insideConfig).toBe(true);
  const { x, y } = point;
  const touch = await page.context().newCDPSession(page);
  await touch.send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 1 });
  await touch.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x, y, id: 1 }] });
  for (let step = 1; step <= 4; step += 1) {
    await touch.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [{ x, y: y - step * 65, id: 1 }] });
  }
  await touch.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
  await expect.poll(() => panel.evaluate((element) => element.scrollTop)).toBeGreaterThan(0);
  await touch.detach();
});
