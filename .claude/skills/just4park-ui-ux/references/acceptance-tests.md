# Acceptance Tests

Minimum passing criteria before marking a NEXT task complete.
These are in addition to the vitest suite; pass both.

## Search screen (NEXT-009, NEXT-011, NEXT-016)

| Test | Pass criteria |
|---|---|
| GPS denied flow | Clicking "מיקום נוכחי" and denying permission shows Hebrew message; manual alternatives remain usable. |
| Unresolved destination blocked | Typing text without selecting autocomplete suggestion, then submitting, shows validation error; API not called. |
| Budget 0 behavior | Entering `0` in budget field: only free lots shown; `unknownCost` lots in separate section or excluded. |
| Top 3 limit | With 5 lots returned, only 3 `LotCard` / `RecommendedLotCard` elements rendered. |
| Single-source search | Selecting "ציבורית" hides listings section; selecting "פרטית" hides lots section. |
| Stale data warning | Lot with `is_stale: true` shows amber warning in its card. |
| Map/list sync | Clicking map marker selects matching card; clicking card highlights matching marker. |
| Partial failure | One API failing while other succeeds: warning shown, successful results rendered. |

## Appeals screen (NEXT-037, NEXT-038, NEXT-043)

| Test | Pass criteria |
|---|---|
| File type validation | Uploading `.txt` or `.docx` shows error; JPG/PNG/PDF accepted. |
| Upload progress | Progress indicator visible during upload (not just text "מעלה..."). |
| Required field highlighting | Fields with `value: null` on required fields (ticket_number, authority, violation_date, violation_reason) have visible highlight. |
| Uncertain field badge | Fields with `uncertain: true` show "לא ודאי, בדוק" badge. |
| Cancel confirmation dialog | Clicking cancel shows React dialog (not `window.confirm`), requires confirmation. |
| Copy draft | "העתק ערעור" button copies draft text to clipboard; toast or confirmation shown. |
| No auto-submit | No button automatically sends appeal to any authority; only autofill instructions shown. |
| Duplicate upload | Uploading same file hash as existing appeal opens that appeal without creating duplicate. |

## Routines (NEXT-031, NEXT-033)

| Test | Pass criteria |
|---|---|
| Today's suggestion | Routine for today's day-of-week within 90min window shows suggestion card. |
| Other day — no suggestion | Routine for different day-of-week shows no suggestion card. |
| Suggestion pre-fill | Clicking suggestion action sets destination, departure and runs search. |
| Busy guard | Cannot trigger second search while first is in progress. |

## Technical contracts

| Test | Pass criteria |
|---|---|
| `vehicle_type` forwarded | Default `"car"` forwarded to both APIs even without vehicle selector. |
| Exit after arrival | Submitting with `exitAt <= arrivalAt` shows error, no API call. |
| UTC transmission | All `at`, `start_at`, `end_at` params are UTC ISO-8601 strings. |
| Asia/Jerusalem display | Arrival/departure times shown in Jerusalem local time (verify UTC offset). |
