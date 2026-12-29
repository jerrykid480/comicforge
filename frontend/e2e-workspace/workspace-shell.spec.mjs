import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/workspace-shell-test.html");
  await expect(page.locator(".workspace-shell")).toHaveAttribute("data-layout", "wide");
});

test("wide workspaces show both panels side by side without panel navigation", async ({ page }) => {
  const shell = page.locator(".workspace-shell");
  await expect(shell).toHaveAttribute("data-layout", "wide");
  await expect(shell.getByRole("tabpanel")).toHaveCount(2);
  await expect(shell.getByRole("tablist")).toHaveCount(0);
  await expect(shell.locator('[data-workspace-panel-id="first"]')).toBeVisible();
  await expect(shell.locator('[data-workspace-panel-id="second"]')).toBeVisible();
  const columns = await shell.locator(".workspace-shell__panel-viewport").evaluate(
    (element) => getComputedStyle(element).gridTemplateColumns,
  );
  expect(columns.trim().split(/\s+/)).toHaveLength(2);
});

test("narrow panel navigation preserves component state and panel scroll position", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const shell = page.locator(".workspace-shell");
  await expect(shell).toHaveAttribute("data-layout", "narrow");
  const tabs = shell.getByRole("tab");
  await expect(tabs).toHaveCount(2);
  await expect(tabs.nth(0)).toHaveAttribute("aria-selected", "true");

  await shell.getByTestId("increment").click();
  await expect(shell.getByTestId("increment")).toHaveText("Increment 1");
  await shell.locator(".workspace-shell__panel-content").first().evaluate((element) => {
    element.scrollTop = 360;
  });

  await tabs.nth(1).click();
  await expect(shell.locator('[role="tabpanel"]').nth(0)).toBeHidden();
  await expect(shell.locator('[role="tabpanel"]').nth(1)).toBeVisible();
  await tabs.nth(0).click();

  await expect(shell.getByTestId("increment")).toHaveText("Increment 1");
  const scrollTop = await shell.locator(".workspace-shell__panel-content").first().evaluate(
    (element) => element.scrollTop,
  );
  expect(scrollTop).toBeGreaterThan(300);
});

test("responsive mode follows the workspace container width, not the viewport", async ({ page }) => {
  await page.evaluate(() => {
    const frame = document.getElementById("workspace-shell-test-frame");
    if (!frame) throw new Error("Test frame not found.");
    frame.style.width = "600px";
  });
  await expect(page.locator(".workspace-shell")).toHaveAttribute("data-layout", "narrow");
  await page.evaluate(() => {
    const frame = document.getElementById("workspace-shell-test-frame");
    if (!frame) throw new Error("Test frame not found.");
    frame.style.width = "1000px";
  });
  await expect(page.locator(".workspace-shell")).toHaveAttribute("data-layout", "wide");
});

test("panel tabs support arrow-key navigation and focus management", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const tabs = page.locator(".workspace-shell").getByRole("tab");
  await tabs.nth(0).focus();
  await page.keyboard.press("ArrowRight");
  await expect(tabs.nth(1)).toHaveAttribute("aria-selected", "true");
  await expect(tabs.nth(1)).toBeFocused();
  await page.keyboard.press("Home");
  await expect(tabs.nth(0)).toHaveAttribute("aria-selected", "true");
});

test("horizontal touch swipes change panels but vertical gestures and controls do not", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const shell = page.locator(".workspace-shell");
  const tabs = shell.getByRole("tab");
  const swipe = async (target, start, end) => {
    await target.dispatchEvent("pointerdown", {
      pointerId: 7, pointerType: "touch", isPrimary: true,
      clientX: start.x, clientY: start.y, button: 0,
    });
    await target.dispatchEvent("pointerup", {
      pointerId: 7, pointerType: "touch", isPrimary: true,
      clientX: end.x, clientY: end.y, button: 0,
    });
  };

  await swipe(shell.getByTestId("swipe-surface"), { x: 320, y: 300 }, { x: 180, y: 305 });
  await expect(shell.getByRole("tab").nth(1)).toHaveAttribute("aria-selected", "true");
  await tabs.nth(0).click();
  await swipe(shell.getByTestId("swipe-surface"), { x: 180, y: 300 }, { x: 185, y: 430 });
  await expect(tabs.nth(0)).toHaveAttribute("aria-selected", "true");

  await swipe(shell.getByTestId("increment"), { x: 320, y: 300 }, { x: 160, y: 300 });
  await expect(tabs.nth(0)).toHaveAttribute("aria-selected", "true");

  await swipe(shell.getByTestId("swipe-input"), { x: 320, y: 300 }, { x: 160, y: 300 });
  await expect(tabs.nth(0)).toHaveAttribute("aria-selected", "true");

  await swipe(shell.getByTestId("nested-scroll"), { x: 320, y: 300 }, { x: 160, y: 300 });
  await expect(tabs.nth(0)).toHaveAttribute("aria-selected", "true");

  await swipe(shell.getByTestId("workspace-header"), { x: 320, y: 300 }, { x: 160, y: 300 });
  await expect(tabs.nth(0)).toHaveAttribute("aria-selected", "true");
});

test("single-panel workspaces do not show panel navigation", async ({ page }) => {
  await page.goto("/workspace-shell-test.html?single=1");
  const shell = page.locator(".workspace-shell");
  await expect(shell).toHaveAttribute("data-layout", "wide");
  await expect(shell.getByRole("tabpanel")).toHaveCount(1);
  await expect(shell.getByRole("tablist")).toHaveCount(0);
  await expect(shell.getByRole("tabpanel")).toBeVisible();
  const columns = await shell.locator(".workspace-shell__panel-viewport").evaluate(
    (element) => getComputedStyle(element).gridTemplateColumns,
  );
  expect(columns.trim().split(/\s+/)).toHaveLength(1);
});


test("narrow panel navigation exposes selected, hidden, and inert states accessibly", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const shell = page.locator(".workspace-shell");
  const tabs = shell.getByRole("tab");
  const panels = shell.locator('[role="tabpanel"]');

  await expect(tabs.nth(0)).toHaveAttribute("aria-selected", "true");
  await expect(tabs.nth(0)).toHaveAttribute("tabindex", "0");
  await expect(tabs.nth(1)).toHaveAttribute("aria-selected", "false");
  await expect(tabs.nth(1)).toHaveAttribute("tabindex", "-1");
  await expect(panels.nth(0)).toHaveAttribute("aria-hidden", "false");
  await expect(panels.nth(1)).toHaveAttribute("aria-hidden", "true");
  await expect(panels.nth(1)).toHaveAttribute("inert", "");

  await tabs.nth(1).click();
  await expect(tabs.nth(1)).toHaveAttribute("aria-selected", "true");
  await expect(tabs.nth(1)).toHaveAttribute("tabindex", "0");
  await expect(panels.nth(0)).toHaveAttribute("aria-hidden", "true");
  await expect(panels.nth(0)).toHaveAttribute("inert", "");
  await expect(panels.nth(1)).toHaveAttribute("aria-hidden", "false");
});

test("workspace panel transitions respect reduced-motion preferences", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  const panel = page.locator(".workspace-shell__panel").first();
  const duration = await panel.evaluate((element) => getComputedStyle(element).transitionDuration);
  expect(duration.split(",").every((value) => Number.parseFloat(value) === 0)).toBe(true);
});
