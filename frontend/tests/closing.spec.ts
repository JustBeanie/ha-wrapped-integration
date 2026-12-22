import { test, expect, type Page } from "@playwright/test";

const panel = (page: Page) => page.locator("ha-wrapped-panel");
const story = (page: Page) => panel(page).locator("ha-wrapped-story");

test("the last card offers a Share button that opens the dialog and gets focus back", async ({
  page,
}) => {
  await page.goto("/preview.html");
  const share = story(page).getByRole("button", { name: "Share this card" });
  await expect(share).toHaveCount(0);
  const next = story(page).getByRole("button", { name: "Next", exact: true });
  while (await next.isEnabled()) await next.click();
  await share.click();
  const dialog = story(page).getByRole("dialog");
  await expect(dialog).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(share).toBeFocused();
});

test("a finished recap carries no note about its age", async ({ page }) => {
  await page.goto("/preview.html");
  await expect(story(page)).toBeVisible();
  await expect(panel(page).locator(".so-far")).toHaveCount(0);
});

test("a December recap says it is the story so far", async ({ page }) => {
  await page.clock.setFixedTime("2025-12-05T12:00:00Z");
  await page.goto("/preview.html?early");
  await expect(panel(page).locator(".so-far")).toHaveText(
    /^The story so far, made on .+2025\. The final 2025 recap is made automatically once the year is over\.$/,
  );
});

test("a December recap opened next year asks to be made again", async ({
  page,
}) => {
  await page.clock.setFixedTime("2026-01-05T12:00:00Z");
  await page.goto("/preview.html?early");
  await expect(panel(page).locator(".so-far")).toHaveText(
    /^Made on .+2025, before 2025 was over\. Regenerate for the full story\.$/,
  );
});

test("the status view shows why an automatic recap is missing", async ({
  page,
}) => {
  await page.goto("/preview.html?schedule-error");
  await panel(page).getByRole("button", { name: "Generation status" }).click();
  await expect(panel(page).getByRole("alert")).toHaveText(
    /tried again every night/,
  );
});
