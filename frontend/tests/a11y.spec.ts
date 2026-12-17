import { test, expect, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { openMenu } from "./menu.js";

const story = (page: Page) => page.locator("ha-wrapped-story").first();

/** Fail on serious or critical axe violations; list them so the failure explains itself. */
async function scan(page: Page): Promise<void> {
  // Let entrance animations settle so contrast is measured on final colours.
  await page.emulateMedia({ reducedMotion: "reduce" });
  const { violations } = await new AxeBuilder({ page }).analyze();
  const blocking = violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .map((v) => ({
      rule: v.id,
      impact: v.impact,
      help: v.help,
      targets: v.nodes.map((node) => node.target.join(" ")),
    }));
  expect(blocking).toEqual([]);
}

async function openDialog(page: Page, item: string): Promise<void> {
  await openMenu(page);
  await story(page).getByRole("button", { name: item, exact: true }).click();
  await expect(story(page).getByRole("dialog")).toBeVisible();
}

for (const theme of ["light", "dark"] as const) {
  const query = theme === "dark" ? "?dark" : "";
  const join = (extra: string) =>
    `/preview.html${query ? `${query}&${extra}` : `?${extra}`}`;

  test.describe(`${theme} theme accessibility`, () => {
    test("panel", async ({ page }) => {
      await page.goto(`/preview.html${query}`);
      await expect(story(page)).toBeVisible();
      await scan(page);
    });

    test("inline card", async ({ page }) => {
      await page.goto(join("card&story"));
      await expect(story(page)).toBeVisible();
      await scan(page);
    });

    test("share dialog", async ({ page }) => {
      await page.goto(`/preview.html${query}`);
      await openDialog(page, "Share image");
      await expect(
        story(page).getByRole("dialog").locator("img"),
      ).toBeVisible();
      await scan(page);
    });

    test("video dialog", async ({ page }) => {
      await page.goto(`/preview.html${query}`);
      await openMenu(page);
      const exporter = story(page).getByRole("button", {
        name: "Export video",
        exact: true,
      });
      test.skip(
        (await exporter.count()) === 0,
        "This browser can't record video",
      );
      await exporter.click();
      await expect(
        story(page).getByRole("dialog", { name: "Export video" }),
      ).toBeVisible();
      await scan(page);
    });
  });
}
