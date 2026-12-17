import { test, expect, type Page } from "@playwright/test";
import { openMenu } from "./menu.js";

const story = (page: Page) => page.locator("ha-wrapped-story").first();
const toggle = (page: Page) =>
  story(page).getByRole("checkbox", { name: "Read aloud", exact: true });

type Call = [string, string?, string?];
const calls = (page: Page) =>
  page.evaluate(() => (window as unknown as { __speech: Call[] }).__speech);

/** Record what the story asks the browser's speech engine to do. */
const stubSpeech = async (page: Page) => {
  await page.addInitScript(() => {
    const log: [string, string?, string?][] = [];
    (window as unknown as { __speech: typeof log }).__speech = log;
    let speaking = false,
      paused = false;
    class Utterance {
      lang = "";
      onend: (() => void) | null = null;
      onerror: (() => void) | null = null;
      constructor(public text: string) {}
    }
    const synth = {
      get speaking() {
        return speaking;
      },
      get pending() {
        return false;
      },
      get paused() {
        return paused;
      },
      speak(u: Utterance) {
        speaking = true;
        log.push(["speak", u.text, u.lang]);
      },
      cancel() {
        speaking = false;
        paused = false;
        log.push(["cancel"]);
      },
      pause() {
        paused = true;
        log.push(["pause"]);
      },
      resume() {
        paused = false;
        log.push(["resume"]);
      },
    };
    Object.defineProperty(window, "speechSynthesis", { value: synth });
    Object.defineProperty(window, "SpeechSynthesisUtterance", {
      value: Utterance,
    });
  });
};

const spoken = async (page: Page) =>
  (await calls(page)).filter((call) => call[0] === "speak");

test("read aloud is off by default and speaks the current card when on", async ({
  page,
}) => {
  await stubSpeech(page);
  await page.goto("/preview.html");
  const headline = await story(page).locator("article > h2").textContent();
  await openMenu(page);
  await expect(toggle(page)).not.toBeChecked();
  expect(await spoken(page)).toHaveLength(0);

  await toggle(page).check();
  await expect.poll(async () => (await spoken(page)).length).toBe(1);
  const [first] = await spoken(page);
  const [, text, lang] = first ?? [];
  expect(text).toContain(headline?.trim());
  expect(lang).toBeTruthy();
  // The choice is remembered.
  await page.reload();
  await openMenu(page);
  await expect(toggle(page)).toBeChecked();
});

test("next cancels the card being read and speaks the new one", async ({
  page,
}) => {
  await stubSpeech(page);
  await page.goto("/preview.html");
  await openMenu(page);
  await toggle(page).check();
  await expect.poll(async () => (await spoken(page)).length).toBe(1);
  await story(page).getByRole("button", { name: "Next", exact: true }).click();
  const headline = await story(page).locator("article > h2").textContent();
  await expect.poll(async () => (await spoken(page)).length).toBe(2);
  const log = (await calls(page)).map((call) => call[0]);
  const second = log.lastIndexOf("speak");
  expect(log.slice(log.indexOf("speak"), second)).toContain("cancel");
  expect((await spoken(page))[1]?.[1]).toContain(headline?.trim());
});

test("pause pauses the narration and play resumes it", async ({ page }) => {
  await stubSpeech(page);
  await page.goto("/preview.html");
  await openMenu(page);
  await toggle(page).check();
  await expect.poll(async () => (await spoken(page)).length).toBe(1);
  // Playback holds while the menu is open.
  await story(page)
    .getByRole("button", { name: "More options", exact: true })
    .click();
  await story(page)
    .getByRole("button", { name: "Play story", exact: true })
    .click();
  await story(page).getByRole("button", { name: "Pause", exact: true }).click();
  await expect
    .poll(async () => (await calls(page)).map((call) => call[0]))
    .toContain("pause");
  // Paused narration means paused playback: no new card is read.
  expect(await spoken(page)).toHaveLength(1);
  await story(page)
    .getByRole("button", { name: "Play story", exact: true })
    .click();
  await expect
    .poll(async () => (await calls(page)).map((call) => call[0]))
    .toContain("resume");
});

test("read aloud is not offered without a speech engine", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, "speechSynthesis", { value: undefined });
  });
  await page.goto("/preview.html");
  await openMenu(page);
  await expect(
    story(page).getByRole("checkbox", { name: "Reduced motion" }),
  ).toBeVisible();
  await expect(toggle(page)).toHaveCount(0);
});
