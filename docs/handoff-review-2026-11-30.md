# Handoff review: 2026-11-30

## Repository reconciliation

Fetched origin/main at 916a7ee. It includes MVP PR #3, CV PR #5,
and appeals PR #4. All six services are present locally after switching to
fix/handoff-production-gaps. Existing uncommitted GIS metadata work was
preserved and applied to this branch. The preservation stash is retained.

The handoff's Linux workspace path does not apply to this Mac checkout.
The canonical GIS client is services/public_lots_service/services/gis_client.py.
Appeals autofill uses services/appeals_service/services/autofill.py and
scripts/appeal_autofill.py; playwright_handler.py does not exist.

## Changes

- Integrated GIS metadata persistence with the CV capacity model.
- Kept camera-configured capacity and status protected during GIS ingestion.
- Removed duplicate capacity declarations introduced by combining local changes.
- Rebased the new metadata migration onto d4e5f6a7b8c9; capacity already exists
  in the CV migration and is not created twice.
- Added validated YOLO_CONFIDENCE configuration, default 0.45, and wired it
  into the production detector factory. Values outside [0, 1] and NaN fail validation.
- Preserved existing local PostgreSQL port mapping to 5433.
- Preserved provider observation time separately from fetch time and reject invalid,
  zero, stale, or future provider timestamps as live availability.
- Preserved raw day, night, and daily tariff text without guessing a numeric price.
- Added a two-minute local GIS poller and forecast aggregation based only on
  repeated real observations. Synthetic parking history and sample fallbacks were removed.
- Completed verified Google identity checks and frontend session replacement,
  logout, cross-tab synchronization, and `/auth/me` refresh behavior.
- Converted repository text to English-only source. Localized UI values remain
  available through Unicode escapes, while runtime provider data is stored verbatim.
- Added and validated project-local live-data and authentication skills.

## Live GIS evidence

Queried the official layer 970 endpoint on 2026-11-30 with outSR=4326.
The first record confirmed code_achoza, shem_chenyon, ktovet,
status_chenyon, tr_status_chenyon, mispar_mekomot_bchenyon,
taarif_yom, taarif_layla, taarif_yomi, hearot_taarif, and
chalon_zman_chenyon_patoach.

A full status query returned 94 records without a transfer-limit flag:

| Source meaning | Count | Application status |
| --- | ---: | --- |
| Available | 42 | AVAILABLE |
| Limited | 3 | LIMITED |
| Full | 2 | FULL |
| Closed | 1 | CLOSED |
| Active / operational | 45 | UNKNOWN |
| Blank | 1 | UNKNOWN |

Operational status must not be interpreted as parking availability.
These counts are a point-in-time observation, not an update-frequency guarantee.

## Live appeals evidence

The public municipal information page is accessible and links to
https://parking.tel-aviv.gov.il/ParkingReports?reportType=cancel.
The cancellation application returns a JavaScript application shell.
Form field labels have not been verified in a rendered browser session;
verified_fields remains false. No submission was performed.

## Verification

- Full backend suite: 348 passed, 7 skipped, 17 dependency deprecation warnings.
- Ruff: passed.
- Mypy: passed for 96 source files.
- Alembic: one head, f6a7b8c9d0e1.
- Full migration upgrade on a separate empty PostgreSQL 16 / pgvector database: passed.
- Alembic model drift check: no new upgrade operations detected.
- Frontend: 56 passed; lint and production build passed.
- Docker Compose configuration: passed using `.env.example`.
- Repository English-only scan: zero Hebrew code points in tracked source and documentation.
- Live protected ingest: 94 lots upserted and 94 snapshots created.
- Live API/DB equality: passed for identity, status, observation/fetch timestamps,
  address, capacity, opening hours, and raw tariffs.
- Both project-local skills passed the skill validator.
- Node 25.4 initially caused four API client failures through its experimental
  global localStorage. Running with NODE_OPTIONS=--no-experimental-webstorage
  restored jsdom storage and all 46 tests passed. Production code was unchanged.
- npm ci previously reported dependency vulnerabilities. Dependency remediation
  remains a separate upgrade task because it can introduce breaking changes.

## Remaining work, in priority order

1. Let the poller collect at least three distinct real observations for the same
   lot, local weekday, and hour before expecting forecast bins to appear.
2. Verify live appeals field labels in a rendered browser while retaining manual submission.
3. Audit existing payment and hold lifecycle implementations before adding endpoints;
   the handoff's missing-feature list is not itself proof of an absent feature.
4. Extend AI node tests, booking interval properties, hold-expiry integration,
   notification delivery, and authenticated admin reporting according to the PRD.
5. Review all six service health endpoints and AI rate limiting.
6. Run credential-gated AI tests and camera-backed CV evaluation separately.
