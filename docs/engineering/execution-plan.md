# Smart Parking Ranking V2 — Execution Plan

**Branch:** `codex/smart-parking-ranking-v2`
**Date:** 2026-12-02
**Spec:** `docs/superpowers/plans/2026-12-02-pr1-smart-search-ui-and-contracts.md`

---

## Completed Tasks

### Phase 1 — Engineering Stabilization

| Task | Status | Commit / PR | Notes |
|------|--------|-------------|-------|
| RANK-002: PR #54 frontend test fixes | ✅ Done | `5f4976a`, PR #54 | jsdom `isSecureContext=false` mock, `maximumAge` assertion, stale `getCurrentPosition` count |
| RANK-004: Pricing remediation (PR #53) | ✅ Done | `86d0ac9`, PR #55 | PRICE-005/010/011/014/017 |

### Phase 2 — Candidate Selection

| Task | Status | Commit | Notes |
|------|--------|--------|-------|
| RANK-005: Architecture inspection | ✅ Done | — | Reviewed ranking.py, lots.py, navigation_provider.py, LotCard.tsx |
| RANK-006: Search Contract V2 | ✅ Done | `8f209c2` | `services/shared/schemas/search_v2.py` |
| RANK-007: Hard constraints | ✅ Done | `8f209c2` | `ranking_v2.apply_hard_constraints()` — closed lots, budget, unknown-price pass-through |
| RANK-008: Candidate shortlisting | ✅ Done | `8f209c2` | `SHORTLIST_CAP=10`, sorted by distance before routing |

### Phase 3 — Navigation

| Task | Status | Commit | Notes |
|------|--------|--------|-------|
| RANK-009: Driving ETA per lot | ✅ Done | `8f209c2` | Reuses existing `driving_eta()` per shortlisted lot |
| RANK-010: Walking routes | ✅ Done | `8f209c2` | `walking_eta()` added to `navigation_provider.py` using TravelMode=Pedestrian |
| RANK-011: Total journey time | ✅ Done | `8f209c2` | `parking_arrival_at` and `destination_arrival_at` in `RecommendedLotSchema` |
| RANK-012: Route request efficiency | ✅ Done | `8f209c2` | `routing_enabled` flag (default true), `SHORTLIST_CAP=10`, `asyncio.gather` concurrent requests |

### Phase 4 — Price and Availability

| Task | Status | Commit | Notes |
|------|--------|--------|-------|
| RANK-013: Pricing integration | ✅ Done | `8f209c2` | `calculate_price()` called per candidate; GIS tariffs remain `unavailable` (no verified registry) |
| RANK-014: Max price filtering | ✅ Done | `8f209c2` | Applied after pricing, against total cost — not hourly rate |
| RANK-015: Availability evidence | ✅ Done | `8f209c2` | `AvailabilityEvidenceSchema` with tier, source, stale, freshness, confidence |
| RANK-016: Prediction integration boundary | ✅ Done | — | Forecasts pass through with `FORECAST_CONFIDENCE_FACTOR=0.8` discount; `source="forecast"` surfaced in limitations |

### Phase 5 — Smart Ranking Engine

| Task | Status | Commit | Notes |
|------|--------|--------|-------|
| RANK-017: Ranking architecture | ✅ Done | `8f209c2` | `services/public_lots_service/services/ranking_v2.py` |
| RANK-018: Configurable weights | ✅ Done | `8f209c2` | W_AVAILABILITY=0.30, W_PRICE=0.25, W_DRIVE=0.20, W_WALK=0.15, W_DISTANCE=0.10. Sum validated at import. Labelled experimental. |
| RANK-019: Missing-data policy | ✅ Done | `8f209c2` | MISSING_SCORE=0.5 (neutral). Missing fields listed in `ScoredCandidate.missing`. |
| RANK-020: Recommendation explanations | ✅ Done | `8f209c2` | `RankingExplanationSchema` with component scores, reasons, missing, limitations per recommendation |

### Phase 6 — User Experience

| Task | Status | Commit | Notes |
|------|--------|--------|-------|
| RANK-021: Parking result cards | ✅ Done | `0a62678` | `RecommendedLotCard.tsx` — name, status, drive/walk time, cost, distance, reasons, limitations |
| RANK-022: Search controls | ⬜ Not started | — | Stale-response guard already exists in SearchPage via `routeRequestRef` |
| RANK-023: Degraded operation | ✅ Done (server) | `8f209c2` | All providers return explicit unavailable; `degradation_messages[]` in response |

---

## Test Results

| Suite | Count | Result |
|-------|-------|--------|
| `test_ranking_v2.py` | 17 | ✅ All pass |
| `test_pricing.py` (PR #55) | 17 | ✅ All pass |
| Frontend vitest (this branch) | 96 | ✅ All pass |
| TypeScript compile | — | ✅ No errors |
| ruff check + format | — | ✅ Clean |
| mypy (changed files) | — | ✅ Clean |

---

## Remaining Blockers

| Item | Detail |
|------|--------|
| SearchPage V2 wiring | `SearchPage.tsx` calls `lotsApi.search()` (V1). The `lotsApi.searchV2()` method and `RecommendedLotCard` are built but not connected. Requires RANK-022 integration work and decision on whether to add V2 panel alongside or replace V1 results. |
| Map-selected origin | Not implemented. Requires a map component (Leaflet/MapLibre). |
| IP geolocation | Not implemented. No code or tests exist. |
| Address geocoding | Currently a curated list of 7 Tel Aviv landmarks. Full geocoding requires Amazon Location Places API. |
| Verified tariff registry | GIS tariffs are unverified; pricing always returns `unavailable`. An authoritative registry must supply verified tariff data before exact prices can be shown. |
| Walking ETA live test | `walking_eta()` uses Amazon Location TravelMode=Pedestrian. Not integration-tested (no live AWS in CI). |
| PR merges | Per two-agent workflow, PRs #54 and #55 need independent review before merge. |

---

## Performance Measurements

- Shortlist cap: 10 candidates
- Concurrent routing: `asyncio.gather()` — all shortlisted lots in parallel
- Route provider timeouts: 3s connect, 5s read, 1 retry
- Pricing: synchronous, O(n) with no I/O

---

## Open PRs

| PR | Branch | Status |
|----|--------|--------|
| #54 | `fix/geolocation-origin-fallback` | CI pending (test fixes pushed `5f4976a`) |
| #55 | `codex/pricing-api-fixes` | New, CI pending |
| New | `codex/smart-parking-ranking-v2` | Not yet pushed |

---

## Next Tasks

1. Connect `SearchPage.tsx` to `lotsApi.searchV2()` when origin is available (RANK-022)
2. Add `RecommendedLotCard` to the search results panel
3. Vitest for `RecommendedLotCard.tsx`
4. PERSONAL sprint: saved locations, preferences, smart routines
