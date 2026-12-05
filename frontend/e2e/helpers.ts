import { expect, type Page } from "@playwright/test";

export const MATCH = "1473458";
/** The persisted part of the workspace (playback state is not persisted; read it from the Play/Pause button). */
export type WS = { matchId: string; position: number; active: string; compare: string; mode: string; guide: number | null; tour: string };

/** Workspace state persisted by the app (sessionStorage), read without touching the UI. */
export async function ws(page: Page): Promise<WS> {
  return page.evaluate(() => JSON.parse(sessionStorage.getItem("creaseiq-workspace-r") ?? "{}").state);
}

/** Start the app on a given workspace (fans, view, cursor) as a returning visitor would have it. */
export async function seed(page: Page, state: Partial<WS>) {
  await page.addInitScript((s) => {
    if (sessionStorage.getItem("e2e-seeded")) return;
    sessionStorage.setItem("e2e-seeded", "1");
    sessionStorage.setItem("creaseiq-workspace-r", JSON.stringify({ state: { matchId: "1473458", position: 0, speed: 1000,
      active: "aarav", compare: "rajesh", mode: "single", guide: null, tour: "full", ...s }, version: 0 }));
  }, state);
}

/** Waits until the client has hydrated and read the backend (the dataset figures are fetched in the browser). */
export async function loaded(page: Page) {
  await expect(page.locator("dl").filter({ hasText: "Matches" }).first()).toContainText(/[0-9]/);
}

export async function openSimulation(page: Page) {
  await page.goto("/");
  await loaded(page);
  await page.locator("#simulation").scrollIntoViewIfNeeded();
}

/** A mocked API answer as the browser would get it from the cross-origin backend (CORS headers included). */
export function reply(status: number, json: unknown, headers: Record<string, string> = {}) {
  return { status, json, headers: { "Access-Control-Allow-Origin": "*", "Access-Control-Expose-Headers": "Retry-After", ...headers } };
}

export const phones = (page: Page) => page.locator(".phone-screen");

/** Waits until the replay cursor reaches `to` and playback has stopped. */
export async function idleAt(page: Page, to: number, timeout = 90_000) {
  await expect.poll(async () => (await ws(page)).position, { timeout }).toBeGreaterThanOrEqual(to);
  await expect(page.getByRole("region", { name: "Replay controls" }).first().getByRole("button", { name: "Play", exact: true })).toBeVisible({ timeout });
}

/** The data-tour target (and data-ref) under the walkthrough ring on each phone; "-" when nothing is ringed. */
export async function rings(page: Page): Promise<string[]> {
  return page.evaluate(() => [...document.querySelectorAll(".phone-screen")].map((ph) => {
    const ring = ph.querySelector("div.border-accent.z-50");
    if (!ring) return "-";
    const r = ring.getBoundingClientRect();
    const t = [...ph.querySelectorAll<HTMLElement>("[data-tour]")].find((e) => {
      const q = e.getBoundingClientRect();
      return Math.abs(q.left - r.left - 5) < 8 && Math.abs(q.top - r.top - 5) < 10;
    });
    return t ? `${t.dataset.tour}${t.dataset.ref ? `#${t.dataset.ref}` : ""}` : "?";
  }));
}

export async function ringed(page: Page, pattern: RegExp, phone = 0) {
  await expect.poll(async () => (await rings(page))[phone] ?? "-", { timeout: 25_000 }).toMatch(pattern);
}

export async function next(page: Page) {
  await page.locator("#simulation").getByRole("button", { name: /^Next:/ }).click();
}
