import AxeBuilder from "@axe-core/playwright";
import { test, expect, type Page } from "@playwright/test";

// Panel, card and dialog scans live in a11y.spec.ts; this walks every card and the status view.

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

test("the open menu and every story card pass axe", async ({ page }) => {
  // One axe scan per card: about 5 s in Chromium, several times that in WebKit.
  test.slow();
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
