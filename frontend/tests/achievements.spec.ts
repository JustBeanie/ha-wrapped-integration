import { test, expect } from "@playwright/test";

test("the summary card shows reached achievements as a badge row", async ({
  page,
}) => {
  await page.goto("/preview.html");
  const story = page.locator("ha-wrapped-story");
  await story.focus();
  const summary = page.getByRole("heading", {
    name: "Your home at a glance",
    exact: true,
  });
  for (let step = 0; step < 12 && !(await summary.isVisible()); step++)
    await page.keyboard.press("ArrowRight");
  await expect(summary).toBeVisible();
  const badges = page.getByRole("list", { name: "Achievements" }).locator("li");
  await expect(badges).toHaveText(["1,000 Automations", "Backed Up"]);
  await expect(badges.first()).toHaveAttribute(
    "title",
    "Automations triggered 1,000 times.",
  );
});

test("a recap without milestones shows no achievements row", async ({
  page,
}) => {
  await page.goto("/preview.html?user&personal");
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(page.locator(".summary-item")).toBeVisible();
  await expect(page.getByRole("list", { name: "Achievements" })).toHaveCount(0);
});
