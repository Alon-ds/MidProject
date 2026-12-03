import { expect, test } from "@playwright/test";

/**
 * Smoke tests: app loads and core pages render without JS errors.
 * These run against the live dev server + backend.
 * They do NOT use real GPS, real routing or production data.
 */

test.describe("App smoke", () => {
  test("search page loads and shows the search form", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (err) => errors.push(err.message));

    await page.goto("/");
    // The search form heading should be visible
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    // No unhandled JS errors
    expect(errors).toHaveLength(0);
  });

  test("login page renders", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByRole("button", { name: /כניסה|login/i })).toBeVisible();
  });
});

test.describe("Search form", () => {
  test("submit is disabled when no destination is selected", async ({ page }) => {
    await page.goto("/");
    const submit = page.getByRole("button", { name: /חפש חנייה|search/i });
    await expect(submit).toBeDisabled();
  });
});
