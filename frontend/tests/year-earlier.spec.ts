import { test, expect } from "@playwright/test";
import { yearEarlier } from "../src/visuals.js";
import type { StoryCard } from "../src/types.js";

const card = (
  value: number,
  comparison: number | null,
  unit: string,
  details: Record<string, unknown> = { comparison_valid: true },
): StoryCard =>
  ({
    id: "x",
    visual: "big_number",
    headline: "X",
    fact: { value, comparison, unit, details },
  }) as unknown as StoryCard;

test("a valid comparison is put into words", () => {
  expect(yearEarlier(card(80, 100, "m³"))).toBe(
    "A year earlier: 100 m³, so 20% less this time.",
  );
  expect(yearEarlier(card(150, 100, "kWh"))).toBe(
    "A year earlier: 100 kWh, so 50% more this time.",
  );
  expect(yearEarlier(card(100.2, 100, "kWh"))).toBe(
    "A year earlier: 100 kWh, so about the same.",
  );
});

test("temperatures and zero get no percentage", () => {
  expect(yearEarlier(card(30, 28, "°C"))).toBe("A year earlier: 28 °C.");
  expect(yearEarlier(card(5, 0, "m³"))).toBe("A year earlier: 0 m³.");
  expect(
    yearEarlier(
      card(30, 33, "°C", { comparison_valid: true, comparison_minimum: 14 }),
    ),
  ).toBe("A year earlier: low 14 °C, high 33 °C.");
});

test("an invalid comparison says nothing", () => {
  expect(yearEarlier(card(80, 100, "m³", {}))).toBe("");
  expect(yearEarlier(card(80, null, "m³"))).toBe("");
});

test("the year-earlier line waits until the number is revealed", async ({
  page,
}) => {
  await page.goto("/preview.html");
  await page.locator("ha-wrapped-story").focus();
  await page.keyboard.press("ArrowRight");
  const reveal = page.getByRole("button", { name: "Reveal", exact: true });
  const line = page.locator(".year-earlier");
  await expect(reveal).toBeVisible();
  await expect(line).toHaveCount(0); // It would give the answer away.
  await reveal.click();
  await expect(line).toHaveText(
    "A year earlier: 5,200 kWh, so 7% less this time.",
  );
});
