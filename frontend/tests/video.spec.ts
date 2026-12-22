import { test, expect, type Page } from "@playwright/test";
import { openMenu } from "./menu.js";
import type * as VideoDialog from "../src/video-dialog.js";
import type * as Video from "../src/video.js";

// Served by Vite inside the page; typed via the type-only imports above.
const DIALOG_MODULE: string = "/src/video-dialog.ts";
const VIDEO_MODULE: string = "/src/video.ts";
const SECONDS = 0.25;

const story = (page: Page) => page.locator("ha-wrapped-story").first();

async function canRecord(page: Page): Promise<boolean> {
  return page.evaluate(
    async (module) =>
      ((await import(module)) as typeof Video).videoType() !== undefined,
    VIDEO_MODULE,
  );
}

async function openVideo(page: Page, url = "/preview.html"): Promise<void> {
  await page.goto(url);
  await page.evaluate(
    async ({ module, seconds }) => {
      (
        (await import(module)) as typeof VideoDialog
      ).WrappedVideo.secondsPerCard = seconds;
    },
    { module: DIALOG_MODULE, seconds: SECONDS },
  );
  await openMenu(page);
  await story(page)
    .getByRole("button", { name: "Export video", exact: true })
    .click();
  await expect(
    story(page).getByRole("dialog", { name: "Export video" }),
  ).toBeVisible();
}

/** Chromium's recordings carry no duration until the player seeks past the end. */
async function duration(page: Page): Promise<number> {
  return story(page)
    .locator("video")
    .evaluate(async (element: HTMLVideoElement) => {
      const probe = document.createElement("video");
      probe.muted = true;
      probe.preload = "auto";
      probe.src = element.src;
      await new Promise((resolve) => {
        probe.onloadedmetadata = resolve;
      });
      if (!Number.isFinite(probe.duration)) {
        // Intermediate durationchange events report partial lengths; the seek's end is final.
        await new Promise((resolve) => {
          probe.onseeked = resolve;
          probe.currentTime = 1e6;
        });
      }
      return probe.duration;
    });
}

test("the whole story records as a vertical video with names hidden", async ({
  page,
}) => {
  await page.goto("/preview.html");
  test.skip(!(await canRecord(page)), "This browser can't record a canvas.");
  await openVideo(page);
  const cards = await page.evaluate(
    () =>
      window.fixture.cards.filter((card) => card.visual !== "summary_grid")
        .length,
  );
  await story(page).getByRole("button", { name: "Record video" }).click();
  await expect(story(page).getByRole("progressbar")).toBeVisible();
  const video = story(page).locator("video");
  await expect(video).toBeVisible({ timeout: 30_000 });
  const size = await video.evaluate((element: HTMLVideoElement) => {
    const probe = document.createElement("video");
    probe.src = element.src;
    return new Promise<number[]>((resolve) => {
      probe.onloadedmetadata = () => {
        resolve([probe.videoWidth, probe.videoHeight]);
      };
    });
  });
  expect(size).toEqual([1080, 1920]);
  // Real time, so a busy runner adds start/stop latency; the bounds catch a skipped or
  // doubled timeline, not jitter.
  const seconds = await duration(page);
  expect(seconds).toBeGreaterThan(cards * SECONDS * 0.6);
  expect(seconds).toBeLessThan(cards * SECONDS * 2 + 2);
  const alt = (await video.getAttribute("aria-label")) ?? "";
  expect(alt).toContain("Your top recorded energy consumer");
  expect(alt).not.toContain("Workshop");
  await expect(
    story(page).getByRole("button", { name: "Download video" }),
  ).toBeVisible();

  // Save to Media takes the video too.
  await story(page).getByRole("button", { name: "Save to Media" }).click();
  await expect(
    story(page).getByRole("status").filter({ hasText: "Saved to Media" }),
  ).toBeVisible();
  const upload = (await page.evaluate(() => window.fixture.uploads))[0];
  expect(upload?.type).toMatch(/^video\/(webm|mp4)$/);
  expect(upload?.path).toContain("title=Story+video");
});

test("show names records them, and changing it asks for a new recording", async ({
  page,
}) => {
  await page.goto("/preview.html");
  test.skip(!(await canRecord(page)), "This browser can't record a canvas.");
  await openVideo(page);
  await story(page).getByRole("checkbox", { name: "Show names" }).check();
  await story(page).getByRole("button", { name: "Record video" }).click();
  const video = story(page).locator("video");
  await expect(video).toBeVisible({ timeout: 30_000 });
  expect(await video.getAttribute("aria-label")).toContain("Workshop");
  await story(page).getByRole("checkbox", { name: "Show names" }).uncheck();
  await expect(video).toHaveCount(0);
  await expect(
    story(page).getByRole("button", { name: "Record video" }),
  ).toBeEnabled();
});

test("hidden names keep AI narration out of the video", async ({ page }) => {
  await page.goto("/preview.html");
  test.skip(!(await canRecord(page)), "This browser can't record a canvas.");
  await openVideo(page, "/preview.html?ai");
  await story(page).getByRole("button", { name: "Record video" }).click();
  const video = story(page).locator("video");
  await expect(video).toBeVisible({ timeout: 30_000 });
  const alt = await video.getAttribute("aria-label");
  expect(alt).toContain("A year of small moments, recorded by your home.");
  expect(alt).not.toContain("Here is how");
});

test("cancelling stops the recording", async ({ page }) => {
  await page.goto("/preview.html");
  test.skip(!(await canRecord(page)), "This browser can't record a canvas.");
  await openVideo(page);
  await story(page).getByRole("button", { name: "Record video" }).click();
  await expect(story(page).getByRole("progressbar")).toBeVisible();
  await story(page).getByRole("button", { name: "Cancel" }).click();
  await expect(story(page).getByRole("dialog")).toBeHidden();
  await page.waitForTimeout(500);
  expect(await page.evaluate(() => window.fixture.uploads.length)).toBe(0);
});

test("count-up keeps the language's separators and decimals", async ({
  page,
}) => {
  await page.goto("/preview.html");
  const values = await page.evaluate(async (module) => {
    const { countUp } = (await import(module)) as typeof Video;
    return [
      countUp("2,154", 0.5, "en"),
      countUp("2.154,5", 0.5, "de"),
      countUp("61.5", 0.5, "en"),
      countUp("2,154", 1, "en"),
      countUp("Saturday", 0.5, "en"),
      countUp("1,234 kWh", 0, "en"),
    ];
  }, VIDEO_MODULE);
  expect(values).toEqual([
    "1,077",
    "1.077,3",
    "30.8",
    "2,154",
    "Saturday",
    "0 kWh",
  ]);
});

test("there is no video option where recording isn't possible", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, "MediaRecorder", { value: undefined });
  });
  await page.goto("/preview.html");
  await openMenu(page);
  await expect(
    story(page).getByRole("button", { name: "Share image", exact: true }),
  ).toBeVisible();
  await expect(
    story(page).getByRole("button", { name: "Export video" }),
  ).toHaveCount(0);
});

test("Safari and iOS web views record MP4, other browsers WebM", async ({
  page,
}) => {
  await page.goto("/preview.html");
  const picked = await page.evaluate(async (module) => {
    const { videoType } = (await import(module)) as typeof Video;
    // Playwright's WebKit builds may not offer it.
    Object.defineProperty(HTMLCanvasElement.prototype, "captureStream", {
      value: () => new MediaStream(),
    });
    const pick = (vendor: string, types: string[]): string | undefined => {
      Object.defineProperty(navigator, "vendor", {
        configurable: true,
        value: vendor,
      });
      Object.defineProperty(window, "MediaRecorder", {
        configurable: true,
        value: {
          isTypeSupported: (type: string) =>
            types.includes(type.replace(/;.*$/, "")),
        },
      });
      return videoType();
    };
    const both = ["video/webm", "video/mp4"];
    return [
      pick("Apple Computer, Inc.", both),
      pick("Apple Computer, Inc.", ["video/webm"]),
      pick("Google Inc.", both),
      pick("", both),
      pick("", ["video/mp4"]),
    ];
  }, VIDEO_MODULE);
  expect(picked).toEqual([
    "video/mp4;codecs=avc1",
    "video/webm;codecs=vp9",
    "video/webm;codecs=vp9",
    "video/webm;codecs=vp9",
    "video/mp4;codecs=avc1",
  ]);
});
