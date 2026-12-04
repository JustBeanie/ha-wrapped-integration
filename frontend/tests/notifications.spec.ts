import { test, expect } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";

test("ready notifications are off by default and save only this account's devices", async ({
  page,
}, testInfo) => {
  await page.goto(
    `/preview.html?user${testInfo.project.name === "iphone" ? "&dark" : ""}`,
  );
  await page.getByText("My Wrapped privacy", { exact: true }).click();
  const device = page.getByRole("checkbox", {
    name: "Fixture phone",
    exact: true,
  });
  await expect(device).not.toBeChecked();
  await device.focus();
  await page.keyboard.press("Space");
  await expect(device).toBeChecked();
  await expect(
    page.getByText("Ready notifications are on for your selected devices.", {
      exact: true,
    }),
  ).toBeVisible();
  await expect(device).toBeFocused();
  expect(
    await page.evaluate(() =>
      window.fixture.calls.filter(
        (message) => message.type === "ha_wrapped/notifications/set",
      ),
    ),
  ).toEqual([
    { type: "ha_wrapped/notifications/set", targets: ["phone-owner"] },
  ]);
  const overflow = await page
    .locator("ha-wrapped-notifications")
    .evaluate((element) => ({
      host: element.getBoundingClientRect().right,
      viewport: window.innerWidth,
      wider: [
        ...(element.shadowRoot?.querySelectorAll("p,label,fieldset") ?? []),
      ].some(
        (node) => node.scrollWidth > (node as HTMLElement).clientWidth + 1,
      ),
    }));
  expect(overflow.host).toBeLessThanOrEqual(overflow.viewport);
  expect(overflow.wider).toBe(false);
  const captureRoot = process.env.WRAPPED_CAPTURE_DIR;
  if (captureRoot) {
    const directory = path.resolve(captureRoot);
    await mkdir(directory, { recursive: true });
    const viewport = testInfo.project.name;
    await page.evaluate(() => {
      window.scrollTo(0, 0);
    });
    await page.screenshot({
      path: path.join(directory, `${viewport}.png`),
      fullPage: true,
      scale: "css",
    });
    const component = page.locator("ha-wrapped-notifications");
    await component.screenshot({
      path: path.join(directory, `${viewport}-controls.png`),
      scale: "css",
    });
    const markup = await component.evaluate((element) => {
      const root = element.shadowRoot;
      const styles = [...(root?.adoptedStyleSheets ?? [])]
        .flatMap((sheet) => [...sheet.cssRules].map((rule) => rule.cssText))
        .join("\n");
      return `<!doctype html><html lang="${document.documentElement.lang}"><head><style>${styles}</style></head><body>${root?.innerHTML ?? ""}</body></html>`;
    });
    await writeFile(path.join(directory, `${viewport}.html`), markup);
  }
  await device.uncheck();
  await expect(
    page.getByText("Ready notifications are off.", { exact: true }),
  ).toBeVisible();
});

test("failed notification saves roll back and retry the same selection", async ({
  page,
}) => {
  await page.goto("/preview.html?user");
  await page.getByText("My Wrapped privacy", { exact: true }).click();
  const device = page.getByRole("checkbox", {
    name: "Fixture phone",
    exact: true,
  });
  await expect(device).toBeVisible();
  await page.evaluate(() => {
    window.fixture.notificationsFail(true);
    window.fixture.notificationsDelay(200);
  });
  await device.check();
  await expect(device).toBeDisabled();
  await expect(page.getByRole("alert")).toContainText("could not be saved");
  await expect(device).not.toBeChecked();
  await page.evaluate(() => {
    window.fixture.notificationsFail(false);
  });
  await page
    .getByRole("button", { name: "Retry saving notifications", exact: true })
    .click();
  await expect(device).toBeChecked();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("empty notification targets and failed loading have useful recovery", async ({
  page,
}) => {
  await page.goto("/preview.html?user&no-notifications");
  await page.getByText("My Wrapped privacy", { exact: true }).click();
  await expect(
    page.getByText("No registered Companion app devices are available", {
      exact: false,
    }),
  ).toBeVisible();
  await page.evaluate(async () => {
    window.fixture.notificationsFail(true);
    await window.fixture.privacy(true);
    await window.fixture.privacy(false);
  });
  await expect(
    page.getByRole("button", {
      name: "Retry loading notifications",
      exact: true,
    }),
  ).toBeVisible();
  await page.evaluate(() => {
    window.fixture.notificationsFail(false);
  });
  await page
    .getByRole("button", { name: "Retry loading notifications", exact: true })
    .click();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("account changes reject stale notification responses and opt-out removes controls", async ({
  page,
}) => {
  await page.goto("/preview.html?user");
  await page.getByText("My Wrapped privacy", { exact: true }).click();
  const device = page.getByRole("checkbox", {
    name: "Fixture phone",
    exact: true,
  });
  await expect(device).toBeVisible();
  await page.evaluate(() => {
    window.fixture.notificationsDelay(300);
  });
  await device.check();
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
  await page.getByText("My Wrapped privacy", { exact: true }).click();
  await expect(device).not.toBeChecked();
  await expect(device).toBeEnabled();
  await page.getByRole("checkbox", { name: "Don’t generate mine" }).check();
  await expect(
    page.getByText("Notifications are off while your data is excluded", {
      exact: false,
    }),
  ).toBeVisible();
  await expect(device).toHaveCount(0);
});

test("notification links keep a month or exact custom period and cannot choose another owner", async ({
  page,
}) => {
  await page.goto(
    "/preview.html?user&scope=user&year=2024&month=6&user_id=another-owner",
  );
  await expect(
    page.getByRole("combobox", { name: "Period", exact: true }),
  ).toHaveValue("month");
  await expect(page.getByLabel("Year", { exact: true })).toHaveValue("2024");
  await expect(
    page.getByRole("combobox", { name: "Month", exact: true }),
  ).toHaveValue("6");
  await expect
    .poll(() =>
      page.evaluate(() =>
        window.fixture.calls
          .filter((message) => message.type === "ha_wrapped/recap/get")
          .at(-1),
      ),
    )
    .toEqual({
      type: "ha_wrapped/recap/get",
      scope: "user",
      year: 2024,
      month: 6,
    });
  await page.goto(
    "/preview.html?user&scope=user&year=2025&start=2025-02-03&end=2025-03-04",
  );
  await expect(
    page.getByRole("combobox", { name: "Period", exact: true }),
  ).toHaveValue("custom");
  await expect
    .poll(() =>
      page.evaluate(() =>
        window.fixture.calls
          .filter((message) => message.type === "ha_wrapped/recap/get")
          .at(-1),
      ),
    )
    .toEqual({
      type: "ha_wrapped/recap/get",
      scope: "user",
      year: 2025,
      start: "2025-02-03",
      end: "2025-03-04",
    });
});

test("malformed links fall back safely and unauthorized Home links show the caller's recap", async ({
  page,
}) => {
  await page.goto("/preview.html?user&scope=home&year=2024");
  await expect
    .poll(() =>
      page.evaluate(() =>
        window.fixture.calls
          .filter((message) => message.type === "ha_wrapped/recap/get")
          .at(-1),
      ),
    )
    .toEqual({ type: "ha_wrapped/recap/get", scope: "user", year: 2024 });
  await page.goto(
    "/preview.html?user&scope=user&year=2025&start=2025-02-30&end=2025-03-04",
  );
  await expect(
    page.getByRole("combobox", { name: "Period", exact: true }),
  ).toHaveValue("year");
  await expect
    .poll(() =>
      page.evaluate(() =>
        window.fixture.calls
          .filter((message) => message.type === "ha_wrapped/recap/get")
          .at(-1),
      ),
    )
    .toEqual({ type: "ha_wrapped/recap/get", scope: "user", year: 2025 });
});
