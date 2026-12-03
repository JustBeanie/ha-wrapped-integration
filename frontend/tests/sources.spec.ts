import { test, expect } from "@playwright/test";

test("personal sources start empty and save only the caller's explicit selections", async ({
  page,
}) => {
  await page.goto("/preview.html?user");
  await page.getByText("My Wrapped privacy", { exact: true }).click();
  const calendar = page.getByRole("checkbox", {
    name: "Personal calendar",
    exact: true,
  });
  const todo = page.getByRole("checkbox", {
    name: "Personal tasks",
    exact: true,
  });
  const share = page.getByRole("checkbox", {
    name: "Include my manual changes",
  });
  await expect(calendar).not.toBeChecked();
  await expect(todo).not.toBeChecked();
  await expect(share).not.toBeChecked();
  await calendar.check();
  await expect(
    page.getByText("Your sources were saved.", { exact: false }),
  ).toBeVisible();
  await todo.check();
  await expect(todo).toBeEnabled();
  await share.check();
  await expect(share).toBeEnabled();
  expect(
    await page.evaluate(() =>
      window.fixture.calls.filter(
        (message) => message.type === "ha_wrapped/sources/set",
      ),
    ),
  ).toEqual([
    {
      type: "ha_wrapped/sources/set",
      calendars: ["calendar.mine"],
      todos: [],
      share_manual_actions: false,
    },
    {
      type: "ha_wrapped/sources/set",
      calendars: ["calendar.mine"],
      todos: ["todo.mine"],
      share_manual_actions: false,
    },
    {
      type: "ha_wrapped/sources/set",
      calendars: ["calendar.mine"],
      todos: ["todo.mine"],
      share_manual_actions: true,
    },
  ]);
  await calendar.uncheck();
  await expect(calendar).toBeEnabled();
  await expect(calendar).not.toBeChecked();
});

test("failed source saves roll back and can be retried", async ({ page }) => {
  await page.goto("/preview.html?user");
  await page.getByText("My Wrapped privacy", { exact: true }).click();
  const checkbox = page.getByRole("checkbox", {
    name: "Personal calendar",
    exact: true,
  });
  await expect(checkbox).toBeVisible();
  await page.evaluate(() => {
    window.fixture.sourcesFail(true);
    window.fixture.sourcesDelay(250);
  });
  await checkbox.check();
  await expect(checkbox).toBeDisabled();
  await expect(page.getByRole("alert")).toContainText("could not be saved");
  await expect(checkbox).not.toBeChecked();
  await page.evaluate(() => {
    window.fixture.sourcesFail(false);
  });
  await page
    .getByRole("button", { name: "Retry saving sources", exact: true })
    .click();
  await expect(checkbox).toBeChecked();
  await expect(checkbox).toBeEnabled();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("source loading failure and empty inventories have useful recovery", async ({
  page,
}) => {
  await page.goto("/preview.html?user&no-sources");
  await page.getByText("My Wrapped privacy", { exact: true }).click();
  await expect(
    page.getByText("No readable calendars are available.", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("No readable to-do lists are available.", { exact: true }),
  ).toBeVisible();
  await page.evaluate(async () => {
    window.fixture.sourcesFail(true);
    await window.fixture.privacy(true);
    await window.fixture.privacy(false);
  });
  await expect(
    page.getByRole("button", { name: "Retry loading sources", exact: true }),
  ).toBeVisible();
  await page.evaluate(() => {
    window.fixture.sourcesFail(false);
  });
  await page
    .getByRole("button", { name: "Retry loading sources", exact: true })
    .click();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(
    page.getByRole("checkbox", { name: "Include my manual changes" }),
  ).toBeVisible();
});

test("opt-out hides sources and account changes reject an old source response", async ({
  page,
}) => {
  await page.goto("/preview.html?user");
  await page.getByText("My Wrapped privacy", { exact: true }).click();
  const calendar = page.getByRole("checkbox", {
    name: "Personal calendar",
    exact: true,
  });
  await expect(calendar).toBeVisible();
  await page.evaluate(() => {
    window.fixture.sourcesDelay(300);
  });
  await calendar.check();
  await page.evaluate(() => {
    const panel = document.querySelector("ha-wrapped-panel") as HTMLElement & {
      hass: typeof window.fixture.hass;
    };
    panel.hass = {
      ...window.fixture.hass,
      user: { ...window.fixture.hass.user, id: "second" },
    };
    window.fixture.hass.user = panel.hass.user;
  });
  // Changing accounts rebuilds the panel with its privacy disclosure closed.
  await page.getByText("My Wrapped privacy", { exact: true }).click();
  await expect(calendar).not.toBeChecked();
  await expect(calendar).toBeEnabled();
  await page.getByRole("checkbox", { name: "Don’t generate mine" }).check();
  await expect(
    page.getByText("Your personal sources are off", { exact: false }),
  ).toBeVisible();
  await expect(calendar).toHaveCount(0);
});

test("clock time renders in the player and summary without a numeric minutes label", async ({
  page,
}) => {
  await page.goto("/preview.html?user&personal");
  await expect(
    page.getByRole("heading", { name: "My Wrapped", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(page.locator(".metric")).toContainText("07:30");
  await expect(page.locator(".metric")).not.toContainText("450");
  await expect(page.locator(".detail")).toContainText("Home time · UTC");
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(page.locator(".summary-item")).toContainText("07:30");
  await expect(page.locator(".summary-item")).toContainText("Home time · UTC");
});

test("personal dashboard teaser uses the formatted clock value", async ({
  page,
}) => {
  await page.goto("/preview.html?card&user&personal");
  await expect(page.locator(".top")).toContainText("07:30");
  await expect(page.locator(".top")).not.toContainText(
    "minutes after midnight",
  );
  await expect(page.locator(".teaser")).toContainText("Home time · UTC");
});
