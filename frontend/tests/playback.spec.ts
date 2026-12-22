import { test, expect, type Page } from "@playwright/test";
import { openMenu } from "./menu.js";

const heading = (page: Page, name: string) =>
  page.getByRole("heading", { name, exact: true });
const button = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });

/** Let time pass in a busy home: Home Assistant replaces `hass` on every state update. */
async function busy(page: Page, seconds: number): Promise<void> {
  for (let second = 0; second < seconds; second += 1) {
    await page.evaluate(async () => {
      const element = document.querySelector(
        "ha-wrapped-panel, ha-wrapped-card",
      );
      if (!element) throw new Error("No Wrapped element");
      Object.assign(element, { hass: { ...window.fixture.hass } });
      // Panel or card, tile and story each render in their own microtask.
      for (let turn = 0; turn < 20; turn += 1) await Promise.resolve();
    });
    await page.clock.runFor(1000);
  }
}

test("the story advances while hass is replaced every second", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/preview.html");
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await button(page, "Play story").click();
  await busy(page, 7);
  await expect(heading(page, "Electricity from the grid")).toBeVisible();
  // Answering the guess resumes playback.
  await busy(page, 7);
  await button(page, "Skip").click();
  await expect(button(page, "Pause")).toBeVisible();
  await busy(page, 7);
  await expect(heading(page, "Your biggest energy users")).toBeVisible();
  // Playback stops for the menu, and Play carries on after it.
  await openMenu(page);
  await busy(page, 7);
  await expect(heading(page, "Your biggest energy users")).toBeVisible();
  await page.keyboard.press("Escape");
  await button(page, "Play story").click();
  await busy(page, 7);
  await expect(heading(page, "Your energy, month by month")).toBeVisible();
});

test("the personality teaser ends and playback goes on in a busy home", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/preview.html");
  for (let step = 0; step < 7; step += 1) await button(page, "Next").click();
  await button(page, "Play story").click();
  await busy(page, 7);
  await expect(heading(page, "Gadget Collector")).toBeVisible();
  await busy(page, 8);
  await expect(heading(page, "Your home at a glance")).toBeVisible();
});

test("an autoplay card loops in a busy home", async ({ page }) => {
  await page.clock.install();
  await page.goto("/preview.html?card&story&autoplay");
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await page.locator("ha-wrapped-story").focus();
  for (let step = 0; step < 10; step += 1)
    await page.keyboard.press("ArrowRight");
  await expect(heading(page, "That's your Home Wrapped")).toBeVisible();
  await busy(page, 7);
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await busy(page, 6);
  await expect(heading(page, "Electricity from the grid")).toBeVisible();
});

test("an advance waiting for read aloud survives hass updates", async ({
  page,
}) => {
  await page.addInitScript(() => {
    localStorage.setItem("ha-wrapped-read-aloud", "1");
    const spoken: { onend?: () => void }[] = [];
    Object.assign(window, { spoken });
    Object.defineProperty(window, "speechSynthesis", {
      value: {
        speaking: false,
        pending: false,
        paused: false,
        speak: (utterance: { onend?: () => void }) => spoken.push(utterance),
        cancel: () => undefined,
        pause: () => undefined,
        resume: () => undefined,
      },
    });
    Object.defineProperty(window, "SpeechSynthesisUtterance", {
      value: class {
        lang = "";
      },
    });
  });
  await page.clock.install();
  await page.goto("/preview.html");
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await button(page, "Play story").click();
  await busy(page, 8);
  // Still being read.
  await expect(heading(page, "Your Home Wrapped")).toBeVisible();
  await page.evaluate(() => {
    (window as unknown as { spoken: { onend?: () => void }[] }).spoken
      .at(-1)
      ?.onend?.();
  });
  // At once: a restarted timer would take seconds longer.
  await expect(heading(page, "Electricity from the grid")).toBeVisible({
    timeout: 1500,
  });
});
