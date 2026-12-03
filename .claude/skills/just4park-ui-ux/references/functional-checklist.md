# Functional Checklist

Run this checklist in Loop 3 (functional validation) for every screen.

## Search screen

### Form controls
- [ ] Origin selector: GPS button triggers browser geolocation prompt on click.
- [ ] GPS loading state shown while locating.
- [ ] GPS success: label shows address or coordinate, clear button available.
- [ ] GPS denied: shows `he.origin.permissionDenied`, manual alternatives remain.
- [ ] GPS unavailable / timeout / insecure: distinct Hebrew message per `GeoErrorKind`.
- [ ] Manual text entry in origin: autocomplete dropdown works.
- [ ] Map pin for origin: clicking map sets origin when target is "origin".
- [ ] Clear origin: resets origin state, map pin offer dismissed.
- [ ] Destination autocomplete: debounced, shows suggestions, keyboard navigable.
- [ ] Destination: selecting from suggestions sets coordinates.
- [ ] Destination: typed text without selecting suggestion blocked on submit with error.
- [ ] Departure datetime: defaults to now+30min, validates future, blocks invalid.
- [ ] Arrival time: auto-mirrors departure; manual override available; "restore auto" resets to departure.
- [ ] Exit time: defaults to departure+2h; validates after arrival; error shown if invalid.
- [ ] Radius slider and number input stay in sync (100–5000m, step 100).
- [ ] Budget: empty = no limit; 0 = verified free only; negative rejected.
- [ ] Parking kind: radio group, public/private/both; "public" hides listings section.
- [ ] Submit while busy: disabled (no duplicate requests).
- [ ] Suggestion card: shown when matching routine exists; click pre-fills and searches.
- [ ] Suggestion card: absent when no routine matches today/time.

### Results
- [ ] Public lots: at most 3 shown.
- [ ] Lot card: name, status badge, address (if present), distances, times, price.
- [ ] Price: `₪X.XX` when known; `מחיר לא ידוע` when unknown; `חינם` when 0+exact.
- [ ] Stale data: warning shown when `is_stale === true`.
- [ ] Source labels: live/forecast/sample/none shown appropriately.
- [ ] Map marker click: selects matching lot/listing card (and vice versa).
- [ ] "הצג תעריפים" button: toggles tariff info; shows "אין מידע" if unavailable.
- [ ] "נווט לחניון" link: opens navigation to lot coordinates in new tab.
- [ ] Private listings: shown in separate section; hidden when parkingKind=public.
- [ ] Partial failure: warning shown, successful source still rendered.
- [ ] Total failure: error alert shown, no fabricated results.

## Appeals screen

- [ ] Upload: file type validation (JPG/PNG/WebP/PDF, max 10MB).
- [ ] Upload: progress indicator shown during upload.
- [ ] Upload: duplicate file detection opens existing appeal.
- [ ] Extraction: all 11 fields shown with values, confidence, uncertain badge.
- [ ] Missing required fields highlighted visually.
- [ ] User can edit any extracted field; edits not overwritten by late response.
- [ ] "אשר פרטים" blocked if required fields missing/uncertain and unconfirmed.
- [ ] Draft step: "צור נוסח" calls API and shows loading.
- [ ] Draft: placeholders highlighted; "שמור שינויים" saves edits.
- [ ] Draft: "אני מאשר את הנוסח" enables send step.
- [ ] Draft: "העתק ערעור" copies text to clipboard.
- [ ] Send step: shows autofill instructions; no auto-submit button.
- [ ] Cancel: requires confirmation dialog (not `window.confirm`).

## Routines/saved locations

- [ ] List of routines shown; empty state explained.
- [ ] Add routine: all required fields validated before save.
- [ ] Edit routine: values pre-filled from existing routine.
- [ ] Delete: confirmation required; removed from list.
- [ ] Saved locations (home/work): add/edit/remove with consent.
- [ ] Home/work: used as explicit origin option in search, not as GPS claim.
