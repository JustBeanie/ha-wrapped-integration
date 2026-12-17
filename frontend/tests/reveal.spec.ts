import { test, expect, type Page } from "@playwright/test";

const story = (page: Page) => page.locator("ha-wrapped-story");
const article = (page: Page) => story(page).locator("article");
const tease = (page: Page) => story(page).locator(".tease");
const confetti = (page: Page) => story(page).locator(".confetti");
const personality = (page: Page) =>
  page.getByRole("heading", { name: "Gadget Collector", exact: true });
const summary = (page: Page) =>
  page.getByRole("heading", { name: "Your home at a glance", exact: true });

async function next(page: Page, times: number): Promise<void> {
  const button = page.getByRole("button", { name: "Next", exact: true });
  for (let step = 0; step < times; step += 1) await button.click();
}

test("normal motion teases the personality and bursts on the summary", async ({
  page,
}) => {
  await page.goto("/preview.html");
  await next(page, 8);
  await expect(personality(page)).toBeVisible();
  await expect(tease(page)).toHaveText("Your home's personality is…");
  await expect(tease(page)).toHaveAttribute("aria-hidden", "true");
  await expect(article(page)).toHaveClass(/teasing/);
  // The teaser ends by itself and reveals the card.
  await expect(tease(page)).toHaveCount(0);
  await expect(article(page)).not.toHaveClass(/teasing/);
  await next(page, 1);
  await expect(summary(page)).toBeVisible();
  await expect(confetti(page)).toHaveAttribute("aria-hidden", "true");
  await expect(confetti(page).locator("i").first()).toBeAttached();
  expect(await confetti(page).locator("i").count()).toBeGreaterThan(10);
  await expect(confetti(page)).toHaveCSS("pointer-events", "none");
  // The pieces sit over the summary without blocking it.
  await page.getByRole("button", { name: "Electricity from the grid" }).click({
    trial: true,
  });
  // One shot: the burst is removed once it has played.
  await expect(confetti(page)).toHaveCount(0);
});

test("reduced motion skips the teaser and the burst", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/preview.html");
  await next(page, 8);
  await expect(personality(page)).toBeVisible();
  await expect(tease(page)).toHaveCount(0);
  await expect(article(page)).not.toHaveClass(/teasing/);
  await next(page, 1);
  await expect(summary(page)).toBeVisible();
  await expect(confetti(page)).toHaveCount(0);
});

test("the burst is left out in forced colors", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
  await page.goto("/preview.html");
  await next(page, 9);
  await expect(summary(page)).toBeVisible();
  await expect(confetti(page)).toHaveCount(0);
});

test("a tap, Enter or Space skips the teaser without moving on", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/preview.html");
  await next(page, 8);
  await expect(tease(page)).toBeVisible();
  await article(page).dispatchEvent("pointerdown", {
    clientX: 900,
    clientY: 300,
    pointerType: "touch",
  });
  await article(page).dispatchEvent("pointerup", {
    clientX: 900,
    clientY: 300,
    pointerType: "touch",
  });
  await expect(tease(page)).toHaveCount(0);
  await expect(personality(page)).toBeVisible();
  for (const key of ["Enter", " "]) {
    await story(page).focus();
    await page.keyboard.press("ArrowLeft");
    await page.keyboard.press("ArrowRight");
    await expect(tease(page)).toBeVisible();
    await page.keyboard.press(key);
    await expect(tease(page)).toHaveCount(0);
    await expect(personality(page)).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Play story", exact: true }),
    ).toBeVisible();
  }
});

test("playback waits for the teaser before timing the card", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/preview.html");
  await next(page, 7);
  await page.getByRole("button", { name: "Play story", exact: true }).click();
  await page.clock.fastForward(6100);
  await expect(personality(page)).toBeVisible();
  await expect(tease(page)).toBeVisible();
  await page.clock.fastForward(5500);
  await expect(tease(page)).toHaveCount(0);
  await expect(personality(page)).toBeVisible();
  await page.clock.fastForward(2000);
  await expect(summary(page)).toBeVisible();
});
