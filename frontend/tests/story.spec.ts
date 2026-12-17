import { test, expect } from "@playwright/test";
import { openMenu } from "./menu.js";

test("tap, swipe and hold use the same story navigation", async ({ page }) => {
  await page.goto("/preview.html");
  const surface = page.locator("ha-wrapped-story article");
  await expect(surface).toBeVisible();
  await surface.dispatchEvent("pointerdown", {
    clientX: 200,
    clientY: 150,
    pointerType: "touch",
  });
  await surface.dispatchEvent("pointerup", {
    clientX: 100,
    clientY: 150,
    pointerType: "touch",
  });
  await expect(
    page.getByRole("heading", {
      name: "Electricity from the grid",
      exact: true,
    }),
  ).toBeVisible();
  await surface.dispatchEvent("pointerdown", {
    clientX: 100,
    clientY: 150,
    pointerType: "touch",
  });
  await surface.dispatchEvent("pointerup", {
    clientX: 200,
    clientY: 150,
    pointerType: "touch",
  });
  await expect(
    page.getByRole("heading", { name: "Your Home Wrapped", exact: true }),
  ).toBeVisible();
  await page.clock.install();
  await page.getByRole("button", { name: "Play story", exact: true }).click();
  await surface.dispatchEvent("pointerdown", { clientX: 150, clientY: 150 });
  await page.clock.fastForward(300);
  await expect(
    page.getByRole("button", { name: "Play story", exact: true }),
  ).toBeVisible();
  await page.clock.fastForward(8000);
  await expect(
    page.getByRole("heading", { name: "Your Home Wrapped", exact: true }),
  ).toBeVisible();
  await surface.dispatchEvent("pointerup", { clientX: 150, clientY: 150 });
  await page.clock.fastForward(6100);
  await expect(
    page.getByRole("heading", {
      name: "Electricity from the grid",
      exact: true,
    }),
  ).toBeVisible();
});

test("opening status pauses playback and the editor supports month configuration", async ({
  page,
}) => {
  await page.goto("/preview.html");
  await page.clock.install();
  await page.getByRole("button", { name: "Play story", exact: true }).click();
  await page
    .getByRole("button", { name: "Generation status", exact: true })
    .click();
  await page.clock.fastForward(12000);
  await page
    .getByRole("button", { name: "Back to story", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Your Home Wrapped", exact: true }),
  ).toBeVisible();
  await page.goto("/preview.html?editor");
  await page
    .getByRole("combobox", { name: "Period", exact: true })
    .selectOption("month");
  await page
    .getByRole("combobox", { name: "Month", exact: true })
    .selectOption("6");
  await expect(
    page.getByRole("combobox", { name: "Month", exact: true }),
  ).toHaveValue("6");
});

test("panel story, keyboard and summary navigation", async ({ page }) => {
  await page.goto("/preview.html");
  await expect(
    page.getByRole("heading", { name: "Your Home Wrapped", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(
    page.getByRole("heading", {
      name: "Electricity from the grid",
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    page.getByText("85% of period hours recorded.", { exact: false }),
  ).toBeVisible();
  await page.locator("ha-wrapped-story").focus();
  await page.keyboard.press("ArrowRight");
  await expect(
    page.getByRole("heading", { name: "Your biggest energy users" }),
  ).toBeVisible();
  await page.keyboard.press("ArrowLeft");
  await expect(
    page.getByRole("heading", {
      name: "Electricity from the grid",
      exact: true,
    }),
  ).toBeVisible();
  for (let i = 0; i < 8; i++)
    await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Your home at a glance" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Electricity from the grid" }).click();
  await expect(
    page.getByRole("heading", {
      name: "Electricity from the grid",
      exact: true,
    }),
  ).toBeVisible();
});

test("all visual types render actual accessible values", async ({ page }) => {
  await page.goto("/preview.html");
  const headings = [
    "Your Home Wrapped",
    "Electricity from the grid",
    "Your biggest energy users",
    "Your energy, month by month",
    "A week at home",
    "When your home was busiest",
    "Your warmest and coolest moments",
    "Places in your year",
    "Gadget Collector",
    "Your home at a glance",
    "That's your Home Wrapped",
  ];
  for (const [index, heading] of headings.entries()) {
    await expect(
      page.getByRole("heading", { name: heading, exact: true }),
    ).toBeVisible();
    if ([3, 4, 5].includes(index)) {
      if (!(await page.getByRole("table").isVisible()))
        await page.getByText("Chart values", { exact: true }).click();
      await expect(page.getByRole("table")).toBeVisible();
    }
    if (index < headings.length - 1)
      await page.getByRole("button", { name: "Next", exact: true }).click();
  }
  await expect(
    page.getByRole("button", { name: "Next", exact: true }),
  ).toBeDisabled();
});

test("reduced motion prevents automatic playback", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/preview.html");
  await expect(page.getByRole("button", { name: "Play story" })).toBeDisabled();
  await openMenu(page);
  await expect(
    page.getByRole("checkbox", { name: "Reduced motion" }),
  ).toBeChecked();
  await page.clock.install();
  await page.clock.fastForward(15000);
  await expect(
    page.getByRole("heading", { name: "Your Home Wrapped", exact: true }),
  ).toBeVisible();
});

test("month and custom date controls send distinct period requests", async ({
  page,
}) => {
  await page.goto("/preview.html");
  await page
    .getByRole("combobox", { name: "Period", exact: true })
    .selectOption("month");
  await page
    .getByRole("combobox", { name: "Month", exact: true })
    .selectOption("3");
  await expect
    .poll(() =>
      page.evaluate(() =>
        window.fixture.calls
          .filter((c) => c.type === "ha_wrapped/recap/get")
          .at(-1),
      ),
    )
    .toMatchObject({ year: 2025, month: 3 });
  await page
    .getByRole("combobox", { name: "Period", exact: true })
    .selectOption("custom");
  await page.getByLabel("From", { exact: true }).fill("2025-02-01");
  await page.getByLabel("Through", { exact: true }).fill("2025-02-28");
  await page.getByLabel("Through", { exact: true }).blur();
  await expect
    .poll(() =>
      page.evaluate(() =>
        window.fixture.calls
          .filter((c) => c.type === "ha_wrapped/recap/get")
          .at(-1),
      ),
    )
    .toMatchObject({ start: "2025-02-01", end: "2025-03-01" });
});

test("permissions, inline card and card editor", async ({ page }) => {
  await page.goto("/preview.html?user");
  await expect(page.getByRole("option", { name: "Home Wrapped" })).toHaveCount(
    0,
  );
  await expect(
    page.getByRole("button", { name: "Generation status" }),
  ).toHaveCount(0);
  await page.goto("/preview.html?card&story");
  await expect(
    page.getByRole("heading", { name: "Your Home Wrapped", exact: true }),
  ).toBeVisible();
  await page.goto("/preview.html?editor");
  await page
    .getByRole("combobox", { name: "Display", exact: true })
    .selectOption("story");
  await expect(
    page.getByRole("combobox", { name: "Display", exact: true }),
  ).toHaveValue("story");
});

test("admin status and dark mobile layout", async ({ page }) => {
  await page.goto("/preview.html?dark");
  await page.getByRole("button", { name: "Generation status" }).click();
  await expect(
    page.getByRole("heading", { name: "Recorder", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("Backup inventory unavailable.", { exact: true }),
  ).toHaveCount(2);
  await page.getByRole("button", { name: "Back to story" }).click();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});

test("stale response cannot replace a newly selected scope", async ({
  page,
}) => {
  await page.goto("/preview.html");
  await expect(
    page.getByRole("heading", { name: "Your Home Wrapped", exact: true }),
  ).toBeVisible();
  await page.evaluate(() => {
    window.fixture.delay(250);
  });
  await page.getByLabel("Year", { exact: true }).fill("2024");
  await page.getByLabel("Year", { exact: true }).blur();
  await page
    .getByRole("combobox", { name: "Recap", exact: true })
    .selectOption("user");
  await expect(
    page.getByText("No story cards are available for this period."),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Your Home Wrapped", exact: true }),
  ).toHaveCount(0);
});

test("playback holds its place while the page or card is out of sight", async ({
  page,
}) => {
  await page.goto("/preview.html");
  await page.clock.install();
  const showing = (name: string) =>
    expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Play story", exact: true }).click();
  await showing("Your Home Wrapped");
  const setHidden = (hidden: boolean) =>
    page.evaluate((value) => {
      Object.defineProperty(document, "hidden", {
        configurable: true,
        get: () => value,
      });
      document.dispatchEvent(new Event("visibilitychange"));
    }, hidden);
  await setHidden(true);
  await page.clock.fastForward(20000);
  await showing("Your Home Wrapped");
  await expect(
    page.getByRole("button", { name: "Pause", exact: true }),
  ).toBeVisible();
  await setHidden(false);
  await page.clock.fastForward(6100);
  await showing("Electricity from the grid");
  // This card asks for a guess first; skipping it resumes playback.
  await page
    .locator("ha-wrapped-story")
    .getByRole("button", { name: "Skip", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Pause", exact: true }),
  ).toBeVisible();

  // A card scrolled off screen also waits for the reader.
  await page.locator("ha-wrapped-story").evaluate((element: HTMLElement) => {
    element.style.transform = "translateY(-100000px)";
  });
  await expect
    .poll(() =>
      page
        .locator("ha-wrapped-story .segments")
        .evaluate((element) => element.classList.contains("away")),
    )
    .toBe(true);
  await page.clock.fastForward(20000);
  await showing("Electricity from the grid");
  await page.locator("ha-wrapped-story").evaluate((element: HTMLElement) => {
    element.style.transform = "";
  });
  await expect(page.locator("ha-wrapped-story .segments.away")).toHaveCount(0);
  await page.clock.fastForward(6100);
  await showing("Your biggest energy users");
});

test("More options is a disclosure that moves focus in and back out", async ({
  page,
}) => {
  await page.goto("/preview.html");
  const more = page.getByRole("button", { name: "More options", exact: true });
  await expect(more).not.toHaveAttribute("aria-haspopup");
  await more.click();
  await expect(more).toHaveAttribute("aria-expanded", "true");
  await expect(
    page.getByRole("button", { name: "Share image", exact: true }),
  ).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(more).toHaveAttribute("aria-expanded", "false");
  await expect(more).toBeFocused();
});

test("the live region announces the position and the card headline", async ({
  page,
}) => {
  await page.goto("/preview.html");
  const live = page.locator("ha-wrapped-story [aria-live]");
  await expect(live).toHaveText(/^1 \/ \d+: Your Home Wrapped$/);
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(live).toHaveText(/^2 \/ \d+: Electricity from the grid$/);
});

test("turning on reduced motion mid count shows the final metric", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/preview.html");
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await page.getByRole("button", { name: "Skip", exact: true }).click();
  const value = page.locator("ha-wrapped-story .metric .value").first();
  await expect(value).toBeVisible();
  await page.clock.runFor(100);
  await openMenu(page);
  await page.getByRole("checkbox", { name: "Reduced motion" }).check();
  await page.clock.runFor(50);
  const shown = await value.textContent();
  await page.clock.runFor(3000);
  await expect(value).toHaveText(shown ?? "");
});

test("guess the number: slide, reveal, and see how close it was", async ({
  page,
}) => {
  await page.goto("/preview.html");
  await page.getByRole("button", { name: "Next", exact: true }).click();
  const story = page.locator("ha-wrapped-story").first();
  const slider = story.getByRole("slider", { name: "Guess the number first" });
  await expect(slider).toBeVisible();
  // The real number stays hidden until the guess is in.
  await expect(story.locator(".metric")).toHaveCount(0);
  await expect(slider).toHaveAttribute("max", "20000");
  await slider.fill("4000");
  await expect(slider).toHaveAttribute("aria-valuetext", "4,000 kWh");
  // Arrow keys move the slider, not the story.
  await slider.focus();
  await page.keyboard.press("ArrowRight");
  await expect(slider).toHaveValue("4200");
  await expect(
    page.getByRole("heading", { name: "Electricity from the grid" }),
  ).toBeVisible();
  await story.getByRole("button", { name: "Reveal", exact: true }).click();
  await expect(story.locator(".metric .value")).toHaveText("4,812");
  await expect(story.getByRole("status")).toHaveText(
    /So close! You guessed 4,200\s+kWh\. It was 4,812 kWh\./,
  );
  await expect(slider).toHaveCount(0);
  await expect(story).toBeFocused();
  // Once answered, it stays answered.
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowLeft");
  await expect(story.locator(".metric .value")).toHaveText("4,812");
});

test("Enter reveals the guess at once under reduced motion", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/preview.html");
  await page.getByRole("button", { name: "Next", exact: true }).click();
  const story = page.locator("ha-wrapped-story").first();
  const slider = story.getByRole("slider", { name: "Guess the number first" });
  await slider.fill("12000");
  await slider.press("Enter");
  // No count-up: the final number is there straight away.
  await expect(story.locator(".metric .value")).toHaveText("4,812");
  await expect(story.getByRole("status")).toContainText("Too high!");
});

test("skipping the guess shows the number without a verdict", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/preview.html");
  await page.getByRole("button", { name: "Play story", exact: true }).click();
  await page.clock.fastForward(6100);
  const story = page.locator("ha-wrapped-story").first();
  const skip = story.getByRole("button", { name: "Skip", exact: true });
  await expect(skip).toBeVisible();
  // Autoplay waits for the guess.
  await expect(
    story.getByRole("button", { name: "Play story", exact: true }),
  ).toBeVisible();
  await page.clock.fastForward(12000);
  await expect(skip).toBeVisible();
  await skip.click();
  await expect(story.getByRole("slider")).toHaveCount(0);
  await expect(story.getByRole("status")).toHaveCount(0);
  await page.clock.runFor(2000);
  await expect(story.locator(".metric .value")).toHaveText("4,812");
  // Playback picks up where it left off.
  await expect(
    story.getByRole("button", { name: "Pause", exact: true }),
  ).toBeVisible();
  await page.clock.fastForward(6100);
  await expect(
    page.getByRole("heading", { name: "Your biggest energy users" }),
  ).toBeVisible();
});

test("wall-tablet and autoplay cards never ask for a guess", async ({
  page,
}) => {
  for (const mode of ["bare", "autoplay"]) {
    await page.goto(`/preview.html?card&story&${mode}`);
    const story = page.locator("ha-wrapped-story").first();
    await story.getByRole("heading").first().waitFor();
    await story.focus();
    await page.keyboard.press("ArrowRight");
    await expect(
      story.getByRole("heading", { name: "Electricity from the grid" }),
    ).toBeVisible();
    await expect(story.getByRole("slider")).toHaveCount(0);
    await expect(story.locator(".metric .value")).toBeVisible();
  }
});
