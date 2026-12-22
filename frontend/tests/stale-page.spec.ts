import { test, expect } from "@playwright/test";
import { openMenu } from "./menu.js";

for (const [name, chunk] of [
  ["Share image", "share-dialog"],
  ["Export video", "video-dialog"],
] as const)
  test(`${name} asks for a reload when its code is gone`, async ({ page }) => {
    await page.route(`**/src/${chunk}.ts*`, (route) =>
      route.fulfill({ status: 404 }),
    );
    await page.goto("/preview.html");
    const story = await openMenu(page);
    const open = story.getByRole("button", { name, exact: true });
    test.skip(!(await open.count()), "This browser can't record a canvas.");
    await open.click();
    await expect(story.getByRole("alert")).toHaveText(
      "This couldn’t be opened. Reload the page and try again.",
    );
    await expect(story.getByRole("dialog")).toHaveCount(0);
    // The story itself carries on.
    await story.getByRole("button", { name: "Next", exact: true }).click();
    await expect(
      story.getByRole("heading", { name: "Electricity from the grid" }),
    ).toBeVisible();
  });
