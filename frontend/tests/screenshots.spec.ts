import { test, type Page } from "@playwright/test";
import { readFileSync, writeFileSync } from "node:fs";
import { openMenu } from "./menu.js";

// README screenshots. Regenerate with:
//   SCREENSHOTS=1 RECAP=path/to/recap.json npx playwright test tests/screenshots.spec.ts
// RECAP is a saved `ha_wrapped/recap/get` result (its `recap` object); without it the
// synthetic fixture home is used.
const OUT = "../docs/images";
test.skip(
  !process.env.SCREENSHOTS,
  "Set SCREENSHOTS=1 to regenerate README images",
);
const REAL = process.env.RECAP
  ? (JSON.parse(readFileSync(process.env.RECAP, "utf-8")) as {
      cards: unknown[];
    })
  : null;

async function real(page: Page, url: string): Promise<void> {
  if (REAL)
    await page.addInitScript((cards) => {
      let fixture: { cards: unknown[] } | undefined;
      Object.defineProperty(window, "fixture", {
        configurable: true,
        get: () => fixture,
        set: (value: { cards: unknown[] }) => {
          value.cards.splice(0, value.cards.length, ...cards);
          fixture = value;
        },
      });
    }, REAL.cards);
  await page.goto(url);
}
const story = (page: Page) => page.locator("ha-wrapped-story").first();
async function stepTo(page: Page, steps: number): Promise<void> {
  const next = story(page).getByRole("button", { name: "Next", exact: true });
  for (let step = 0; step < steps; step += 1) await next.click();
  await page.waitForTimeout(1400);
}

test("panel", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop");
  await page.setViewportSize({ width: 1180, height: 860 });
  await real(page, "/preview.html?dark");
  await stepTo(page, 3);
  await page.screenshot({ path: `${OUT}/panel-story.png` });
  await stepTo(page, 12);
  await story(page).screenshot({ path: `${OUT}/story-personality.png` });
});

test("strip", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop");
  await page.setViewportSize({ width: 900, height: 900 });
  await real(page, "/preview.html?dark");
  for (const [index, name] of [
    [0, "intro"],
    [1, "energy"],
    [14, "changes"],
  ] as const) {
    if (index) await stepTo(page, index - (await position(page)));
    else await page.waitForTimeout(1400);
    await story(page)
      .locator("article")
      .screenshot({ path: `${OUT}/story-${name}.png` });
  }
});
const position = async (page: Page): Promise<number> =>
  Number(
    (
      (await story(page).locator(".position > span").textContent()) ?? "1"
    ).split("/")[0],
  ) - 1;

test("phone", async ({ page }, info) => {
  test.skip(info.project.name !== "iphone");
  await real(page, "/preview.html?card&story");
  await stepTo(page, 14);
  await page.screenshot({ path: `${OUT}/phone-story.png` });
});

test("card", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop");
  await page.setViewportSize({ width: 560, height: 760 });
  await real(page, "/preview.html?card&story&dark");
  await stepTo(page, 1);
  await page
    .locator("ha-wrapped-card")
    .screenshot({ path: `${OUT}/dashboard-card.png` });
});

test("share", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop");
  await real(page, "/preview.html");
  await stepTo(page, 11);
  await openMenu(page);
  await story(page)
    .getByRole("button", { name: "Share image", exact: true })
    .click();
  const img = story(page).getByRole("dialog").locator("img");
  await img.waitFor();
  await page.waitForTimeout(400);
  const data = await img.evaluate(async (element: HTMLImageElement) => {
    const bytes = new Uint8Array(
      await (await fetch(element.src)).arrayBuffer(),
    );
    let text = "";
    for (const byte of bytes) text += String.fromCharCode(byte);
    return btoa(text);
  });
  writeFileSync(`${OUT}/share-image.png`, Buffer.from(data, "base64"));
});
