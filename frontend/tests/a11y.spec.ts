import AxeBuilder from "@axe-core/playwright";
import { test, expect, type Page } from "@playwright/test";

/** Run axe and keep only the violations that block people: serious and critical. */
async function blocking(page: Page, include: string) {
  const results = await new AxeBuilder({ page }).include(include).analyze();
  return results.violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .map((v) => ({
      id: v.id,
      impact: v.impact,
      targets: v.nodes.map((node) => node.target.join(" ")),
    }));
}

const fixtures = [
  { name: "panel story", url: "/preview.html", root: "ha-wrapped-panel" },
  {
    name: "dark panel story",
    url: "/preview.html?dark",
    root: "ha-wrapped-panel",
  },
  {
    name: "dashboard teaser",
    url: "/preview.html?card",
    root: "ha-wrapped-card",
  },
  {
    name: "dashboard story",
    url: "/preview.html?card&story",
    root: "ha-wrapped-card",
  },
];

for (const fixture of fixtures)
  test(`${fixture.name} has no serious or critical axe violations`, async ({
    page,
  }) => {
    await page.goto(fixture.url);
    await page.emulateMedia({ reducedMotion: "reduce" });
    await expect(page.locator(fixture.root)).toBeVisible();
    await expect(
      page.locator("ha-wrapped-story, ha-wrapped-tile").first(),
    ).toBeVisible();
    expect(await blocking(page, fixture.root)).toEqual([]);
  });

test("the open menu and every story card pass axe", async ({ page }) => {
  await page.goto("/preview.html");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.getByRole("button", { name: "More options", exact: true }).click();
  expect(await blocking(page, "ha-wrapped-panel")).toEqual([]);
  await page.keyboard.press("Escape");
  const total = await page.evaluate(() => window.fixture.cards.length);
  const failures: unknown[] = [];
  for (let i = 1; i < total; i++) {
    await page.getByRole("button", { name: "Next", exact: true }).click();
    const found = await blocking(page, "ha-wrapped-panel");
    if (found.length) failures.push({ card: i + 1, found });
  }
  expect(failures).toEqual([]);
});

test("the generation status view passes axe", async ({ page }) => {
  await page.goto("/preview.html");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page
    .getByRole("button", { name: "Generation status", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Back to story", exact: true }),
  ).toBeVisible();
  expect(await blocking(page, "ha-wrapped-panel")).toEqual([]);
});
