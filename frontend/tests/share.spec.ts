import { test, expect, type Page } from "@playwright/test";
import { openMenu } from "./menu.js";
import type * as Share from "../src/share.js";
import type * as Worlds from "../src/worlds.js";

const story = (page: Page) => page.locator("ha-wrapped-story").first();

async function openShare(page: Page, steps: number): Promise<void> {
  await page.goto("/preview.html");
  const next = story(page).getByRole("button", { name: "Next", exact: true });
  for (let step = 0; step < steps; step += 1) await next.click();
  await openMenu(page);
  await story(page)
    .getByRole("button", { name: "Share image", exact: true })
    .click();
  await expect(story(page).getByRole("dialog")).toBeVisible();
}

const preview = (page: Page) => story(page).getByRole("dialog").locator("img");

test("a card image hides names by default and shows them on request", async ({
  page,
}) => {
  await openShare(page, 2);
  const image = preview(page);
  await expect(image).toHaveAttribute(
    "alt",
    /Your top recorded energy consumer · 812 · kWh · Device 1/,
  );
  const alt = await image.getAttribute("alt");
  expect(alt).not.toContain("Workshop");
  expect(alt).not.toContain("Your biggest energy users");
  const size = await image.evaluate(async (element: HTMLImageElement) => {
    await element.decode();
    const canvas = document.createElement("canvas");
    canvas.width = element.naturalWidth;
    canvas.height = element.naturalHeight;
    const context = canvas.getContext("2d");
    context?.drawImage(element, 0, 0);
    // The energy card's gold world, not a blank or transparent image.
    const pixel = context?.getImageData(20, 560, 1, 1).data;
    return [element.naturalWidth, element.naturalHeight, ...(pixel ?? [])];
  });
  const [width, height, red = 0, green = 0, blue = 0, alpha = 0] = size;
  expect([width, height, alpha]).toEqual([1080, 1350, 255]);
  // Gold #ffb627, allowing for colour management in WebKit.
  for (const [actual, expected] of [
    [red, 255],
    [green, 182],
    [blue, 39],
  ] as const)
    expect(Math.abs(actual - expected)).toBeLessThanOrEqual(6);

  await story(page).getByRole("checkbox", { name: "Show names" }).check();
  await expect(image).toHaveAttribute("alt", /Your biggest energy users/);
  await expect(image).toHaveAttribute("alt", /Workshop/);
});

test("download saves a PNG named after the insight", async ({ page }) => {
  await openShare(page, 2);
  await expect(preview(page)).toHaveAttribute("alt", /Device 1/);
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    story(page).getByRole("button", { name: "Download PNG" }).click(),
  ]);
  expect(download.suggestedFilename()).toBe("ha-wrapped-top_consumer.png");
});

test("recaps saved before share copy fall back to a generic title", async ({
  page,
}) => {
  await openShare(page, 1);
  const image = preview(page);
  await expect(image).toHaveAttribute("alt", /An insight from this year/);
  expect(await image.getAttribute("alt")).not.toContain(
    "Electricity from the grid",
  );
});

test("the summary grid uses each card's hidden-name copy", async ({ page }) => {
  await openShare(page, 2);
  await expect(preview(page)).toHaveAttribute("alt", /Device 1/);
  await story(page).getByRole("checkbox", { name: "Summary grid" }).check();
  const image = preview(page);
  await expect(image).toHaveAttribute("alt", /^Your home at a glance/);
  await expect(image).toHaveAttribute(
    "alt",
    /Your top recorded energy consumer/,
  );
  expect(await image.getAttribute("alt")).not.toContain(
    "Your biggest energy users",
  );
});

test("keys stay in the dialog and Escape closes it", async ({ page }) => {
  await openShare(page, 2);
  const position = story(page).locator(".position > span");
  const before = await position.textContent();
  await page.keyboard.press("ArrowRight");
  await expect(position).toHaveText(before ?? "");
  await page.keyboard.press("Escape");
  await expect(story(page).getByRole("dialog")).toBeHidden();
  await page.keyboard.press("ArrowRight");
  await expect(position).not.toHaveText(before ?? "");
});

test("the share sheet is offered only where files can be shared", async ({
  page,
}) => {
  await openShare(page, 2);
  await expect(preview(page)).toHaveAttribute("alt", /Device 1/);
  const supported = await page.evaluate(
    () =>
      typeof navigator.canShare === "function" &&
      navigator.canShare({
        files: [new File(["x"], "x.png", { type: "image/png" })],
      }),
  );
  await expect(
    story(page).getByRole("button", { name: "Share", exact: true }),
  ).toHaveCount(supported ? 1 : 0);

  await page.addInitScript(() => {
    const shared: string[] = [];
    Object.assign(window, { shared });
    Object.defineProperty(navigator, "canShare", { value: () => true });
    Object.defineProperty(navigator, "share", {
      value: (data: { files: File[] }) => {
        shared.push(...data.files.map((file) => `${file.name}:${file.type}`));
        return Promise.resolve();
      },
    });
  });
  await openShare(page, 2);
  await expect(preview(page)).toHaveAttribute("alt", /Device 1/);
  await story(page).getByRole("button", { name: "Share", exact: true }).click();
  await expect
    .poll(() =>
      page.evaluate(() => (window as unknown as { shared: string[] }).shared),
    )
    .toEqual(["ha-wrapped-top_consumer.png:image/png"]);
});

test("a slow earlier image never replaces a newer choice", async ({ page }) => {
  // Make the first PNG encode finish last, as on a slow phone.
  await page.addInitScript(() => {
    // Called with .call(this) below, so the unbound reference is intended.
    // eslint-disable-next-line @typescript-eslint/unbound-method
    const original = HTMLCanvasElement.prototype.toBlob;
    let calls = 0;
    HTMLCanvasElement.prototype.toBlob = function (
      this: HTMLCanvasElement,
      callback: BlobCallback,
      ...rest: [string?, number?]
    ) {
      const delay = calls === 0 ? 800 : 0;
      calls += 1;
      original.call(
        this,
        (blob) =>
          setTimeout(() => {
            callback(blob);
          }, delay),
        ...rest,
      );
    };
  });
  await openShare(page, 2);
  await story(page).getByRole("checkbox", { name: "Summary grid" }).check();
  const image = preview(page);
  await expect(image).toHaveAttribute("alt", /^Your home at a glance/);
  await page.waitForTimeout(1000);
  await expect(image).toHaveAttribute("alt", /^Your home at a glance/);
});

test("the image uses the card's own colour world, like the story", async ({
  page,
}) => {
  const pixel = async (): Promise<number[]> =>
    preview(page).evaluate(async (element: HTMLImageElement) => {
      await element.decode();
      const canvas = document.createElement("canvas");
      canvas.width = element.naturalWidth;
      canvas.height = element.naturalHeight;
      const ctx = canvas.getContext("2d");
      ctx?.drawImage(element, 0, 0);
      return [...(ctx?.getImageData(20, 560, 1, 1).data ?? [])];
    });
  const surface = () =>
    story(page)
      .locator("article")
      .evaluate((element) => element.dataset.world ?? "");
  await openShare(page, 0);
  expect(await surface()).toBe("coral");
  const [red, , blue] = await pixel();
  expect(red).toBeGreaterThan(180); // Coral, not the old ink background.
  expect(blue).toBeLessThan(160);
  await page.keyboard.press("Escape");
  await story(page).getByRole("button", { name: "Next", exact: true }).click();
  await openMenu(page);
  await story(page)
    .getByRole("button", { name: "Share image", exact: true })
    .click();
  await expect(preview(page)).toHaveAttribute("alt", /About 13 kWh a day/);
  const dark = (await pixel()).slice(0, 3).reduce((sum, part) => sum + part, 0);
  expect(dark).toBeLessThan(300); // The ink world stays dark.
});

// Served by Vite inside the page; typed via the type-only imports above.
const SHARE_MODULE: string = "/src/share.ts";
const WORLDS_MODULE: string = "/src/worlds.ts";

test("grid tiles in the grid's own world stand out from the background", async ({
  page,
}) => {
  await page.goto("/preview.html?card&story");
  const contrast = await page.evaluate(
    async ({ shareModule, worldsModule }) => {
      const share = (await import(shareModule)) as typeof Share;
      const canvas = document.createElement("canvas");
      const night = {
        world: ((await import(worldsModule)) as typeof Worlds).WORLDS.night,
        headline: "Recorded state changes",
        value: "14,083,069",
        unit: "",
      };
      share.drawGrid(
        canvas,
        "At a glance",
        [night, night] as unknown as Share.ShareCopy[],
        "",
      );
      const ctx = canvas.getContext("2d");
      const at = (x: number, y: number): number => {
        const data = ctx?.getImageData(x, y, 1, 1).data;
        return data
          ? [...data.slice(0, 3)].reduce((sum, part) => sum + part, 0)
          : 0;
      };
      // Inside the first tile's corner area, and the backdrop just above the tiles.
      return { tile: at(100, 300), edge: at(89, 300), backdrop: at(100, 205) };
    },
    { shareModule: SHARE_MODULE, worldsModule: WORLDS_MODULE },
  );
  expect(contrast.tile - contrast.backdrop).toBeGreaterThan(20);
  expect(contrast.edge - contrast.backdrop).toBeGreaterThan(40);
});

test("share images use the theme font only when the browser has it", async ({
  page,
}) => {
  await page.goto("/preview.html?card&story");
  const fonts = await page.evaluate(async (shareModule) => {
    const { useThemeFont } = (await import(shareModule)) as typeof Share;
    const element = document.createElement("div");
    document.body.append(element);
    const system = useThemeFont(element);
    element.style.setProperty("--ha-font-family-body", "serif");
    const themed = useThemeFont(element);
    element.style.setProperty("--ha-font-family-body", "Not A Loaded Font 9");
    const missing = useThemeFont(element);
    return { system, themed, missing };
  }, SHARE_MODULE);
  expect(fonts.system).toMatch(/^system-ui/);
  expect(fonts.themed).toMatch(/^serif, system-ui/);
  expect(fonts.missing).toMatch(/^system-ui/);
});

test("Save to Media uploads the drawn image under this recap", async ({
  page,
}) => {
  await openShare(page, 0);
  const save = story(page).getByRole("button", { name: "Save to Media" });
  await expect(save).toBeEnabled();
  await expect(
    story(page)
      .getByRole("dialog", { name: "Share image" })
      .getByText(/Nothing is uploaded unless you save it to Media/),
  ).toBeVisible();
  await save.click();
  await expect(
    story(page).getByRole("status").filter({ hasText: "Saved to Media" }),
  ).toBeVisible();
  await expect(save).toBeDisabled(); // Once per drawing.
  const upload = (await page.evaluate(() => window.fixture.uploads))[0];
  if (!upload) throw new Error("Nothing was uploaded");
  expect(upload.type).toBe("image/png");
  expect(upload.size).toBeGreaterThan(1000);
  const query = new URL(upload.path, "http://x").searchParams;
  expect(upload.path.startsWith("/api/ha_wrapped/media?")).toBe(true);
  expect(Object.fromEntries(query)).toMatchObject({
    scope: "home",
    year: "2025",
    names: "0",
  });
  expect(query.get("title")).toBeTruthy();
  // A new drawing (names shown) can be saved again, and says so in the query.
  await story(page).getByRole("checkbox", { name: "Show names" }).check();
  await expect(save).toBeEnabled();
  await save.click();
  await expect
    .poll(() => page.evaluate(() => window.fixture.uploads.length))
    .toBe(2);
  const second = await page.evaluate(
    () => window.fixture.uploads[1]?.path ?? "",
  );
  expect(new URL(second, "http://x").searchParams.get("names")).toBe("1");
});

test("a failed save explains itself and can be retried", async ({ page }) => {
  await openShare(page, 0);
  await page.evaluate(() => {
    window.fixture.uploadStatus(413);
  });
  const save = story(page).getByRole("button", { name: "Save to Media" });
  await save.click();
  await expect(story(page).getByRole("alert")).toHaveText(
    "That file is too large to save to Media.",
  );
  await page.evaluate(() => {
    window.fixture.uploadStatus(200);
  });
  await save.click();
  await expect(
    story(page).getByRole("status").filter({ hasText: "Saved to Media" }),
  ).toBeVisible();
});

test("without authenticated uploads there is no Save to Media", async ({
  page,
}) => {
  await page.goto("/preview.html?nomedia");
  await openMenu(page);
  await story(page)
    .getByRole("button", { name: "Share image", exact: true })
    .click();
  await expect(story(page).getByRole("dialog")).toBeVisible();
  await expect(
    story(page).getByRole("button", { name: "Save to Media" }),
  ).toHaveCount(0);
  await expect(
    story(page)
      .getByRole("dialog", { name: "Share image" })
      .getByText("Made on this device. Nothing is uploaded."),
  ).toBeVisible();
});

test("zone names stay hidden even when the card carries them as data", async ({
  page,
}) => {
  await page.goto("/preview.html");
  const copy = await page.evaluate(async (module) => {
    const { shareCopy } = (await import(module)) as typeof Share;
    const zones = window.fixture.cards.find((card) => card.id === "zones");
    if (!zones) throw new Error("No zone card");
    return [shareCopy(zones, false, "en"), shareCopy(zones, true, "en")];
  }, SHARE_MODULE);
  expect(copy[0]?.rows.map((row) => row.label)).toEqual(["Place 1", "Place 2"]);
  expect(copy[1]?.rows.map((row) => row.label)).toEqual(["Home", "Workshop"]);
});

test("hidden names keep AI narration out of the intro and outro", async ({
  page,
}) => {
  await page.goto("/preview.html?ai");
  await openMenu(page);
  await story(page)
    .getByRole("button", { name: "Share image", exact: true })
    .click();
  const image = preview(page);
  await expect(image).toHaveAttribute(
    "alt",
    /A year of small moments, recorded by your home\./,
  );
  expect(await image.getAttribute("alt")).not.toContain("Here is how");
  await story(page).getByRole("checkbox", { name: "Show names" }).check();
  await expect(image).toHaveAttribute(
    "alt",
    /Here is how your home spent 2025\./,
  );
});
