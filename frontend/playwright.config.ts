import { defineConfig, devices } from "@playwright/test";

// Use the installed browser on Windows; CI exercises Chromium and WebKit.
const installed = process.platform === "win32" ? { channel: "msedge" } : {};
export default defineConfig({
  testDir: "./tests",
  fullyParallel: true,
  retries: 0,
  timeout: 30000,
  // PNG encodes run on idle time; busy shared CI runners can take seconds.
  expect: { timeout: process.env.CI ? 15000 : 5000 },
  use: { baseURL: "http://127.0.0.1:5178", trace: "retain-on-failure" },
  webServer: {
    command: "npm run dev -- --host 127.0.0.1 --port 5178",
    url: "http://127.0.0.1:5178/preview.html",
    reuseExistingServer: !process.env.CI,
  },
  projects: [
    {
      name: "desktop",
      use: {
        ...devices["Desktop Chrome"],
        ...installed,
        viewport: { width: 1280, height: 900 },
      },
    },
    {
      name: "iphone",
      use: {
        ...devices["iPhone 13"],
        ...(process.platform === "win32"
          ? { browserName: "chromium" as const, channel: "msedge" }
          : { browserName: "webkit" as const }),
      },
    },
    { name: "android", use: { ...devices["Pixel 7"], ...installed } },
  ],
});
