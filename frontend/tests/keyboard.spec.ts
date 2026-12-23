import { test, expect, type Page } from "@playwright/test";

const heading = (page: Page, name: string) =>
  page.getByRole("heading", { name, exact: true });

test("the story is a focusable, labelled region", async ({ page }) => {
  await page.goto("/preview.html");
  const story = page.getByRole("region", { name: "Wrapped story" });
  await expect(story).toHaveAttribute("tabindex", "0");
  await story.focus();
  await expect(story).toBeFocused();
});

test("arrow keys stop at the first and last cards", async ({ page }) => {
  await page.goto("/preview.html");
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  const story = page.locator("ha-wrapped-story");
  await story.focus();
  await page.keyboard.press("ArrowLeft");
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await expect(story.getByText("1 / ", { exact: false })).toBeVisible();
  const total = await page.evaluate(() => window.fixture.cards.length);
  for (let i = 0; i < total + 2; i++) await page.keyboard.press("ArrowRight");
  await expect(
    story.getByText(`${String(total)} / ${String(total)}`, { exact: false }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Next", exact: true }),
  ).toBeDisabled();
  await page.keyboard.press("ArrowLeft");
  await expect(
    story.getByText(`${String(total - 1)} / ${String(total)}`, {
      exact: false,
    }),
  ).toBeVisible();
});

test("modified arrow keys are left to the browser", async ({ page }) => {
  await page.goto("/preview.html");
  await page.locator("ha-wrapped-story").focus();
  for (const key of ["Alt+ArrowRight", "Control+ArrowRight", "Meta+ArrowRight"])
    await page.keyboard.press(key);
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
});

test("Space toggles playback from the story but not from a focused button", async ({
  page,
}) => {
  await page.goto("/preview.html");
  await page.clock.install();
  await page.locator("ha-wrapped-story").focus();
  await page.keyboard.press("Space");
  await expect(
    page.getByRole("button", { name: "Pause", exact: true }),
  ).toBeVisible();
  await page.keyboard.press("Space");
  await expect(
    page.getByRole("button", { name: "Play story", exact: true }),
  ).toBeVisible();
  // Space on "Next" activates the button once; the story does not also toggle.
  const next = page.getByRole("button", { name: "Next", exact: true });
  await next.focus();
  await page.keyboard.press("Space");
  await expect(heading(page, "Electricity from the grid")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Play story", exact: true }),
  ).toBeVisible();
});

test("keys inside the menu's checkbox do not move the story", async ({
  page,
}) => {
  await page.goto("/preview.html");
  await page.getByRole("button", { name: "More options", exact: true }).click();
  const reduced = page.getByRole("checkbox", {
    name: "Reduced motion",
    exact: true,
  });
  await reduced.focus();
  await page.keyboard.press("ArrowRight");
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(
    page.getByRole("button", { name: "More options", exact: true }),
  ).toBeFocused();
});

test("Tab walks the story controls in order", async ({ page }) => {
  await page.goto("/preview.html");
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await page.getByRole("button", { name: "Previous", exact: true }).focus();
  for (const name of ["Play story", "Next", "More options"]) {
    await page.keyboard.press("Tab");
    await expect(page.getByRole("button", { name, exact: true })).toBeFocused();
  }
  await page.keyboard.press("Shift+Tab");
  await expect(
    page.getByRole("button", { name: "Next", exact: true }),
  ).toBeFocused();
});

test("the arrow keys keep working when the focused part of a card goes away", async ({
  page,
}) => {
  await page.goto("/preview.html");
  const story = page.locator("ha-wrapped-story");
  await story.focus();
  for (let i = 0; i < 3; i++) await page.keyboard.press("ArrowRight");
  await expect(heading(page, "Your energy, month by month")).toBeVisible();
  await story.locator("summary").focus();
  await page.keyboard.press("ArrowRight");
  await expect(heading(page, "A week at home")).toBeVisible();
  await expect(story).toBeFocused();
  for (let i = 0; i < 5; i++) await page.keyboard.press("ArrowRight");
  await expect(heading(page, "Your home at a glance")).toBeVisible();
  await page
    .getByRole("button", { name: "Electricity from the grid" })
    .press("Enter");
  await expect(heading(page, "Electricity from the grid")).toBeVisible();
  await expect(story).toBeFocused();
  await page.keyboard.press("ArrowRight");
  await expect(heading(page, "Your biggest energy users")).toBeVisible();
  // Focus on the controls stays there.
  const next = page.getByRole("button", { name: "Next", exact: true });
  await next.press("Enter");
  await expect(heading(page, "Your energy, month by month")).toBeVisible();
  await expect(next).toBeFocused();
});
