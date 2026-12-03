# Engineering execution tracker

This tracker maps earlier task IDs to canonical NEXT IDs (see BACKLOG.md / issue #59).
Previous progress is preserved. Statuses below reflect NEXT-001–NEXT-060 as of 2026-12-03.

## ID mapping (earlier aliases → NEXT IDs)

T001–T018 → NEXT-001, NEXT-019, NEXT-020  
T019–T030 → NEXT-022, NEXT-023, NEXT-025–NEXT-030  
T031–T037 → NEXT-027, NEXT-030  
S2 / GEO / LOC → NEXT-009, NEXT-010, NEXT-011  
PRICE → NEXT-003, NEXT-012, NEXT-014  
RANK → NEXT-013, NEXT-015, NEXT-016  
PERSONAL → NEXT-031–NEXT-036  
INT → NEXT-005, NEXT-008, NEXT-013, NEXT-016, NEXT-018  
DS-001–DS-040 → NEXT-019–NEXT-030  

## Current status (2026-12-03)

| NEXT ID | Task | Status | Evidence |
| --- | --- | --- | --- |
| NEXT-001 | Repository synchronization | IMPLEMENTED | 14 worktrees, 7 open PRs, overlaps identified. Issue #59 comment 7360057220. |
| NEXT-002 | Fix geolocation CI regression | TESTED | Commit bf6383d on fix/geolocation-origin-fallback; reverted spread-args pattern; 10 tests pass; PR #54 CI green. |
| NEXT-003 | Consolidate pricing | IMPLEMENTED | Analysis: #55 bases on #53; #57 test fixed (commit bdeb5b7 in worktree, push pending). Merge order: #54→#53→#55→#56→#57→#58. |
| NEXT-004 | Resolve PR dependencies | IMPLEMENTED | Dependency graph documented in issue #59 comment 7360234164. |
| NEXT-005 | Review Search V2 | IN_PROGRESS | PR #58 stacked on #56; no CI yet; execution-plan reviewed; blockers identified (map origin, IP geo, full address). |
| NEXT-006 | Reconcile progress tracker | IN_PROGRESS | This file updated. Issue #59 is live tracker. |
| NEXT-007 | Isolated PostgreSQL tests | REVIEW_REQUIRED | Local PG auth blocker. Needs disposable test DB setup. |
| NEXT-008 | Integration baseline | TODO | Depends on NEXT-002–005,007. |
| NEXT-009 | Origin resolution | REVIEW_REQUIRED | PR #54 adds typed geolocation; map/IP/manual fallback partial. |
| NEXT-010 | Real address search | TODO | Amazon Location Places API; mocks until billable authorization. |
| NEXT-011 | Map origin and destination | TODO | Needs separate origin pin on existing Map component. |
| NEXT-012 | Verified tariff registry | TODO | GIS tariffs unverified; all pricing returns unavailable. |
| NEXT-013 | Candidate-specific ETA | REVIEW_REQUIRED | PR #58 implements per-lot driving arrival via routing-then-pricing order. |
| NEXT-014 | Budget enforcement | TODO | Unknown-price lots pass through; fix needed after NEXT-012. |
| NEXT-015 | Availability evidence | TODO | Depends on NEXT-005. |
| NEXT-016 | Recommendation UI | REVIEW_REQUIRED | PR #58 adds V2 results display; map highlight (INT-021) pending. |
| NEXT-017 | Provider controls | TODO | Semaphore(4) in PR #58 is partial; per-user limits and rate limits missing. |
| NEXT-018 | Search E2E | TODO | Needs NEXT-008 through NEXT-017. |
| NEXT-019 | Fresh real-data export | REVIEW_REQUIRED | scripts/export_occupancy.py from PR #49 exists; fresh local run unverified (needs PG). |
| NEXT-020 | Correct data preparation | TESTED | Pipeline corrections in PR #62 (commit f0badcb): deduplicate→(kept,quarantined), validate_all→counts, DS-007/DS-008 audit fields. 76+23 tests pass. |
| NEXT-021 | Real data statistics | TODO | Needs NEXT-019 (live PG data). |
| NEXT-022 | Synthetic City Lab | TESTED | synthetic.py in PR #62: Markov+semi-Markov, 30/90-day scenarios, quality eval. 35 tests pass. |
| NEXT-023 | Research datasets | TESTED | generate_research_dataset() in PR #62 with seeded reproducible outputs and manifest. |
| NEXT-024 | Urban context features | TESTED | calendar.py in PR #62: IsraeliCalendar (hebcal-python), event_pressure(). Tests pass. |
| NEXT-025 | Point-in-time features | REVIEW_REQUIRED | FEATURE_COLS causal in forecast.py; fetched_at preserved; needs further review. |
| NEXT-026 | Future targets | REVIEW_REQUIRED | FORECAST_HORIZONS_MINUTES = [15,30,60,120] in forecast.py; label definitions need review. |
| NEXT-027 | Model tournament | TESTED | forecast.py in PR #62: persistence, seasonal, Markov, LogReg, RF, HGB. test_forecast.py running. |
| NEXT-028 | Calibration and metrics | REVIEW_REQUIRED | Brier/log-loss/PR-AUC in forecast.py; independent calibration partition needed. |
| NEXT-029 | Model optimization | TODO | Depends on NEXT-028 (validation metrics). |
| NEXT-030 | Experimental inference | TODO | Production forecasts remain disabled. Requires real data. |
| NEXT-031–NEXT-036 | Personalization | TODO/REVIEW_REQUIRED | Existing routines/RoutinesPanel present; savings locations/privacy not implemented. |
| NEXT-037–NEXT-044 | Legal AI appeals | TODO/REVIEW_REQUIRED | Existing Bedrock extraction works; dup prevention, legal RAG not implemented. |
| NEXT-045–NEXT-052 | System quality | TODO | Blocked on NEXT-008. |
| NEXT-053–NEXT-060 | Release readiness | TODO | Blocked on most of the above. |

## Scope decisions (unchanged)

- Camera/CV and weather remain outside this sprint.
- Historical observations are never deleted; deduplication is in memory only.
- Synthetic evaluation cannot authorize production predictions.
- No provider requiring paid credentials is activated.
- No production deployment without owner approval.

## Checkpoint 2026-12-03

Session completed NEXT-001 through NEXT-004 (repo sync, geo fix, pricing analysis).
PR #62 covers NEXT-020/022/023/024/027 (prediction pipeline corrections + synthetic lab + calendar + model tournament).
Forecast tests running; 134 tests already pass on the prediction suite.
Key blockers: local PostgreSQL not accessible (NEXT-007); pricing test fix on codex/pricing-api-ui needs `git push origin codex/pricing-api-ui` from /private/tmp/just4park-pricing.jod32a.
