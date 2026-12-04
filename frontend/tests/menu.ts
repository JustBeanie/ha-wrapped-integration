import type { Locator, Page } from "@playwright/test";

/** Open the story's "More options" menu (if closed) and return the story. */
export async function openMenu(page: Page): Promise<Locator> {
  const story = page.locator("ha-wrapped-story").first();
  const more = story.getByRole("button", { name: "More options", exact: true });
  if ((await more.getAttribute("aria-expanded")) !== "true") await more.click();
  return story;
}
