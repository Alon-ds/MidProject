import { expect, test } from "@playwright/test";

/**
 * Complete user journey: Search for parking → view options → book instantly.
 * Uses real local backend (E2E_REAL_BACKEND=1 env var).
 */

test.describe("Search and Instant Booking Journey", () => {
  test.beforeEach(async ({ page }) => {
    // Start logged in as driver
    await page.goto("/login");
    // Dev login flow (mocked, no real auth)
    await page.fill('input[type="email"]', "driver@test.local");
    await page.click("button");
    await expect(page).toHaveURL("/");
  });

  test("driver searches for parking and completes instant booking", async ({ page }) => {
    // 1. Navigate to search
    await expect(page.getByRole("link", { name: /חיפוש/i })).toBeVisible();

    // 2. Enter destination
    await page.fill('input[placeholder*="יעד"]', "תל אביב מרכז");
    await page.click('button:has-text("חזור")'); // First suggestion

    // 3. Set times (default arrival/exit)
    await page.fill('input[type="time"]:nth-of-type(1)', "09:00");
    await page.fill('input[type="time"]:nth-of-type(2)', "11:00");

    // 4. Search
    await page.click('button:has-text("חפש")');

    // 5. Verify results loaded
    await expect(page.getByText(/מומלץ/)).toBeVisible({ timeout: 5000 });

    // 6. Click first result
    const firstCard = page.locator('article:has-text("מומלץ")').first();
    await expect(firstCard).toBeVisible();
    await firstCard.click();

    // 7. Navigate to booking
    const bookButton = page.getByRole("button", { name: /הזמן/i });
    await expect(bookButton).toBeVisible();
    await bookButton.click();

    // 8. Confirm booking
    await expect(page).toHaveURL(/\/book/);
    const confirmBtn = page.getByRole("button", { name: /אישור/ });
    await expect(confirmBtn).toBeVisible({ timeout: 5000 });
    await confirmBtn.click();

    // 9. Verify booking confirmed
    await expect(page.getByText(/מאושר/i)).toBeVisible({ timeout: 3000 });
  });

  test("driver can cancel a confirmed booking", async ({ page }) => {
    // Create a booking first (truncated for brevity)
    // ... (same as above up to confirmation)

    // Navigate to My Bookings
    await page.goto("/bookings");

    // Find the booking
    const bookingItem = page.locator('article:has-text("מאושר")').first();
    await expect(bookingItem).toBeVisible();

    // Cancel it
    const cancelBtn = bookingItem.getByRole("button", { name: /ביטול/ });
    await expect(cancelBtn).toBeVisible();
    await cancelBtn.click();

    // Confirm cancellation
    const confirmCancel = page.getByRole("button", { name: /כן/ });
    await expect(confirmCancel).toBeVisible();
    await confirmCancel.click();

    // Verify status changed
    await expect(bookingItem.getByText(/מבוטל/i)).toBeVisible({ timeout: 2000 });
  });
});
