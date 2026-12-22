import { test, expect, type Page } from "@playwright/test";

const heading = (page: Page, name: string) =>
  page.getByRole("heading", { name, exact: true });

const state = (page: Page) =>
  page.evaluate(() => ({
    listeners: window.fixture.listeners(),
    ready: window.fixture.readyListeners(),
    stale: window.fixture.staleUnsubscribes(),
  }));

const requests = (page: Page, type: string) =>
  page.evaluate(
    (name) =>
      window.fixture.calls.filter((call) => call.type === `ha_wrapped/${name}`)
        .length,
    type,
  );

/** Mark the story element, to tell later whether it is still the same one. */
const mark = (page: Page) =>
  page.locator("ha-wrapped-story").evaluate((element) => {
    element.dataset.kept = "yes";
  });
const kept = (page: Page) => page.locator("ha-wrapped-story[data-kept]");

for (const [name, url] of [
  ["panel", "/preview.html"],
  ["card", "/preview.html?card&story"],
] as const) {
  test(`the ${name} refreshes after a reconnect without disturbing the story`, async ({
    page,
  }) => {
    await page.goto(url);
    await page.locator("ha-wrapped-story").focus();
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("ArrowRight");
    await expect(heading(page, "Your biggest energy users")).toBeVisible();
    await mark(page);
    const before = await state(page);
    expect(before.ready).toBe(before.listeners);
    const recaps = await requests(page, "recap/get");
    const statuses = await requests(page, "status");
    for (let round = 1; round <= 2; round += 1) {
      await page.evaluate(() => {
        window.fixture.reconnect();
      });
      await expect
        .poll(() => requests(page, "recap/get"))
        .toBe(recaps + round);
      await expect
        .poll(() => requests(page, "status"))
        .toBeGreaterThanOrEqual(statuses + round);
      expect(await state(page)).toEqual(before);
    }
    await expect(kept(page)).toBeVisible();
    await expect(heading(page, "Your biggest energy users")).toBeVisible();
    await expect(page.getByRole("alert")).toHaveCount(0);
    // Updates arrive once each.
    const after = await requests(page, "info");
    await page.evaluate(() => window.fixture.privacy(true));
    await expect.poll(() => requests(page, "info")).toBe(after + 1);
    await expect(heading(page, "Your biggest energy users")).toHaveCount(0);
    expect(await requests(page, "info")).toBe(after + 1);
  });

  test(`the ${name} waits for the integration after a restart`, async ({
    page,
  }) => {
    await page.clock.install();
    await page.goto(url);
    await expect(heading(page, "Your Home Wrapped")).toBeVisible();
    await mark(page);
    const before = await state(page);
    await page.evaluate(() => {
      window.fixture.down(true);
      window.fixture.reconnect();
    });
    await page.clock.runFor(20_000);
    await expect(kept(page)).toBeVisible();
    await expect(page.getByRole("alert")).toHaveCount(0);
    expect((await state(page)).listeners).toBe(0);
    // The recap was regenerated while nobody was listening.
    await page.evaluate(() => {
      const [intro] = window.fixture.cards;
      if (intro) intro.headline = "A newer recap";
      window.fixture.down(false);
    });
    await page.clock.runFor(31_000);
    await expect(heading(page, "A newer recap")).toBeVisible();
    await expect(kept(page)).toBeVisible();
    expect(await state(page)).toEqual(before);
  });
}

test("retries stop in the end, and Retry picks up again beside the story", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/preview.html?card&story");
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await mark(page);
  const before = await state(page);
  await page.evaluate(() => {
    window.fixture.down(true);
    window.fixture.reconnect();
  });
  // Each wait starts once the try before it has failed.
  for (let step = 0; step < 20; step += 1) await page.clock.runFor(10_000);
  await expect(page.getByRole("alert")).toContainText(
    "HA Wrapped is not set up.",
  );
  await expect(kept(page)).toBeVisible();
  await page.evaluate(() => {
    window.fixture.down(false);
  });
  await page.getByRole("button", { name: "Retry", exact: true }).click();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(kept(page)).toBeVisible();
  // The tile follows updates again; the card itself does at the next reconnect.
  await page.evaluate(() => {
    window.fixture.reconnect();
  });
  await expect.poll(() => state(page)).toEqual(before);
});

test("a card whose first load fails offers Retry", async ({ page }) => {
  await page.clock.install();
  await page.goto("/preview.html?card&story&down");
  const alert = page.getByRole("alert");
  await expect(alert).toContainText("HA Wrapped is not set up.");
  await page.evaluate(() => {
    window.fixture.down(false);
  });
  await page.getByRole("button", { name: "Retry", exact: true }).click();
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await expect(alert).toHaveCount(0);
  expect((await state(page)).listeners).toBe(2);
});

for (const url of ["/preview.html?down", "/preview.html?card&story&down"])
  test(`${url} loads by itself once the integration is ready`, async ({
    page,
  }) => {
    await page.clock.install();
    await page.goto(url);
    await expect(page.getByRole("alert")).toBeVisible();
    await page.evaluate(() => {
      window.fixture.down(false);
    });
    await page.clock.runFor(16_000);
    await expect(heading(page, "Your Home Wrapped")).toBeVisible();
    await expect(page.getByRole("alert")).toHaveCount(0);
  });

test("nothing keeps listening after the card is removed", async ({ page }) => {
  await page.goto("/preview.html?card&story");
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await page.evaluate(() => {
    document.querySelector("ha-wrapped-card")?.remove();
  });
  await expect
    .poll(() => state(page))
    .toEqual({ listeners: 0, ready: 0, stale: 0 });
});
