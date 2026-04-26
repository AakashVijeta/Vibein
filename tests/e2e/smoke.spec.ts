import { test, expect, _electron as electron } from "@playwright/test";
import path from "path";

test("Vibin boots and sidebar navigation works", async () => {
  const app = await electron.launch({
    args: [path.join(__dirname, "..", "..")],
    env: { ...process.env, VIBIN_DEV: "" },
  });

  const window = await app.firstWindow();
  await window.waitForLoadState("domcontentloaded");

  // Wait for React root
  await window.waitForSelector("#root");

  // Sidebar has 4 nav buttons
  const navs = await window.locator("nav button").count();
  expect(navs).toBeGreaterThanOrEqual(4);

  // Switch to queue
  await window.locator('nav button[title="QUEUE"]').click();
  await expect(window.locator("h1")).toHaveText("QUEUE");

  // Switch to playlists
  await window.locator('nav button[title="PLAYLISTS"]').click();
  await expect(window.locator("h1")).toHaveText("PLAYLISTS");

  // Switch to settings
  await window.locator('nav button[title="SETTINGS"]').click();
  await expect(window.locator("h1")).toHaveText("SETTINGS");

  await app.close();
});
