import { test, expect, type Page } from "@playwright/test";

const heading = (page: Page, name: string) =>
  page.getByRole("heading", { name, exact: true });

/** Detach an element and put it back where it was, as HA does when it moves views. */
async function reattach(page: Page, selector: string): Promise<void> {
  await page.evaluate((selector) => {
    const element = document.querySelector(selector);
    if (!element) throw new Error(`${selector} missing`);
    element.remove();
    document.querySelector("#app")?.append(element);
  }, selector);
}

test("the panel resubscribes after it is detached and reattached", async ({
  page,
}) => {
  await page.goto("/preview.html");
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  const before = await page.evaluate(() => window.fixture.listeners());
  expect(before).toBeGreaterThan(0);
  await page.evaluate(() => {
    document.querySelector("ha-wrapped-panel")?.remove();
  });
  await expect
    .poll(() => page.evaluate(() => window.fixture.listeners()))
    .toBe(0);
  await page.evaluate(() => {
    const panel = document.createElement("ha-wrapped-panel");
    Object.assign(panel, { hass: window.fixture.hass });
    document.querySelector("#app")?.append(panel);
  });
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await expect
    .poll(() => page.evaluate(() => window.fixture.listeners()))
    .toBe(before);
});

test("the same panel element keeps working after a detach and reattach", async ({
  page,
}) => {
  await page.goto("/preview.html");
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  const before = await page.evaluate(() => window.fixture.listeners());
  await reattach(page, "ha-wrapped-panel");
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await expect
    .poll(() => page.evaluate(() => window.fixture.listeners()))
    .toBe(before);
  // One key press moves one card: the keyboard handler is not bound twice.
  await page.locator("ha-wrapped-story").focus();
  await page.keyboard.press("ArrowRight");
  await expect(heading(page, "Electricity from the grid")).toBeVisible();
  await page.keyboard.press("ArrowRight");
  await expect(heading(page, "Your biggest energy users")).toBeVisible();
});

test("a reattached story stops playback and keeps its keyboard handling", async ({
  page,
}) => {
  await page.goto("/preview.html?card&story");
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await page.clock.install();
  await page.getByRole("button", { name: "Play story", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Pause", exact: true }),
  ).toBeVisible();
  await page.evaluate(() => {
    const story = document
      .querySelector("ha-wrapped-card")
      ?.shadowRoot?.querySelector("ha-wrapped-tile")
      ?.shadowRoot?.querySelector("ha-wrapped-story");
    if (!story?.parentNode) throw new Error("story missing");
    const parent = story.parentNode;
    const next = story.nextSibling;
    story.remove();
    parent.insertBefore(story, next);
  });
  await expect(
    page.getByRole("button", { name: "Play story", exact: true }),
  ).toBeVisible();
  await page.clock.fastForward(12000);
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await page.locator("ha-wrapped-story").focus();
  await page.keyboard.press("ArrowRight");
  await expect(heading(page, "Electricity from the grid")).toBeVisible();
  await page.keyboard.press("ArrowRight");
  await expect(heading(page, "Your biggest energy users")).toBeVisible();
});

test("a websocket reconnect moves the panel to the new connection", async ({
  page,
}) => {
  await page.goto("/preview.html");
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  const before = await page.evaluate(() => window.fixture.listeners());
  await page.evaluate(() => {
    const panel = document.querySelector("ha-wrapped-panel");
    if (!panel) throw new Error("panel missing");
    // HA hands every element a new hass with a new connection after a reconnect.
    const hass = {
      ...window.fixture.hass,
      connection: { ...window.fixture.hass.connection },
    };
    window.fixture.hass = hass;
    Object.assign(panel, { hass });
  });
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await expect
    .poll(() => page.evaluate(() => window.fixture.listeners()))
    .toBe(before);
});
