import { expect, test } from "@playwright/test";
import { loaded, openSimulation, phones, seed, ws } from "./helpers";

test("replay controls step, play and pause", async ({ page }) => {
  await seed(page, { mode: "single", position: 0 });
  await openSimulation(page);
  const controls = page.getByRole("region", { name: "Replay controls" }).first();
  await controls.getByRole("button", { name: "Next ball" }).click();
  await expect.poll(async () => (await ws(page)).position).toBeGreaterThan(0);
  const p = (await ws(page)).position;
  await controls.getByRole("button", { name: "Previous ball" }).click();
  await expect.poll(async () => (await ws(page)).position).toBeLessThan(p);
  await controls.getByRole("radiogroup", { name: "Playback speed" }).getByRole("radio", { name: "5×", exact: true }).click();
  await controls.getByRole("button", { name: "Play" }).click();
  await expect.poll(async () => (await ws(page)).position, { timeout: 10_000 }).toBeGreaterThan(p + 2);
  await controls.getByRole("button", { name: "Pause" }).click();
  await expect(controls.getByRole("button", { name: "Play", exact: true })).toBeVisible();
  const stopped = (await ws(page)).position;
  await page.waitForTimeout(1_500);
  expect((await ws(page)).position).toBe(stopped);
});

test("pinned insight, details with evidence and labelled verified text (AI off)", async ({ page }) => {
  await seed(page, { mode: "single", position: 40 });
  await openSimulation(page);
  const phone = phones(page).first();
  const insight = phone.locator("[data-tour=insight]");
  await expect(insight).toContainText("Bumrah");
  await expect(insight).toContainText(/Past record · \d+ .* in \d+ matches/);           // sample stays on the card
  await expect(insight).toContainText(/in the IPL/i);                                     // scope travels with the number
  await phone.locator("[data-tour=details]").click();
  await expect(page.getByText(/Verified facts, no AI/).first()).toBeVisible();
  await expect(page.getByText(/matches completed before 2025-04-07/).first()).toBeVisible();
});

test("two fans, alerts and silent mode", async ({ page }) => {
  await seed(page, { mode: "compare", position: 100 });
  await openSimulation(page);
  await expect(phones(page)).toHaveCount(2);
  const controls = page.getByRole("region", { name: "Replay controls" }).first();
  for (let i = 0; i < 8; i++) await controls.getByRole("button", { name: "Next ball" }).click();
  await expect.poll(async () => (await ws(page)).position).toBeGreaterThanOrEqual(107);
  // Kohli's fifty alerts Aarav (follows Kohli) and not Rajesh (follows Mumbai Indians)
  const [aarav, rajesh] = await phones(page).all();
  await expect(aarav.getByRole("button", { name: /Notifications, \d+ unread/ })).toBeVisible();
  await aarav.getByRole("button", { name: /Notifications/ }).click();
  await expect(aarav.getByText(/fifty|50/).first()).toBeVisible();
  await expect(rajesh.getByText(/V Kohli.*(fifty|50)/)).toHaveCount(0);
  // Silent mode: no banner interrupts, the feed still updates
  await aarav.getByRole("radio", { name: "Silent" }).click();
  await controls.getByRole("button", { name: "Next ball" }).click();
  await controls.getByRole("button", { name: "Next ball" }).click();
  await expect(aarav.locator("[data-tour=banner]")).toHaveCount(0);
});

test("result, match report and rewind never shows the future", async ({ page }) => {
  await seed(page, { mode: "single", position: 511 });
  await openSimulation(page);
  const phone = phones(page).first();
  await expect(phone.locator("[data-tour=report]")).toBeVisible();
  await phone.locator("[data-tour=report]").click();
  await expect(page.getByText(/won by 12 runs/).first()).toBeVisible();
  await page.keyboard.press("Escape");
  await page.evaluate(() => {
    const raw = JSON.parse(sessionStorage.getItem("creaseiq-workspace-r")!);
    raw.state.position = 40; sessionStorage.setItem("creaseiq-workspace-r", JSON.stringify(raw));
  });
  await page.reload();
  await page.locator("#simulation").scrollIntoViewIfNeeded();
  await expect(phones(page).first().locator("[data-tour=insight]")).toContainText("Bumrah");
  await expect(phones(page).first()).not.toContainText(/won by|Open your match report/);
});

test("behind the intelligence shows the pipeline for the current ball", async ({ page }) => {
  await seed(page, { mode: "single", position: 40 });
  await page.goto("/");
  await loaded(page);
  await page.getByRole("button", { name: /Open the pipeline/ }).first().click();
  const behind = page.locator("#behind");
  await expect(behind.getByRole("tab", { name: /History/ })).toBeVisible();
  await behind.getByRole("tab", { name: /History/ }).click();
  await expect(behind).toContainText(/V Kohli v JJ Bumrah/);
  await behind.getByRole("tab", { name: /AI/ }).click();
  await expect(behind).toContainText(/switched off; saved AI text and verified facts shown/);
});

test("playback keeps the chosen pace over a slow link, and a speed change applies while playing", async ({ page }) => {
  // M9.2: production steps took ~250 ms of round trip that was added to every interval, so 5× played well below 5×.
  await page.route("**/api/replay/*/step?*", async (r) => { await new Promise((ok) => setTimeout(ok, 400)); await r.continue(); });
  await seed(page, { mode: "single", position: 0 });
  await openSimulation(page);
  const controls = page.getByRole("region", { name: "Replay controls" }).first();
  const speed = (label: string) => controls.getByRole("radiogroup", { name: "Playback speed" }).getByRole("radio", { name: label, exact: true }).click();
  const advance = async (ms: number) => { const a = (await ws(page)).position; await page.waitForTimeout(ms); return (await ws(page)).position - a; };
  await speed("1×");
  await controls.getByRole("button", { name: "Play" }).click();
  await page.waitForTimeout(1_200);
  const slow = await advance(5_000);
  await speed("5×");                                                     // while playing: no restart needed
  await page.waitForTimeout(1_000);
  const fast = await advance(5_000);
  await controls.getByRole("button", { name: "Pause" }).click();
  expect(slow).toBeGreaterThanOrEqual(4);                                // 1×: about one event a second despite 400 ms
  expect(fast).toBeGreaterThanOrEqual(slow * 3.5);                       // 5×: several due events per update
});
