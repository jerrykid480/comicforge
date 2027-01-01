import { test, expect } from "@playwright/test";

test.describe("isolated redesigned workspace", () => {
  test("uses a hamburger for top-level workspaces and keeps Pages inside Edit", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 960 });
    await page.goto("/redesigned/");
    await expect(page.locator("main.redesigned-app")).toBeVisible();
    const trigger = page.getByRole("button", { name: "Open workspace navigation" });
    await expect(trigger).toBeVisible();
    await expect(page.getByRole("navigation", { name: "Current workspace actions" })).toBeVisible();
    await trigger.click();
    const drawer = page.getByRole("dialog", { name: "Navigation" });
    const menu = drawer.getByRole("menu", { name: "Workspaces" });
    await expect(drawer).toBeVisible();
    await expect(menu.getByRole("menuitem", { name: "Edit", exact: true })).toBeVisible();
    await expect(menu.getByRole("menuitem", { name: "Auto Run" })).toBeVisible();
    await expect(menu.getByRole("menuitem", { name: "Pages" })).toHaveCount(0);
    await expect(drawer.getByRole("menuitem", { name: "Settings" })).toBeVisible();
    await drawer.getByRole("menuitem", { name: "Settings" }).click();
    await expect(page.getByRole("dialog", { name: "Settings" })).toBeVisible();
    await expect(drawer).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Open dir" })).toBeVisible();
  });

  test("keeps the file list in its existing mobile drawer", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/redesigned/");
    await expect(page.locator("main.redesigned-app")).toBeVisible();
    const trigger = page.getByRole("button", { name: "Open workspace navigation" });
    await trigger.click();
    const drawer = page.getByRole("dialog", { name: "Navigation" });
    await expect(drawer).toBeVisible();
    await expect(drawer.getByRole("menuitem", { name: "Auto Run" })).toBeVisible();
    await expect(drawer.getByRole("menuitem", { name: "Settings" })).toBeVisible();
    const drawerBounds = await drawer.boundingBox();
    expect(drawerBounds).not.toBeNull();
    expect(drawerBounds.width).toBeLessThanOrEqual(390);
    expect(drawerBounds.height).toBeGreaterThanOrEqual(844);
    const backdropBounds = await page.locator(".redesigned-menu-backdrop").boundingBox();
    expect(backdropBounds).not.toBeNull();
    expect(backdropBounds.width).toBeGreaterThanOrEqual(390);
    expect(backdropBounds.height).toBeGreaterThanOrEqual(844);
    await drawer.getByRole("button", { name: "Close workspace navigation" }).click();
    await expect(drawer).toHaveCount(0);
    await expect(trigger).toBeFocused();
    await expect(page.getByRole("button", { name: "Open file selection" })).toBeVisible();
    await page.getByRole("button", { name: "Open file selection" }).click();
    await expect(page.locator("#mobile-file-selection-drawer")).toBeVisible();
    await expect(page.locator(".mobile-file-drawer-handle")).toHaveAttribute("aria-expanded", "true");
    await expect(page.getByRole("button", { name: "Open dir" })).toBeVisible();
  });
  test("keeps the redesigned layout narrow on a phone-sized landscape viewport", async ({ page }) => {
    // Approximate a modern phone in landscape, including the short usable viewport.
    await page.setViewportSize({ width: 915, height: 412 });
    await page.goto("/redesigned/");
    await expect(page.locator("main.redesigned-app")).toBeVisible();
    await expect(page.getByRole("button", { name: "Open file selection" })).toBeVisible();
    const columns = page.locator(".workspace-columns");
    expect(await columns.evaluate((element) => getComputedStyle(element).gridTemplateColumns.split(" ").length)).toBe(1);
    await expect(page.locator("#mobile-file-selection-drawer")).toBeVisible();
    await expect(page.locator("#mobile-file-selection-drawer")).not.toHaveClass(/mobile-drawer-open/);
    await page.getByRole("button", { name: "Open file selection" }).click();
    await expect(page.locator("#mobile-file-selection-drawer")).toHaveClass(/mobile-drawer-open/);
    await expect(page.locator(".mobile-file-drawer-handle")).toHaveAttribute("aria-expanded", "true");
  });

  test("does not change the production layout breakpoint", async ({ page }) => {
    await page.setViewportSize({ width: 915, height: 412 });
    await page.goto("/");
    await expect(page.locator(".desktop-workspace-nav")).toBeVisible();
    await expect(page.getByRole("button", { name: "Open file selection" })).toHaveCount(0);
  });

});