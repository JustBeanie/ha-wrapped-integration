import { test, expect } from "@playwright/test";
import { openMenu } from "./menu.js";

const story = (page: import("@playwright/test").Page) =>
  page.locator("ha-wrapped-story").first();

test("controls: none hides every button but tap and keys still move", async ({
  page,
}) => {
  await page.goto("/preview.html?card&story&bare");
  await expect(
    story(page).getByRole("heading", {
      name: "Your Home Wrapped",
      exact: true,
    }),
  ).toBeVisible();
  await expect(story(page).getByRole("button")).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Regenerate recap" }),
  ).toHaveCount(0);
  await story(page).focus();
  await page.keyboard.press("ArrowRight");
  await expect(
    story(page).getByRole("heading", { name: "Electricity from the grid" }),
  ).toBeVisible();
});

test("autoplay starts on load and loops back to the first card", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/preview.html?card&story&autoplay");
  await expect(
    story(page).getByRole("button", { name: "Pause", exact: true }),
  ).toBeVisible();
  const outro = story(page).getByRole("heading", {
    name: "That's your Home Wrapped",
  });
  for (let card = 0; card < 12 && !(await outro.isVisible()); card += 1)
    await page.clock.fastForward(6100);
  await expect(
    story(page).getByRole("heading", { name: "That's your Home Wrapped" }),
  ).toBeVisible();
  await page.clock.fastForward(6100);
  await expect(
    story(page).getByRole("heading", {
      name: "Your Home Wrapped",
      exact: true,
    }),
  ).toBeVisible();
});

test("autoplay respects reduced motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.clock.install();
  await page.goto("/preview.html?card&story&autoplay");
  await page.clock.fastForward(13000);
  await expect(
    story(page).getByRole("heading", {
      name: "Your Home Wrapped",
      exact: true,
    }),
  ).toBeVisible();
});

test("the editor offers controls and autoplay for inline stories", async ({
  page,
}) => {
  await page.goto("/preview.html?editor");
  await expect(page.getByRole("combobox", { name: "Controls" })).toHaveCount(0);
  await page
    .getByRole("combobox", { name: "Display", exact: true })
    .selectOption("story");
  const configs: unknown[] = [];
  await page.exposeFunction("seen", (config: unknown) => {
    configs.push(config);
  });
  await page.evaluate(() => {
    document
      .querySelector(".editor")
      ?.addEventListener("config-changed", (e) => {
        (window as unknown as { seen: (c: unknown) => void }).seen(
          (e as CustomEvent<{ config: unknown }>).detail.config,
        );
      });
  });
  await page
    .getByRole("combobox", { name: "Controls", exact: true })
    .selectOption("none");
  await page.getByRole("checkbox", { name: "Autoplay and loop" }).check();
  await expect
    .poll(() => configs.at(-1))
    .toMatchObject({ mode: "story", controls: "none", autoplay: true });
});

test("an inline story card keeps only its controls below the story", async ({
  page,
}) => {
  await page.goto("/preview.html?card&story");
  const menu = await openMenu(page);
  await menu.getByRole("button", { name: "Regenerate recap" }).click();
  await page.evaluate(() => {
    window.fixture.publishJob({
      state: "ready",
      progress: 1,
      finished: new Date().toISOString(),
    });
  });
  await expect(
    story(page).getByRole("heading", {
      name: "Your Home Wrapped",
      exact: true,
    }),
  ).toBeVisible();
  await expect(page.getByText("Recap ready.", { exact: true })).toHaveCount(0);
  await expect(page.locator("ha-wrapped-card a:not([slot])")).toHaveCount(0);
  await openMenu(page);
  const open = page.getByRole("link", { name: "Open Wrapped" });
  await expect(open).toBeVisible();
  expect(await open.getAttribute("slot")).toBe("menu");
});

test("the teaser card links to Wrapped under the summary", async ({ page }) => {
  await page.goto("/preview.html?card");
  const open = page.getByRole("link", { name: "Open Wrapped" });
  await expect(open).toBeVisible();
  expect(await open.getAttribute("slot")).toBeNull();
});

test("a recap from an older engine gets a quiet note in the menu", async ({
  page,
}) => {
  await page.goto("/preview.html?card&story&stale");
  const menu = await openMenu(page);
  await expect(
    menu.getByText("New in this version: regenerate for the latest cards."),
  ).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0); // Never a blocking banner.
});

test("a current recap has no regenerate note", async ({ page }) => {
  await page.goto("/preview.html?card&story");
  const menu = await openMenu(page);
  await expect(menu.getByText(/New in this version/)).toHaveCount(0);
});

test("the card resubscribes after Home Assistant moves it between views", async ({
  page,
}) => {
  await page.goto("/preview.html?card");
  await expect(page.locator("ha-wrapped-tile")).toBeVisible();
  const before = await page.evaluate(() => window.fixture.listeners());
  await page.evaluate(() => {
    const card = document.querySelector("ha-wrapped-card");
    if (!card) throw new Error("card missing");
    card.remove();
    document.querySelector("#app")?.append(card);
  });
  await expect
    .poll(() => page.evaluate(() => window.fixture.listeners()))
    .toBe(before);
});
