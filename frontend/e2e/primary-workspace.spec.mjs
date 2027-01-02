import { test, expect } from "@playwright/test";

test.describe("primary ComicForge workspace", () => {
  test("uses a hamburger for top-level workspaces and keeps Pages inside Edit", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 960 });
    await page.goto("/");
    await expect(page.locator("main.app-shell")).toBeVisible();
    const trigger = page.getByRole("button", { name: "Open menu" });
    await expect(trigger).toBeVisible();
    await expect(trigger).toHaveText("");
    await expect(trigger.locator("svg")).toBeVisible();
    await expect(page.getByRole("navigation", { name: "Current workspace actions" })).toBeVisible();
    await trigger.click();
    const drawer = page.getByRole("dialog", { name: "Navigation" });
    const menu = drawer.getByRole("menu", { name: "Workspaces" });
    await expect(drawer).toBeVisible();
    await expect(menu.getByRole("menuitem", { name: "Edit", exact: true })).toBeVisible();
    await expect(menu.getByRole("menuitem", { name: "Home", exact: true })).toHaveCount(0);
    await expect(menu.getByRole("menuitem", { name: "Auto Run" })).toBeVisible();
    await expect(menu.getByRole("menuitem", { name: "Pages" })).toHaveCount(0);
    await expect(drawer.getByRole("menuitem", { name: "Settings" })).toBeVisible();
    await drawer.getByRole("menuitem", { name: "Settings" }).click();
    await expect(page.getByRole("dialog", { name: "Settings" })).toBeVisible();
    await expect(drawer).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Open dir" })).toBeVisible();
  });

  test("orders the primary header menu, Activity Center, and app identity", async ({ page }) => {
    for (const viewport of [{ width: 1440, height: 960 }, { width: 390, height: 844 }]) {
      await page.setViewportSize(viewport);
      await page.goto("/");
      const header = page.locator(".workspace-topbar");
      const menu = header.getByRole("button", { name: "Open menu" });
      const activity = header.locator(".activity-summary");
      const brand = header.locator(".brand-stack");
      await expect(menu).toBeVisible();
      await expect(menu).toHaveText("");
      await expect(activity).toBeVisible();
      await expect(brand.locator(".brand-title")).toBeVisible();
      await expect(brand.locator(".connection")).toBeVisible();
      const [menuBox, activityBox, brandBox, headerBox] = await Promise.all([
        menu.boundingBox(), activity.boundingBox(), brand.boundingBox(), header.boundingBox(),
      ]);
      expect(menuBox).not.toBeNull();
      expect(activityBox).not.toBeNull();
      expect(brandBox).not.toBeNull();
      expect(headerBox).not.toBeNull();
      expect(menuBox.x).toBeLessThan(activityBox.x);
      expect(brandBox.x).toBeGreaterThan(activityBox.x);
      const activityCenter = activityBox.x + activityBox.width / 2;
      const headerCenter = headerBox.x + headerBox.width / 2;
      expect(Math.abs(activityCenter - headerCenter)).toBeLessThan(5);
    }
  });

  test("fits Move into the primary desktop workspace like the other batch tools", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 960 });
    await page.goto("/");
    const trigger = page.getByRole("button", { name: "Open menu" });
    await trigger.click();
    const drawer = page.getByRole("dialog", { name: "Navigation" });
    await drawer.getByRole("menuitem", { name: "Move", exact: true }).click();

    const panel = page.locator(".workspace-tool-content > .workspace-move-panel");
    await expect(panel).toBeVisible();
    await expect(panel).toHaveCSS("display", "flex");
    const workspace = panel.locator(":scope > .workspace-move-surface");
    await expect(workspace).toBeVisible();
    await expect(workspace).toHaveCSS("display", "flex");
    await expect(workspace).toHaveCSS("flex-direction", "column");
    await expect(workspace).toHaveCSS("overflow", "hidden");
    await expect(panel.locator(".workspace-embedded-modal, .detail-modal")).toHaveCount(0);
    await expect(workspace.locator(":scope > .workspace-move-header")).toBeVisible();
    await expect(workspace.locator(":scope > .workspace-tool-empty")).toBeVisible();
    await expect(workspace.getByRole("button", { name: "Close Move workspace" })).toHaveCount(0);
  });

  test("keeps the file list in its existing mobile drawer", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/");
    await expect(page.locator("main.app-shell")).toBeVisible();
    const trigger = page.getByRole("button", { name: "Open menu" });
    await trigger.click();
    const drawer = page.getByRole("dialog", { name: "Navigation" });
    await expect(drawer).toBeVisible();
    await expect(drawer.getByRole("menuitem", { name: "Auto Run" })).toBeVisible();
    await expect(drawer.getByRole("menuitem", { name: "Settings" })).toBeVisible();
    const drawerBounds = await drawer.boundingBox();
    expect(drawerBounds).not.toBeNull();
    expect(drawerBounds.width).toBeLessThanOrEqual(390);
    expect(drawerBounds.height).toBeGreaterThanOrEqual(844);
    const backdropBounds = await page.locator(".workspace-menu-backdrop").boundingBox();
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
  test("keeps the primary layout narrow on a phone-sized landscape viewport", async ({ page }) => {
    // Approximate a modern phone in landscape, including the short usable viewport.
    await page.setViewportSize({ width: 915, height: 412 });
    await page.goto("/");
    await expect(page.locator("main.app-shell")).toBeVisible();
    await expect(page.getByRole("button", { name: "Open file selection" })).toBeVisible();
    const columns = page.locator(".workspace-columns");
    await expect(columns).toHaveCSS("display", "flex");
    await expect(page.locator("#mobile-file-selection-drawer")).toBeHidden();
    await page.getByRole("button", { name: "Open file selection" }).click();
    await expect(page.locator("#mobile-file-selection-drawer")).toHaveClass(/mobile-drawer-open/);
    await expect(page.locator("#mobile-file-selection-drawer")).toBeVisible();
    await expect(page.locator(".mobile-file-drawer-handle")).toHaveAttribute("aria-expanded", "true");
  });

  test("keeps the shared batch workspace structure and intentional scroll regions", async ({ page }) => {
    for (const viewport of [{ width: 1440, height: 960 }, { width: 390, height: 844 }, { width: 915, height: 412 }]) {
      await page.setViewportSize(viewport);
      const isMobileWidth = viewport.width <= 680;
      for (const workspaceName of ["Auto Run", "Bulk Edit", "Rename"]) {
        await page.goto("/");
        await page.getByRole("button", { name: "Open menu" }).click();
        const drawer = page.getByRole("dialog", { name: "Navigation" });
        await drawer.getByRole("menuitem", { name: workspaceName, exact: true }).click();

        const panel = page.locator(".metadata-panel");
        await expect(panel).toBeVisible();
        await expect(panel.locator(":scope > .workspace-actions")).toBeVisible();
        const info = page.locator(".workspace-information-section");
        if (await info.isVisible()) {
          const infoToggle = info.getByRole("button", { name: /Show information about/ });
          await expect(infoToggle).toBeVisible();
          await infoToggle.click();
          await expect(info.locator(".workspace-information-text")).toBeVisible();
          await expect(page.getByRole("region", { name: workspaceName === "Auto Run" ? "BATCH IDENTIFY" : workspaceName === "Bulk Edit" ? "BATCH METADATA EDITING" : "BATCH COMIC RENAMER" })).toHaveCount(1);

          if (workspaceName === "Auto Run") {
            const workspaceScroll = page.locator(".workspace-auto-run-content");
            const panelScroll = page.locator(".workspace-auto-run-panel");
            await expect(workspaceScroll).toHaveCSS("overflow-y", isMobileWidth ? "visible" : "auto");
            await expect(panelScroll).toHaveCSS("overflow-y", isMobileWidth ? "auto" : "hidden");
            await expect(page.locator(".auto-run-config-content")).toHaveCSS("overflow-y", "visible");
            await expect(page.locator(".auto-run-log")).toHaveCSS("overflow-y", "visible");
          } else if (workspaceName === "Bulk Edit") {
            await expect(page.locator(".bulk-edit-fields")).toHaveCSS("overflow-y", "auto");
            await expect(panel).toHaveCSS("overflow-y", "auto");
          } else {
            const preview = page.locator(".workspace-rename-content-flat > .modal-content");
            await expect(preview).toHaveCSS("overflow-y", isMobileWidth ? "visible" : "auto");
            await expect(panel).toHaveCSS("overflow-y", "auto");
          }
        } else {
          await expect(panel.locator(".workspace-tool-empty")).toBeVisible();
        }
      }
    }
  });

  test("uses the primary narrow layout on short landscape viewports at the root URL", async ({ page }) => {
    await page.setViewportSize({ width: 915, height: 412 });
    await page.goto("/");
    await expect(page.locator("main.app-shell")).toBeVisible();
    await expect(page.getByRole("button", { name: "Open file selection" })).toBeVisible();
    await expect(page.locator(".workspace-columns")).toHaveCSS("display", "flex");
  });


});
