# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: journeys.spec.ts >> host request: approved in the host UI (request created by API)
- Location: e2e/journeys.spec.ts:131:1

# Error details

```
Error: {"error":{"code":"NOT_FOUND","message":"Not Found","details":null}}

expect(received).toBe(expected) // Object.is equality

Expected: 201
Received: 404
```

# Test source

```ts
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
  85  |   expect(saved.ok(), await saved.text()).toBeTruthy();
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
> 149 |   expect(pending.status(), await pending.text()).toBe(201);
      |                                                  ^ Error: {"error":{"code":"NOT_FOUND","message":"Not Found","details":null}}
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
  186 |   const upload = page.waitForResponse(
  187 |     (r) => r.request().method() === "POST" && r.url().includes("/api/appeals"),
  188 |   );
  189 |   await page.locator('form button[type="submit"]').click();
  190 |   const status = (await upload).status();
  191 |   test.info().annotations.push({ type: "upload-status", description: String(status) });
  192 |   expect(status).toBeLessThan(500);
  193 |   await page.waitForLoadState("networkidle");
  194 |   expect(posts.filter((u) => /submit/.test(u))).toEqual([]);
  195 | });
  196 | 
```