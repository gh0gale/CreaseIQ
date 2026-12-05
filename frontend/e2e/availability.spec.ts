import { expect, test } from "@playwright/test";
import { openSimulation, phones, reply, seed } from "./helpers";

test("a sleeping or starting server is waited for, then the page loads without a reload", async ({ page }) => {
  let presets = 0, ready = 0;
  await page.route("**/api/personas/presets", (route) => (++presets <= 1 ? route.fulfill(reply(503, { detail: "dataset not ready" })) : route.continue()));
  await page.route("**/api/ready", (route) => (++ready <= 2 ? route.fulfill(reply(503, { ready: false })) : route.continue()));
  await page.goto("/");
  await expect(page.getByText(/Starting the demo server/)).toBeVisible();          // the wait is explained (M9.2)
  await expect(page.getByRole("button", { name: /Watch as Rajesh/ }).first()).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText(/Starting the demo server/)).toHaveCount(0);
  await expect(page.getByText(/Reload the page to try again/)).toHaveCount(0);
  expect(presets).toBeGreaterThanOrEqual(2);
});

test("rate limiting is explained, not shown as a broken page", async ({ page }) => {
  await seed(page, { mode: "single", position: 40 });
  await page.route("**/api/replay/*/feed", (route) => route.fulfill(reply(429, { detail: "Too many requests" }, { "Retry-After": "7" })));
  await openSimulation(page);
  await expect(phones(page).first().getByText(/Too many requests right now; retry in 7 s/)).toBeVisible();
});

test("budget exhausted and AI-off states are stated plainly", async ({ page }) => {
  await page.route("**/api/ai/status", (route) => route.fulfill(reply(200, {
    enabled: true, provider: "gemini", model: "gemini-3.5-flash-lite", configured: true, mock: false, timeout_seconds: 12,
    max_concurrency: 2, cache_size: 512, cached: 0, calls: 0, cache_hits: 0, failures: 0, input_tokens: 0, output_tokens: 0,
    regenerations: 0, failure_kinds: {}, generation: "budget_exhausted",
    budget: { attempts_used: 300, attempts_limit: 300, exhausted: true, resets: "00:00 UTC" }, store: { runtime: 0, prepared: 12, persistent: true } })));
  await openSimulation(page);
  await expect(page.getByText(/today's AI allowance is used up \(resets 00:00 UTC\)/).first()).toBeVisible();
});

test("with generation disabled the app does not keep asking for AI text", async ({ page }) => {
  await seed(page, { mode: "single", position: 40 });
  const asked: string[] = [];
  page.on("request", (r) => { if (r.url().includes("/explanations")) asked.push(r.postData() ?? ""); });
  await openSimulation(page);
  await expect(phones(page).first().locator("[data-tour=insight]")).toContainText("Bumrah");
  const settled = asked.length;
  await page.waitForTimeout(6_000);                                     // idle at one ball: no repeat requests
  expect(asked.length).toBe(settled);
  expect(new Set(asked).size).toBe(asked.length);
});
