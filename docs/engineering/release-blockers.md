# Release Blockers

Date: 2026-12-04
Branch: claude/advanced-engineering-sprint

## Critical (must resolve before merge)

1. **Code review required** — per workflow rules, the implementing agent (Claude)
   cannot review its own work. Codex or manual review required before merge.

2. **DB-dependent test verification** — 225 tests blocked on no PostgreSQL.
   Must pass after Docker is restored.

## Important (should resolve before wider exposure)

3. **JWT issuer/audience fields** — tokens have no iss/aud claims. Acceptable
   for MVP per CLAUDE.md but tighten before wider exposure.

4. **Forecast rebuild performance** — `refresh_real_stats` does full 90-day
   reload every 2 minutes. Move toward incremental builds.

5. **Lot search scalability** — in-memory distance computation and per-lot
   queries work at 94 lots. Geo math and batch queries needed for growth.

## Owner Decisions Needed

6. **OCR engine choice** (DF-075/076) — Add PaddleOCR Hebrew / HeOCR as
   ensemble engines, or stay with Claude Vision only?

7. **Prediction activation** — All prediction infrastructure is built but
   production inference is disabled. When to enable?

8. **Preference profiles UI** — Ranking profiles are implemented server-side.
   Frontend profile selector not yet built.

## Not Blocking

- Langfuse 401 — observability export credential issue, non-critical
- Trip/ParkingOutcome models unused — planned future tables, leave in place
