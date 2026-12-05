import { expect, test } from "@playwright/test";
import { MATCH, idleAt, next, openSimulation, phones, ringed, rings, ws } from "./helpers";

const KOHLI = "ba607b88";

test("quick highlights ring the right elements and leaving restores the visitor's own state", async ({ page }) => {
  await openSimulation(page);
  // The visitor explores on their own first: Aarav, a few balls in, some alerts received.
  for (let i = 0; i < 6; i++) await page.getByRole("button", { name: "Next ball" }).first().click();
  await expect.poll(async () => (await ws(page)).position).toBeGreaterThan(5);
  const before = await ws(page);
  const history = () => page.evaluate((m) => { const h = JSON.parse(sessionStorage.getItem("creaseiq-personas") ?? "{}").state?.history?.[`aarav:${m}`]; return h ? { tray: h.tray.map((n: { id: string }) => n.id), delivered: Object.keys(h.delivered).sort() } : null; }, MATCH);
  await expect.poll(async () => (await history())?.tray.length ?? 0).toBeGreaterThan(0);
  await page.waitForTimeout(1_000);
  const historyBefore = await history();

  await page.getByRole("button", { name: /Quick highlights/ }).click();
  await expect.poll(async () => (await ws(page)).guide).toBe(0);
  await next(page);                                                     // a real alert: Kohli walks out
  await idleAt(page, 3);
  await ringed(page, new RegExp(`banner#.*batter_arrival:${KOHLI}`));
  await next(page);                                                     // the matchup row at Bumrah's first over
  await ringed(page, /row-matchup#ic_65e5eae8cfbb35d49a51/);
  await next(page);                                                     // two fans, same balls
  await idleAt(page, 108);
  await ringed(page, /insight#.*inn1:bat:ba607b88/, 0);
  await ringed(page, /insight#/, 1);
  const [a, r] = await rings(page);
  expect(a).not.toBe(r);                                                // each fan's own top insight

  await page.getByRole("button", { name: "Leave walkthrough" }).click();
  await expect.poll(async () => (await ws(page)).guide).toBe(null);
  const after = await ws(page);
  expect([after.matchId, after.position, after.active, after.mode]).toEqual([before.matchId, before.position, before.active, before.mode]);
  await expect.poll(history).toEqual(historyBefore);                   // the visitor's own alerts are back
});

test("full walkthrough: every stop lands on its semantic target, catch-up and reports, no future leak on rewind", async ({ page }) => {
  test.setTimeout(420_000);
  await openSimulation(page);
  await page.getByRole("button", { name: /Full walkthrough/ }).click();
  const expected: (RegExp | null)[] = [null, /^score/, new RegExp(`banner#.*batter_arrival:${KOHLI}`), /^insight#.*462411b3/, /^details/,
    /^row-matchup#ic_65e5eae8cfbb35d49a51/, /^banner#.*batting_milestone:50/, /^tab-following/, null, /^insight#/, /^summary/,
    /^tab-matches/, /^tab-profile/, /^report/, null];
  const waits: Record<number, number> = { 2: 3, 6: 108, 9: 108, 10: 453 };
  for (let i = 0; i < 15; i++) {
    await expect.poll(async () => (await ws(page)).guide).toBe(i);
    if (waits[i] !== undefined) await idleAt(page, waits[i]);
    if (expected[i]) await ringed(page, expected[i]!);
    if (i === 10) await expect(phones(page).first()).toContainText("33 balls (5.3 overs)");
    if (i === 13) for (const ph of await phones(page).all()) await expect(ph.locator("[data-tour=report]")).toBeVisible();
    if (i < 14) await next(page);
  }
  // Behind the intelligence rewinds to ball 40: nothing from the end of the match may show
  expect((await ws(page)).position).toBe(40);
  await expect(page.locator("#behind")).toContainText(/answers/);
  await expect(phones(page).first()).not.toContainText(/won by|Open your match report/);
});

test("a guided stop says Done only once both phones have their content, and the visitor's speed is kept", async ({ page }) => {
  // M9.2: on a cold free host the feeds lag the replay; the stop must wait for them instead of claiming success.
  let slow = true;
  // After that, every feed keeps a production-like 250 ms delay: a feed sent while Rajesh is away then lands after he
  // is back, which must not cost him his catch-up.
  await page.route("**/api/replay/*/feed", async (r) => { await new Promise((ok) => setTimeout(ok, slow ? 6_000 : 250)); await r.continue(); });
  await openSimulation(page);
  await page.getByRole("button", { name: /Quick highlights/ }).click();
  await page.getByRole("button", { name: /^Stop 4:/ }).click();
  await expect.poll(async () => (await ws(page)).position, { timeout: 30_000 }).toBe(108);
  const panel = page.getByRole("region", { name: "Walkthrough" }).first();
  await expect(panel).toContainText("Loading both fans' insights");
  await expect(panel).not.toContainText("Done.");
  slow = false;
  await expect(panel).toContainText("Done. Same score on both phones", { timeout: 30_000 });
  for (const ph of await phones(page).all()) await expect(ph.locator("[data-feed-position='108']")).toBeVisible();

  await next(page);                                                      // step away, come back at 5×
  const started = Date.now();
  await expect(panel).toContainText("is back. His catch-up is at the top", { timeout: 60_000 });
  expect(Date.now() - started).toBeLessThan(40_000);
  expect((await ws(page)).position).toBe(453);
  await expect(phones(page).first()).toContainText("33 balls (5.3 overs)");
  expect(await page.evaluate(() => JSON.parse(sessionStorage.getItem("creaseiq-workspace-r") ?? "{}").state.speed)).toBe(1000);
});
