import { test, expect, type Page } from "@playwright/test";
import { openMenu } from "./menu.js";

const story = (page: Page) => page.locator("ha-wrapped-story").first();
const toggle = (page: Page) =>
  page.getByRole("checkbox", { name: "AI narration", exact: true }).first();

test("AI copy and order show by default and switch back to plain", async ({
  page,
}) => {
  await page.goto("/preview.html?ai");
  await openMenu(page);
  await expect(toggle(page)).toBeChecked();
  await expect(
    story(page).getByText("Here is how your home spent 2025."),
  ).toBeVisible();
  const next = story(page).getByRole("button", { name: "Next", exact: true });
  await next.click();
  // The AI order puts the monthly card first.
  await expect(story(page).locator("article > h2")).toHaveText(
    "Your energy, month by month",
  );
  await next.click();
  // "energy" failed the checks on the server, so it keeps its plain copy.
  await expect(story(page).locator("article > h2")).toHaveText(
    "Electricity from the grid",
  );
  await next.click();
  await expect(story(page).locator("article > h2")).toHaveText(
    "Workshop led the year",
  );
  await expect(
    story(page).getByText("812 kWh, well ahead of everything else"),
  ).toBeVisible();

  await toggle(page).uncheck();
  await expect(
    story(page).getByText("Here is how your home spent 2025."),
  ).toBeHidden();
  await next.click();
  await expect(story(page).locator("article > h2")).toHaveText(
    "Electricity from the grid",
  );
});

test("plain recaps offer no AI toggle", async ({ page }) => {
  await page.goto("/preview.html");
  await expect(story(page).locator("article > h2")).toBeVisible();
  await expect(toggle(page)).toHaveCount(0);
});

const openStatus = async (page: Page, url: string) => {
  await page.goto(url);
  await page
    .getByRole("button", { name: "Generation status", exact: true })
    .click();
  return page.getByRole("region", { name: "Generation status", exact: true });
};

test("the status view shows exactly what narration sends", async ({ page }) => {
  const status = await openStatus(page, "/preview.html?ai");
  await expect(status.getByText("Regenerating sends this to")).toBeVisible();
  await expect(status.locator("pre.preview")).toContainText("Facts (JSON):");
  await expect(
    status.getByText(
      /AI copy accepted for some cards \(1 cards kept plain copy\)/,
    ),
  ).toBeVisible();
});

test("the status view says when narration is off", async ({ page }) => {
  const status = await openStatus(page, "/preview.html");
  await expect(status.getByText(/AI narration is off/)).toBeVisible();
  await expect(status.locator("pre.preview")).toHaveCount(0);
});
