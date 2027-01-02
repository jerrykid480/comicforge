import { test, expect } from "@playwright/test";

test.describe("redesigned Activity Center ComicVine usage", () => {
  async function openActivityCenter(page, status) {
    await page.route("**/api/providers/comicvine/status", route => route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(status),
    }));
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/");
    await page.locator(".activity-summary").click();
    await expect(page.getByRole("dialog", { name: "Activity Center" })).toBeVisible();
  }

  test("shows separate rolling Volume and Issue usage bars", async ({ page }) => {
    await openActivityCenter(page, {
      provider: "ComicVine",
      configured: true,
      request_budget: {
        hourly_limit: 200,
        window_seconds: 3600,
        by_resource: { search: 160, volume: 100, issues: 185, issue: 150 },
      },
      rate_limit_wait: null,
    });

    const volume = page.getByRole("progressbar", { name: "Volume requests" });
    const issues = page.getByRole("progressbar", { name: "Issue requests" });
    await expect(volume).toHaveAttribute("aria-valuenow", "160");
    await expect(issues).toHaveAttribute("aria-valuenow", "185");
    await expect(page.getByText("160/200")).toBeVisible();
    await expect(page.getByText("185/200")).toBeVisible();
  });

  test("shows ComicVine usage in the primary Activity Center at the root URL", async ({ page }) => {
    await page.route("**/api/providers/comicvine/status", route => route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        provider: "ComicVine",
        configured: true,
        request_budget: {
          hourly_limit: 200,
          window_seconds: 3600,
          by_resource: { volume: 160, issues: 185 },
        },
        rate_limit_wait: null,
      }),
    }));
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/");
    await page.locator(".activity-summary").click();
    await expect(page.getByRole("dialog", { name: "Activity Center" })).toBeVisible();

    await expect(page.getByRole("progressbar", { name: "Volume requests" })).toHaveAttribute("aria-valuenow", "160");
    await expect(page.getByRole("progressbar", { name: "Issue requests" })).toHaveAttribute("aria-valuenow", "185");
    await expect(page.locator(".comicvine-usage")).toBeVisible();
  });

  test("replaces usage bars with only the countdown while rate-limited", async ({ page }) => {
    await openActivityCenter(page, {
      provider: "ComicVine",
      configured: true,
      request_budget: {
        hourly_limit: 200,
        window_seconds: 3600,
        by_resource: { search: 160, issues: 185 },
      },
      rate_limit_wait: { resource: "issues", wait_seconds: 65 },
    });

    const timer = page.getByRole("timer", { name: "ComicVine pause countdown" });
    await expect(timer).toHaveText("01:05");
    await expect(page.getByRole("progressbar")).toHaveCount(0);
    await expect(page.getByText(/waiting|time until|paused/i)).toHaveCount(0);
    await expect(timer).toHaveText("01:04", { timeout: 2500 });
  });
});
