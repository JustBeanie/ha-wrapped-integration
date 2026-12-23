import { test, expect, type Page } from "@playwright/test";

const position = (page: Page) =>
  page.getByRole("img", { name: /^Card \d+ of \d+$/ });

test("a #card link opens the story at that card", async ({ page }) => {
  await page.goto("/preview.html#card=top");
  await expect(
    page.getByRole("heading", {
      name: "Your biggest energy users",
      exact: true,
    }),
  ).toBeVisible();
  await expect(position(page)).toHaveAccessibleName(/^Card 3 of \d+$/);
});

test("an unknown #card id falls back to the first card", async ({ page }) => {
  await page.goto("/preview.html#card=no-such-card");
  await expect(
    page.getByRole("heading", { name: "Your Home Wrapped", exact: true }),
  ).toBeVisible();
  await expect(position(page)).toHaveAccessibleName(/^Card 1 of \d+$/);
});

const lastRecap = (page: Page) =>
  page.evaluate(() =>
    window.fixture.calls
      .filter((call) => call.type === "ha_wrapped/recap/get")
      .at(-1),
  );

/** What Home Assistant's own navigation does: push the address, then announce it. */
const navigate = (page: Page, url: string) =>
  page.evaluate((target) => {
    history.pushState(null, "", target);
    window.dispatchEvent(
      new CustomEvent("location-changed", { detail: { replace: false } }),
    );
  }, url);

test("Open Wrapped keeps the card's scope and period", async ({ page }) => {
  await page.goto("/preview.html?card");
  const open = page.getByRole("link", { name: "Open Wrapped" });
  await expect(open).toHaveAttribute("href", "/wrapped?scope=home&year=2025");
  for (const [scope, period, query] of [
    ["home", { year: 2024, month: 3 }, "scope=home&year=2024&month=3"],
    [
      "me",
      { year: 2024, start: "2024-02-01", end: "2024-03-01" },
      "scope=user&year=2024&start=2024-02-01&end=2024-03-01",
    ],
  ] as const) {
    await page.evaluate(
      (config) => {
        window.fixture.config({ type: "custom:ha-wrapped-card", ...config });
      },
      { scope, period },
    );
    await expect(open).toHaveAttribute("href", `/wrapped?${query}`);
  }
  await open.click();
  expect(new URL(page.url()).search).toBe(
    "?scope=user&year=2024&start=2024-02-01&end=2024-03-01",
  );
});

test("an open panel follows links and the back button", async ({ page }) => {
  await page.goto("/preview.html");
  await expect(position(page)).toHaveAccessibleName(/^Card 1 of \d+$/);
  await navigate(page, "/preview.html?scope=home&year=2024&month=3#card=top");
  await expect.poll(() => lastRecap(page)).toMatchObject({
    scope: "home",
    year: 2024,
    month: 3,
  });
  await expect(
    page.getByRole("combobox", { name: "Month", exact: true }),
  ).toHaveValue("3");
  await expect(position(page)).toHaveAccessibleName(/^Card 3 of \d+$/);
  await page.goBack();
  await expect(
    page.getByRole("combobox", { name: "Period", exact: true }),
  ).toHaveValue("year");
  await expect(page.getByLabel("Year", { exact: true })).toHaveValue("2025");
});

test("an open panel keeps the user's choice unless a link says otherwise", async ({
  page,
}) => {
  await page.goto("/preview.html?scope=home&year=2024");
  const year = page.getByLabel("Year", { exact: true });
  await expect(year).toHaveValue("2024");
  await year.fill("2023");
  await year.blur();
  // Home Assistant's dialogs push and pop history without changing the address.
  await page.evaluate(() => {
    history.pushState({ dialog: true }, "");
  });
  await page.goBack();
  // Leaving for another panel is announced here too.
  await navigate(page, "/lovelace?scope=home&year=2022");
  await expect(year).toHaveValue("2023");
  // The same link again is a request to see its recap.
  await navigate(page, "/preview.html?scope=home&year=2024");
  await expect(year).toHaveValue("2024");
});
