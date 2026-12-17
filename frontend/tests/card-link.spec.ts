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
