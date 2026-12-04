# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: journeys.spec.ts >> saved locations and routines stay with their account across switching
- Location: e2e/journeys.spec.ts:76:1

# Error details

```
Error: {"error":{"code":"NOT_FOUND","message":"Not Found","details":null}}

expect(received).toBeTruthy()

Received: false
```

# Test source

```ts
  1   | /**
  2   |  * Real-backend user journeys. Nothing is mocked in the browser.
  3   |  *
  4   |  * Needs a disposable local stack (ENV=dev for dev-login) with seeded public lots and
  5   |  * disabled assistant and ticket extraction. Enable request booking only in this
  6   |  * disposable stack to run the approval journey. Skipped unless E2E_REAL_BACKEND=1, because it writes data.
  7   |  */
  8   | import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
  9   | import { he } from "../src/i18n/he";
  10  | 
  11  | test.skip(process.env.E2E_REAL_BACKEND !== "1", "needs a disposable local backend");
  12  | 
  13  | const run = Date.now().toString(36);
  14  | const mail = (name: string) => `e2e-${name}-${run}@example.test`;
  15  | const DESTINATION = { lat: 32.0786, lon: 34.774 };
  16  | 
  17  | async function apiToken(request: APIRequestContext, email: string, roles = ["driver"]) {
  18  |   const res = await request.post("/api/users/auth/dev-login", { data: { email, roles } });
  19  |   expect(res.ok()).toBeTruthy();
  20  |   return { Authorization: `Bearer ${(await res.json()).access_token}` };
  21  | }
  22  | 
  23  | async function signIn(page: Page, email: string, host = false) {
  24  |   await page.goto("/login");
  25  |   const form = page.getByRole("form", { name: he.login.devTitle });
  26  |   await form.getByLabel(he.login.devEmail).fill(email);
  27  |   if (host) await form.getByLabel(he.login.devHost).check();
  28  |   await form.getByRole("button", { name: he.login.devSubmit }).click();
  29  |   await expect(page).not.toHaveURL(/login/);
  30  | }
  31  | 
  32  | /** 10:00 to 12:00 Israel winter time, `days` days from now. */
  33  | function slot(days: number) {
  34  |   const day = new Date(Date.now() + days * 86_400_000).toISOString().slice(0, 10);
  35  |   return { start: `${day}T08:00:00Z`, end: `${day}T10:00:00Z` };
  36  | }
  37  | 
  38  | async function createListing(request: APIRequestContext, host: Record<string, string>) {
  39  |   const res = await request.post("/api/marketplace/v1/listings", {
  40  |     headers: host,
  41  |     data: {
  42  |       ...DESTINATION,
  43  |       access_type: "gate_code",
  44  |       parking_right_type: "owned",
  45  |       rental_eligibility: "permitted",
  46  |       availability_windows: [1, 2].map((d) => ({
  47  |         start_at: slot(d).start,
  48  |         end_at: slot(d).end,
  49  |         package_type: "hourly",
  50  |         price: "11.00",
  51  |       })),
  52  |     },
  53  |   });
  54  |   expect(res.status(), await res.text()).toBe(201);
  55  |   return (await res.json()).id as string;
  56  | }
  57  | 
  58  | test("search: map destination returns lots from the real backend", async ({ page }) => {
  59  |   const errors: string[] = [];
  60  |   page.on("pageerror", (e) => errors.push(e.message));
  61  |   await signIn(page, mail("search"));
  62  |   await page.getByRole("button", { name: he.search.chooseDestinationOnMap }).click();
  63  |   await page.locator(".leaflet-container").click();
  64  |   await page.getByRole("button", { name: he.search.confirmMapLocation }).click();
  65  |   const response = page.waitForResponse((r) => r.url().includes("/search/v2"));
  66  |   await page.getByRole("button", { name: he.search.submit, exact: true }).click();
  67  |   expect((await response).status()).toBe(200);
  68  |   await expect(page.getByRole("heading", { name: he.search.topLotsHeading })).toBeVisible();
  69  |   // No origin was chosen, so no arrival time exists yet and private inventory is withheld.
  70  |   await expect(page.getByText(he.search.arrivalUnconfirmed)).toBeVisible();
  71  |   await page.getByRole("button", { name: he.search.useDepartureAsArrival }).click();
  72  |   await expect(page.getByRole("heading", { name: he.search.listingsHeading })).toBeVisible();
  73  |   expect(errors).toEqual([]);
  74  | });
  75  | 
  76  | test("saved locations and routines stay with their account across switching", async ({
  77  |   page,
  78  |   request,
  79  | }) => {
  80  |   const a = await apiToken(request, mail("a"));
  81  |   const saved = await request.post("/api/users/v1/saved-locations", {
  82  |     headers: a,
  83  |     data: { name: `place-${run}`, lat: DESTINATION.lat, lon: DESTINATION.lon },
  84  |   });
> 85  |   expect(saved.ok(), await saved.text()).toBeTruthy();
      |                                          ^ Error: {"error":{"code":"NOT_FOUND","message":"Not Found","details":null}}
  86  |   const routine = await request.post("/api/users/v1/routines", {
  87  |     headers: a,
  88  |     data: {
  89  |       label: `routine-${run}`,
  90  |       destination_lat: DESTINATION.lat,
  91  |       destination_lon: DESTINATION.lon,
  92  |       day_of_week: 2,
  93  |       departure_time: "08:30",
  94  |     },
  95  |   });
  96  |   expect(routine.ok(), await routine.text()).toBeTruthy();
  97  | 
  98  |   await signIn(page, mail("a"));
  99  |   await page.goto("/routines");
  100 |   await expect(page.getByText(`place-${run}`).first()).toBeVisible();
  101 |   await expect(page.getByText(`routine-${run}`).first()).toBeVisible();
  102 |   await page.getByRole("button", { name: he.nav.logout }).click();
  103 |   await expect(page).toHaveURL(/login/);
  104 | 
  105 |   await signIn(page, mail("b"));
  106 |   await page.goto("/routines");
  107 |   await expect(page.getByRole("heading", { level: 1, name: he.routines.title })).toBeVisible();
  108 |   await page.waitForLoadState("networkidle");
  109 |   await expect(page.getByText(`place-${run}`)).toHaveCount(0);
  110 |   await expect(page.getByText(`routine-${run}`)).toHaveCount(0);
  111 | });
  112 | 
  113 | test("booking: quote, confirm and cancel through the UI", async ({ page, request }) => {
  114 |   const listing = await createListing(
  115 |     request,
  116 |     await apiToken(request, mail("host1"), ["driver", "host"]),
  117 |   );
  118 |   await signIn(page, mail("driver1"));
  119 |   const { start, end } = slot(1);
  120 |   await page.goto(`/book?listing=${listing}&start=${start}&end=${end}`);
  121 |   await page.getByRole("button", { name: he.booking.confirm, exact: true }).click();
  122 |   await expect(page.getByRole("heading", { name: he.booking.confirmed })).toBeVisible();
  123 |   await page.goto("/bookings");
  124 |   const item = page.getByTestId("booking-item");
  125 |   await expect(item).toHaveCount(1);
  126 |   await item.getByRole("button", { name: he.bookings.cancel }).click();
  127 |   await page.getByRole("alertdialog").getByRole("button", { name: he.common.yes }).click();
  128 |   await expect(item).toContainText(he.booking.statusValues.cancelled);
  129 | });
  130 | 
  131 | test("host request: approved in the host UI (request created by API)", async ({
  132 |   page,
  133 |   request,
  134 | }) => {
  135 |   const host = await apiToken(request, mail("host2"), ["driver", "host"]);
  136 |   const listing = await createListing(request, host);
  137 |   const driver = await apiToken(request, mail("driver2"));
  138 |   const { start, end } = slot(2);
  139 |   const quote = await request.post("/api/marketplace/v1/quotes", {
  140 |     headers: driver,
  141 |     data: { listing_id: listing, start_at: start, end_at: end },
  142 |   });
  143 |   expect(quote.status(), await quote.text()).toBe(201);
  144 |   // The driver UI has no control that creates a request yet.
  145 |   const pending = await request.post("/api/marketplace/v1/bookings/requests", {
  146 |     headers: driver,
  147 |     data: { quote_id: (await quote.json()).id, idempotency_key: `req-${run}` },
  148 |   });
  149 |   expect(pending.status(), await pending.text()).toBe(201);
  150 | 
  151 |   await signIn(page, mail("host2"), true);
  152 |   await page.goto("/host");
  153 |   await page.getByRole("button", { name: he.host.requestApprove }).click();
  154 |   await expect(page.getByText(he.host.noRequests)).toBeVisible();
  155 |   const mine = await request.get("/api/marketplace/v1/bookings/mine", { headers: driver });
  156 |   expect((await mine.json())[0]).toMatchObject({ status: "confirmed", payment_status: "paid" });
  157 | });
  158 | 
  159 | test("assistant: without a model key the UI says it is unavailable", async ({ page }) => {
  160 |   await signIn(page, mail("chat"));
  161 |   await page.goto("/chat");
  162 |   await page.getByRole("textbox").fill("parking near Dizengoff");
  163 |   await page.getByRole("textbox").press("Enter");
  164 |   await expect(page.getByText(he.chat.unavailable)).toBeVisible({ timeout: 30_000 });
  165 | });
  166 | 
  167 | // The default disabled extraction provider exercises manual entry without external calls.
  168 | test("appeals: upload with extraction disabled never submits anything", async ({
  169 |   page,
  170 | }) => {
  171 |   const posts: string[] = [];
  172 |   page.on("request", (r) => {
  173 |     if (r.method() === "POST" && r.url().includes("/api/appeals")) posts.push(r.url());
  174 |   });
  175 |   await signIn(page, mail("appeal"));
  176 |   await page.goto("/appeals");
  177 |   const png = Buffer.from(
  178 |     "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/iZk9HQAAAABJRU5ErkJggg==",
  179 |     "base64",
  180 |   );
  181 |   await page.locator('input[type="file"]').setInputFiles({
  182 |     name: "blank.png",
  183 |     mimeType: "image/png",
  184 |     buffer: png,
  185 |   });
```