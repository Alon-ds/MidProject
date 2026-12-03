import { expect, test } from "@playwright/test";

/**
 * Search E2E tests.
 *
 * GPS is denied by default in Playwright; tests verify graceful fallback.
 * No real prices, coordinates or availability are fabricated.
 */

test.use({
  permissions: [], // GPS denied
  geolocation: undefined,
});

test.describe("Search — GPS denied", () => {
  test("Calculate Arrival button shows location-unavailable error when GPS is denied", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /חשב זמן הגעה|calc/i }).click();
    // Should show an error message, not crash
    await expect(page.getByRole("status")).toBeVisible();
  });
});

test.describe("Search — destination required", () => {
  test("search submit is disabled until destination coords are set", async ({ page }) => {
    await page.goto("/");
    const submit = page.getByRole("button", { name: /חפש חנייה|search/i });
    await expect(submit).toBeDisabled();

    // Type in the destination field — no coordinates yet
    const destInput = page.getByPlaceholder(/כתובת|destination/i).first();
    await destInput.fill("תל אביב");
    await expect(submit).toBeDisabled();
  });
});
