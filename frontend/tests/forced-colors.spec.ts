import { test, expect, type Locator } from "@playwright/test";

/** True when a computed colour would paint something. */
const painted = (color: string): boolean =>
  color !== "" && color !== "transparent" && !/rgba\(.*,\s*0\)$/.test(color);

interface Computed {
  background: string;
  border: string;
  borderWidth: string;
  outline: string;
  outlineStyle: string;
  outlineWidth: string;
}

const style = (locator: Locator, pseudo?: string): Promise<Computed> =>
  locator.evaluate((el, pseudo) => {
    const s = getComputedStyle(el, pseudo);
    return {
      background: s.backgroundColor,
      border: s.borderTopColor,
      borderWidth: s.borderTopWidth,
      outline: s.outlineColor,
      outlineStyle: s.outlineStyle,
      outlineWidth: s.outlineWidth,
    };
  }, pseudo);

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
});

test("high contrast keeps progress segments, bars and tiles visible", async ({
  page,
}) => {
  await page.goto("/preview.html");
  const story = page.locator("ha-wrapped-story");
  await story.focus();
  await page.keyboard.press("ArrowRight");
  await expect(
    page.getByRole("heading", {
      name: "Electricity from the grid",
      exact: true,
    }),
  ).toBeVisible();

  // Every segment has an outline; the finished one is filled.
  const segments = story.locator(".segments i");
  for (const segment of await segments.all()) {
    const s = await style(segment);
    expect(painted(s.border)).toBe(true);
    expect(parseFloat(s.borderWidth)).toBeGreaterThan(0);
  }
  const done = await style(
    story.locator(".segments i.done").first(),
    "::after",
  );
  expect(painted(done.background)).toBe(true);
  // Unfilled segments show only the outline, so filled and unfilled differ.
  const todo = await segments
    .last()
    .evaluate((el) => getComputedStyle(el, "::after").width);
  expect(parseFloat(todo)).toBe(0);
  expect(done.background).not.toBe((await style(segments.last())).background);

  const bar = story.locator(".bar").first();
  for (let step = 0; step < 6 && !(await bar.count()); step++)
    await page.keyboard.press("ArrowRight");
  await expect(bar).toBeAttached();
  expect(painted((await style(bar)).background)).toBe(true);

  // The summary tiles are buttons with a visible border.
  const summary = page.getByRole("heading", {
    name: "Your home at a glance",
    exact: true,
  });
  for (let step = 0; step < 12 && !(await summary.isVisible()); step++)
    await page.keyboard.press("ArrowRight");
  await expect(summary).toBeVisible();
  const tile = await style(story.locator(".summary-item").first());
  expect(painted(tile.border)).toBe(true);
  expect(parseFloat(tile.borderWidth)).toBeGreaterThan(0);
  const badge = await style(story.locator(".achievements li").first());
  expect(painted(badge.border)).toBe(true);
});

test("high contrast keeps keyboard focus rings visible", async ({ page }) => {
  await page.goto("/preview.html");
  const next = page.getByRole("button", { name: "Next", exact: true });
  await expect(next).toBeVisible();
  await next.focus();
  await page.keyboard.press("Shift+Tab");
  await page.keyboard.press("Tab");
  await expect(next).toBeFocused();
  const ring = await style(next);
  expect(ring.outlineStyle).toBe("solid");
  expect(parseFloat(ring.outlineWidth)).toBeGreaterThan(0);
  expect(painted(ring.outline)).toBe(true);
});
