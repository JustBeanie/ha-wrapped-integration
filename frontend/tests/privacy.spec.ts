import { test, expect } from "@playwright/test";

test("own opt-out disables personal recaps and preserves the chosen period", async ({
  page,
}) => {
  await page.goto("/preview.html?user");
  await page
    .getByRole("combobox", { name: "Period", exact: true })
    .selectOption("month");
  await page.getByLabel("Year", { exact: true }).fill("2024");
  await page.getByLabel("Year", { exact: true }).blur();
  await page
    .getByRole("combobox", { name: "Month", exact: true })
    .selectOption("6");
  await page.getByText("My Wrapped privacy", { exact: true }).click();
  await page.evaluate(() => {
    window.fixture.privacyDelay(250);
  });
  const checkbox = page.getByRole("checkbox", { name: "Don’t generate mine" });
  await checkbox.check();
  await expect(checkbox).toBeDisabled();
  await expect(
    page.getByText("Your preference was saved.", { exact: true }),
  ).toBeVisible();
  await expect(checkbox).toBeChecked();
  await expect(
    page.getByRole("button", { name: "Generate recap", exact: true }),
  ).toHaveCount(0);
  await expect(page.getByLabel("Year", { exact: true })).toHaveValue("2024");
  await expect(
    page.getByRole("combobox", { name: "Month", exact: true }),
  ).toHaveValue("6");
  expect(
    await page.evaluate(() =>
      window.fixture.calls.filter(
        (message) => message.type === "ha_wrapped/privacy/set",
      ),
    ),
  ).toEqual([{ type: "ha_wrapped/privacy/set", opted_out: true }]);
  await checkbox.uncheck();
  await expect(checkbox).not.toBeChecked();
  await expect(
    page.getByRole("button", { name: "Generate recap", exact: true }),
  ).toBeVisible();
});

test("failed preference changes restore the checkbox and support retry", async ({
  page,
}) => {
  await page.goto("/preview.html?user");
  await page.getByText("My Wrapped privacy", { exact: true }).click();
  await page.evaluate(() => {
    window.fixture.privacyFail(true);
  });
  const checkbox = page.getByRole("checkbox", { name: "Don’t generate mine" });
  await checkbox.click();
  await expect(page.getByRole("alert")).toContainText("could not be saved");
  await expect(checkbox).not.toBeChecked();
  await page.evaluate(() => {
    window.fixture.privacyFail(false);
  });
  await page
    .getByRole("button", {
      name: "Retry saving privacy preference",
      exact: true,
    })
    .click();
  await expect(checkbox).toBeChecked();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("a hidden dashboard card observes consent being restored", async ({
  page,
}) => {
  await page.goto("/preview.html?card&user");
  const title = page.getByRole("heading", { name: "My Wrapped", exact: true });
  await expect(title).toBeVisible();
  await page.evaluate(async () => {
    await window.fixture.privacy(true);
  });
  await expect(title).toHaveCount(0);
  await page.evaluate(async () => {
    await window.fixture.privacy(false);
  });
  await expect(title).toBeVisible();
});

test("privacy invalidation removes cached facts and rejects an older response", async ({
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
  await page.waitForFunction(() =>
    window.fixture.calls.some(
      (message) =>
        message.type === "ha_wrapped/recap/get" && message.year === 2024,
    ),
  );
  await page.evaluate(async () => {
    await window.fixture.privacy(true);
  });
  await expect(
    page.getByRole("button", { name: "Generate recap", exact: true }),
  ).toBeVisible();
  await expect(page.locator("ha-wrapped-story")).toHaveCount(0);
});
