import { test, expect, type Page } from "@playwright/test";
import type { WrappedTile } from "../src/tile.js";
import type { WrappedPanel } from "../src/panel.js";

const open = async (page: Page, url = "/preview.html"): Promise<void> => {
  await page.clock.install({ time: new Date("2026-12-03T12:00:00Z") });
  await page.clock.pauseAt(new Date("2026-12-03T12:00:01Z"));
  await page.goto(url);
  await expect(
    page.getByRole("button", { name: "Regenerate recap", exact: true }),
  ).toBeVisible();
  await page.evaluate(() => {
    window.fixture.generationDelay(180_000);
    window.fixture.stopDelay(1000);
    window.fixture.stopDrainDelay(60_000);
  });
};
const generate = async (page: Page): Promise<void> => {
  await page
    .getByRole("button", { name: "Regenerate recap", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Stop generation", exact: true }),
  ).toBeEnabled();
};

for (const [surface, url, headline] of [
  ["panel", "/preview.html", "Your Home Wrapped"],
  ["inline card", "/preview.html?card&story", "Your Home Wrapped"],
  ["personal panel", "/preview.html?user&personal", "My Wrapped"],
] as const) {
  test(`${surface} stops a job and preserves its saved story until work drains`, async ({
    page,
  }) => {
    await open(page, url);
    await generate(page);
    const id = await page.evaluate(() => window.fixture.lastJob()?.job_id);
    const stop = page.getByRole("button", {
      name: "Stop generation",
      exact: true,
    });
    await stop.focus();
    await page.keyboard.press("Enter");
    await expect(stop).toBeDisabled();
    await expect(
      page.getByText("Saving stop request…", { exact: true }),
    ).toBeVisible();
    await page.clock.fastForward(1000);
    await expect(
      page.getByText(
        "Stopping generation. Waiting for current work to finish.",
      ),
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Regenerate recap", exact: true }),
    ).toBeDisabled();
    await expect(
      page.getByRole("heading", { name: headline, exact: true }),
    ).toBeVisible();
    await page.clock.fastForward(60_000);
    await expect(
      page.getByText("Generation stopped.", { exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Regenerate recap", exact: true }),
    ).toBeEnabled();
    const calls = await page.evaluate(() =>
      window.fixture.calls.filter((call) => call.type === "ha_wrapped/cancel"),
    );
    expect(calls).toEqual([
      {
        type: "ha_wrapped/cancel",
        job_id: id,
        scope: surface === "personal panel" ? "user" : "home",
        year: 2025,
        ...(surface === "personal panel" ? { user_id: "owner" } : {}),
      },
    ]);
  });
}

test("failed durable stop can be retried after the worker has already stopped", async ({
  page,
}) => {
  await open(page);
  await page.evaluate(() => {
    window.fixture.stopFail(true);
    window.fixture.stopDrainDelay(0);
  });
  await generate(page);
  await page
    .getByRole("button", { name: "Stop generation", exact: true })
    .click();
  await page.clock.fastForward(1000);
  await expect(
    page.getByText("Generation stopped.", { exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("alert")).toContainText(
    "stop request could not be saved",
  );
  const retry = page.getByRole("button", {
    name: "Retry saving stop",
    exact: true,
  });
  await expect(retry).toBeEnabled();
  await page.evaluate(() => {
    window.fixture.stopFail(false);
    window.fixture.stopDelay(0);
  });
  await retry.click();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(retry).toHaveCount(0);
  const attempts = await page.evaluate(() =>
    window.fixture.calls.filter((call) => call.type === "ha_wrapped/cancel"),
  );
  expect(attempts).toHaveLength(2);
  expect(attempts[0]).toEqual(attempts[1]);
});

test("final publication disables stopping and successful publication refreshes the story", async ({
  page,
}) => {
  await open(page);
  await generate(page);
  await page.evaluate(() => {
    window.fixture.publishJob({ can_cancel: false, progress: 0.99 });
  });
  await expect(
    page.getByText("Finishing and saving the recap. Stopping is unavailable."),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Stop generation", exact: true }),
  ).toHaveCount(0);
  await page.evaluate(() => {
    window.fixture.publishJob({
      state: "ready",
      progress: 1,
      finished: new Date().toISOString(),
    });
  });
  await expect(page.getByText("Recap ready.", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Regenerate recap", exact: true }),
  ).toBeEnabled();
  expect(
    await page.evaluate(() =>
      window.fixture.calls.filter((call) => call.type === "ha_wrapped/cancel"),
    ),
  ).toHaveLength(0);
});

test("late stop acknowledgement cannot disable a replacement attempt", async ({
  page,
}) => {
  await open(page);
  await page.evaluate(() => {
    window.fixture.stopDrainDelay(0);
    window.fixture.stopDelay(5000);
  });
  await generate(page);
  await page
    .getByRole("button", { name: "Stop generation", exact: true })
    .click();
  await page.clock.fastForward(1);
  await page.evaluate(() => {
    window.fixture.publishJob({
      job_id: "replacement",
      state: "generating",
      can_cancel: true,
      cancel_requested: false,
      finished: null,
      progress: 0.2,
    });
  });
  await expect(
    page.getByRole("button", { name: "Stop generation", exact: true }),
  ).toBeEnabled();
  await page.clock.fastForward(5000);
  await expect(
    page.getByRole("button", { name: "Stop generation", exact: true }),
  ).toBeEnabled();
  await expect(
    page.getByText("Stopping generation. Waiting for current work to finish."),
  ).toHaveCount(0);
  await page
    .getByRole("button", { name: "Stop generation", exact: true })
    .click();
  const last = await page.evaluate(() =>
    window.fixture.calls
      .filter((call) => call.type === "ha_wrapped/cancel")
      .at(-1),
  );
  expect(last?.job_id).toBe("replacement");
});

test("a rejected stale stop refreshes the current attempt without stopping it", async ({
  page,
}) => {
  await open(page);
  await page.evaluate(() => {
    window.fixture.stopDelay(0);
  });
  await generate(page);
  await page.evaluate(() => {
    window.fixture.publishJob({ job_id: "replacement", progress: 0.25 }, false);
  });
  await page
    .getByRole("button", { name: "Stop generation", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Stop generation", exact: true }),
  ).toBeEnabled();
  expect(await page.evaluate(() => window.fixture.lastJob()?.job_id)).toBe(
    "replacement",
  );
  expect(
    await page.evaluate(() => window.fixture.lastJob()?.cancel_requested),
  ).toBe(false);
  expect(
    await page.evaluate(() =>
      window.fixture.calls.filter((call) => call.type === "ha_wrapped/cancel"),
    ),
  ).toHaveLength(1);
});

test("a declined stop refreshes the final publication phase", async ({
  page,
}) => {
  await open(page);
  await page.evaluate(() => {
    window.fixture.stopDelay(0);
  });
  await generate(page);
  await page.evaluate(() => {
    window.fixture.publishJob({ can_cancel: false, progress: 0.99 }, false);
  });
  await page
    .getByRole("button", { name: "Stop generation", exact: true })
    .click();
  await expect(
    page.getByText("Finishing and saving the recap. Stopping is unavailable."),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Stop generation", exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("button", {
      name: "Refresh generation status",
      exact: true,
    }),
  ).toHaveCount(0);
  expect(
    await page.evaluate(() => window.fixture.lastJob()?.cancel_requested),
  ).toBe(false);
});

test("a delayed generation response cannot restore generating after a ready push", async ({
  page,
}) => {
  await open(page);
  await page.evaluate(() => {
    window.fixture.generationDelay(100);
    window.fixture.generationResponseDelay(1000);
  });
  await generate(page);
  await page.clock.fastForward(2000);
  await expect(page.getByText("Recap ready.", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Stop generation", exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Regenerate recap", exact: true }),
  ).toBeEnabled();
});

test("a newly mounted story hydrates an existing resumed job", async ({
  page,
}) => {
  await open(page);
  await generate(page);
  await page.evaluate(() => {
    window.fixture.publishJob({ resumed: true, progress: 0.4 });
    const previous = document
      .querySelector("ha-wrapped-panel")
      ?.shadowRoot?.querySelector("ha-wrapped-tile");
    const tile = document.createElement("ha-wrapped-tile") as HTMLElement &
      Pick<WrappedTile, "hass" | "scope" | "request" | "canGenerate" | "mode">;
    tile.hass = window.fixture.hass;
    tile.scope = "home";
    tile.request = { year: 2025 };
    tile.canGenerate = true;
    tile.mode = "story";
    previous?.replaceWith(tile);
  });
  await expect(
    page.getByText("Resumed generation after restart.", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Stop generation", exact: true }),
  ).toBeEnabled();
});

test("an old account's delayed stop error does not appear for the new account", async ({
  page,
}) => {
  await open(page, "/preview.html?user&personal");
  await page.evaluate(() => {
    window.fixture.stopFail(true);
  });
  await generate(page);
  await page
    .getByRole("button", { name: "Stop generation", exact: true })
    .click();
  await page.evaluate(() => {
    window.fixture.hass.user = {
      id: "new-user",
      name: "New account",
      is_admin: false,
    };
    const panel = document.querySelector("ha-wrapped-panel") as WrappedPanel;
    panel.hass = { ...window.fixture.hass };
  });
  await expect(
    page.getByRole("button", { name: "Stop generation", exact: true }),
  ).toHaveCount(0);
  await page.clock.fastForward(2000);
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(
    page.getByText("Saving stop request…", { exact: true }),
  ).toHaveCount(0);
});

test("admin status stops the exact custom period and exposes resumed progress", async ({
  page,
}) => {
  await open(page);
  await page
    .getByRole("combobox", { name: "Period", exact: true })
    .selectOption("custom");
  await page.getByLabel("From", { exact: true }).fill("2025-03-02");
  await page.getByLabel("Through", { exact: true }).fill("2025-03-04");
  await page.getByLabel("Through", { exact: true }).blur();
  await generate(page);
  await page.evaluate(() => {
    window.fixture.publishJob({ resumed: true, progress: 0.65 });
  });
  await page
    .getByRole("button", { name: "Generation status", exact: true })
    .click();
  const status = page.getByRole("region", {
    name: "Generation status",
    exact: true,
  });
  await expect(
    status.getByText("Resumed generation after restart.", { exact: true }),
  ).toBeVisible();
  await status
    .getByRole("button", { name: "Stop generation", exact: true })
    .click();
  const call = await page.evaluate(() =>
    window.fixture.calls
      .filter((message) => message.type === "ha_wrapped/cancel")
      .at(-1),
  );
  expect(call).toMatchObject({
    scope: "home",
    year: 2025,
    start: "2025-03-02",
    end: "2025-03-05",
  });
  expect(call).not.toHaveProperty("month");
});

test("unavailable generation status can be retried without hiding the saved recap", async ({
  page,
}) => {
  await open(page);
  await page.evaluate(() => {
    window.fixture.statusFail(true);
  });
  await page.getByLabel("Year", { exact: true }).fill("2024");
  await page.getByLabel("Year", { exact: true }).blur();
  await expect(page.getByRole("alert")).toContainText(
    "Generation status could not be loaded",
  );
  await expect(
    page.getByRole("heading", { name: "Your Home Wrapped", exact: true }),
  ).toBeVisible();
  await page.evaluate(() => {
    window.fixture.statusFail(false);
  });
  await page
    .getByRole("button", { name: "Retry generation status", exact: true })
    .click();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("a stale status response cannot erase live progress", async ({ page }) => {
  await open(page);
  await page.evaluate(() => {
    window.fixture.statusDelay(3000);
  });
  await page.getByLabel("Year", { exact: true }).fill("2024");
  await page.getByLabel("Year", { exact: true }).blur();
  await generate(page);
  await page.clock.fastForward(3000);
  await expect(
    page.getByRole("button", { name: "Stop generation", exact: true }),
  ).toBeEnabled();
  await expect(
    page.getByText("Generating recap.", { exact: true }),
  ).toBeVisible();
});
