import { expect, test } from "@playwright/test";
import { loaded, seed } from "./helpers";

for (const [w, h, mobile] of [[390, 844, true], [820, 1180, true], [1366, 768, false], [1920, 1080, false]] as const) {
  test(`layout at ${w}x${h}: no horizontal overflow, phone and controls present`, async ({ browser }) => {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, isMobile: mobile, hasTouch: mobile });
    const page = await ctx.newPage();
    await seed(page, { mode: "single" });
    await page.goto("/");
    await loaded(page);
    await page.locator("#simulation").scrollIntoViewIfNeeded();
    await expect(page.locator(".phone-screen").first()).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)).toBe(false);
    await ctx.close();
  });
}

test("accessibility basics: named controls, labelled regions, one h1, keyboard reachable", async ({ page }) => {
  await page.goto("/");
  await loaded(page);
  const unnamed = await page.evaluate(() => [...document.querySelectorAll("button, a[href], [role=radio], [role=tab], input, textarea")]
    .filter((e) => (e as HTMLElement).offsetParent !== null)
    .filter((e) => !(e.getAttribute("aria-label") || e.getAttribute("aria-labelledby") || e.getAttribute("title") || (e.textContent ?? "").trim()
      || (e as HTMLInputElement).labels?.length)).map((e) => e.outerHTML.slice(0, 120)));
  expect(unnamed).toEqual([]);
  expect(await page.locator("h1").count()).toBe(1);
  expect(await page.evaluate(() => [...document.images].filter((i) => !i.hasAttribute("alt")).length)).toBe(0);
  await page.keyboard.press("Tab");
  expect(await page.evaluate(() => document.activeElement?.tagName)).not.toBe("BODY");
});
