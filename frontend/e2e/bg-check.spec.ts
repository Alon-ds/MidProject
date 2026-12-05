import { expect, test, type Page } from "@playwright/test";
import { he } from "../src/i18n/he";

async function devLogin(page: Page) {
  await page.goto("/login");
  const email = page.locator('input[type="email"]');
  if (await email.count()) {
    await email.fill("bg-check@test.com");
    const host = page.locator('input[type="checkbox"]');
    if (await host.count()) await host.check();
    await page.locator('button[type="submit"]').click();
    await expect(page).not.toHaveURL(/login/, { timeout: 5000 });
  }
}

const pages = [
  ["/login", "login"],
  ["/", "home"],
  ["/bookings", "bookings"],
  ["/host", "host"],
  ["/routines", "routines"],
  ["/chat", "chat"],
  ["/appeals", "appeals"],
  ["/profile", "profile"],
];

for (const [route, name] of pages) {
  test(`${name} page has white background (light mode)`, async ({ page }) => {
    if (route !== "/login") await devLogin(page);
    await page.goto(route, { waitUntil: "networkidle", timeout: 10000 }).catch(() => {});
    await page.waitForTimeout(300);

    const backgrounds = await page.evaluate(() => {
      const r: Record<string, string> = {};
      for (const sel of ["html", "body", "#root"]) {
        const el = document.querySelector(sel);
        if (el) r[sel] = getComputedStyle(el).backgroundColor;
      }
      return r;
    });

    console.log(`${name}: ${JSON.stringify(backgrounds)}`);
    for (const [sel, bg] of Object.entries(backgrounds)) {
      const ok = bg === "rgb(255, 255, 255)" || bg === "rgba(0, 0, 0, 0)";
      expect(ok, `${sel} on ${name}: ${bg}`).toBe(true);
    }

    await page.screenshot({ path: `test-results/bg-${name}.png`, fullPage: true });
  });
}

test("dark OS preference still shows white background", async ({ browser }) => {
  const ctx = await browser.newContext({ colorScheme: "dark" });
  const page = await ctx.newPage();
  await page.goto("/login");
  const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  console.log(`dark-pref body bg: ${bg}`);
  expect(bg).toBe("rgb(255, 255, 255)");
  await page.screenshot({ path: "test-results/bg-dark-pref.png", fullPage: true });
  await ctx.close();
});
