import { expect, test } from "@playwright/test";
import { loaded, openSimulation, phones, reply, seed } from "./helpers";

test("landing explains the demo and shows live dataset figures and the preset fans", async ({ page }) => {
  await page.goto("/");
  await loaded(page);
  await expect(page.getByText("Working prototype").first()).toBeVisible();
  await expect(page.getByRole("heading", { name: /Real engine/ })).toBeVisible();
  const facts = page.locator("dl").filter({ hasText: "Matches" }).first();
  await expect(facts).toContainText(/\d/);
  for (const fan of ["Aarav", "Rajesh"]) await expect(page.getByText(fan).filter({ visible: true }).first()).toBeVisible();   // phones and desktop render different fan lists
  // AI disabled on the test backend: the page says so instead of claiming generation
  await expect(page.getByText(/switched off; saved AI text and verified facts shown/).first()).toBeVisible();
});

test("create a custom fan and get settings from a statement (mocked AI response)", async ({ page }) => {
  await page.route("**/api/ai/status", (route) => route.fulfill(reply(200, { enabled: true, provider: "gemini",
    model: "gemini-3.5-flash-lite", configured: true, mock: true, generation: "enabled" })));
  await page.route("**/api/personas/interpret", (route) => route.fulfill(reply(200, {
    status: "ok", source: "mock", proposal: { persona_id: "custom", label: "Custom", players: ["462411b3"], teams: ["mumbai-indians"],
      watchlist: [], interests: ["bowling"], depth: "simple", alerts: "minimal", event_alerts: {} },
    changes: ["Follow JJ Bumrah", "Follow Mumbai Indians", "Alerts: minimal"], ambiguous: [], unresolved: [], notes: [],
    names: { "462411b3": "JJ Bumrah", "mumbai-indians": "Mumbai Indians" }, reason: null, meta: {} })));
  await page.goto("/");
  await loaded(page);
  await page.getByRole("button", { name: "Create your own", exact: true }).first().click();
  const box = page.getByRole("textbox", { name: "Describe your preferences" });
  await expect(box).toBeVisible();
  await box.fill("I follow Jasprit Bumrah and Mumbai Indians. Only big moments please.");
  await page.getByRole("button", { name: "Suggest settings" }).click();
  await expect(page.getByText("Follow JJ Bumrah")).toBeVisible();
  await expect(page.getByText("Mock AI (test only)")).toBeVisible();          // mocked text is never labelled genuine
});

test("with public AI off, setup from own words says so and manual settings stay available", async ({ page }) => {
  await page.goto("/");
  await loaded(page);
  await page.getByRole("button", { name: "Create your own", exact: true }).first().click();
  await expect(page.getByText(/switched off on this public demo/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Suggest settings" })).toBeDisabled();
  await expect(page.getByRole("textbox", { name: /Search players/i }).first()).toBeVisible();
});

test("match recommendations for a fan", async ({ page }) => {
  await seed(page, { mode: "single" });
  await openSimulation(page);
  await phones(page).first().locator("[data-tour=tab-matches]").click();
  await expect(phones(page).first().getByText(/RCB|Royal Challengers|Mumbai Indians|India|Australia/).first()).toBeVisible();
});
