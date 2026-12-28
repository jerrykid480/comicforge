import { expect, test } from "@playwright/test";

test("real browser saves ComicInfo metadata through the live API and archive", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("API connected")).toBeVisible();

  await page.getByRole("button", { name: "Open files", exact: true }).click();
  const picker = page.getByRole("dialog", { name: "Open files" });
  await expect(picker.getByText("comicforge-test.cbz")).toBeVisible();
  await picker.getByRole("checkbox", { name: "Select comicforge-test.cbz" }).check();
  await picker.getByRole("button", { name: "Open selected files" }).click();

  await expect(page.locator(".detail-heading .eyebrow")).toHaveText("COMIC EDITING");
  await expect(page.locator(".detail-heading h2")).toHaveText("Edit Workspace");
  await expect(page.locator(".detail-heading-subtitle")).toHaveCount(0);
  const nav = page.getByRole("navigation", { name: "Desktop workspace" });
  await expect(nav.getByRole("button", { name: "Back", exact: true })).toHaveCount(0);
  await expect(nav.getByRole("button", { name: "Identify", exact: true })).toBeVisible();
  await expect(nav.getByRole("button", { name: "Tags", exact: true })).toBeVisible();
  const seriesField = page.getByLabel("Series", { exact: true });
  await expect(seriesField).toBeVisible();
  await seriesField.fill("ComicForge Integration Verified");
  await nav.getByRole("button", { name: "Save", exact: true }).click();

  await expect(page.getByText("No unsaved changes", { exact: true })).toBeVisible({
    timeout: 20_000,
  });
  await expect(seriesField).toHaveValue("ComicForge Integration Verified");

  const inspectionResponse = await page.request.post("http://127.0.0.1:4174/api/comics/inspect-mapped", {
    data: { paths: ["comicforge-test.cbz"] },
  });
  expect(inspectionResponse.ok()).toBeTruthy();
  const inspectionPayload = await inspectionResponse.json();
  expect(inspectionPayload.results).toHaveLength(1);
  expect(inspectionPayload.results[0].ok).toBe(true);
  expect(inspectionPayload.results[0].inspection.metadata.series).toBe(
    "ComicForge Integration Verified",
  );
  expect(inspectionPayload.results[0].inspection.metadata_source).toBe("ComicInfo.xml");
});
