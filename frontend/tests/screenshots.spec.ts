// README screenshots, taken from the synthetic fixture home only (never real data).
// Regenerate with: SCREENSHOTS=1 npx playwright test tests/screenshots.spec.ts
import { test, expect, type Page } from "@playwright/test";

const OUT = "../docs/images";

test.skip(
  !process.env.SCREENSHOTS,
  "Set SCREENSHOTS=1 to regenerate README images",
);

const story = (page: Page) => page.locator("ha-wrapped-story").first();

async function stepTo(page: Page, steps: number): Promise<void> {
  const next = story(page).getByRole("button", { name: "Next", exact: true });
  for (let step = 0; step < steps; step += 1) await next.click();
}

test("panel story", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop");
  await page.goto("/preview.html");
  await stepTo(page, 2);
  await expect(story(page).locator("article > h2")).toBeVisible();
  await page.screenshot({ path: `${OUT}/panel-story.png` });
});

test("panel story, dark theme", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop");
  await page.goto("/preview.html?dark");
  await stepTo(page, 3);
  await expect(story(page).locator("article > h2")).toBeVisible();
  await page.screenshot({ path: `${OUT}/panel-story-dark.png` });
});

test("dashboard card", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop");
  await page.setViewportSize({ width: 520, height: 520 });
  await page.goto("/preview.html?card");
  const card = page.locator("ha-wrapped-card");
  await expect(card.getByText("Home Wrapped")).toBeVisible();
  await card.screenshot({ path: `${OUT}/dashboard-card.png` });
});

test("phone story", async ({ page }, info) => {
  test.skip(info.project.name !== "iphone");
  await page.goto("/preview.html?card&story");
  await stepTo(page, 2);
  await expect(story(page).locator("article > h2")).toBeVisible();
  await page.screenshot({ path: `${OUT}/phone-story.png` });
});
