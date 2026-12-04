# Parking Prediction Research Report — December 2026

Branch: `codex/advanced-prediction-research-v2`

## Summary

This report documents the DS-001 through DS-040 research sprint.
All results use synthetic data only. No production model is activated.
Synthetic and real datasets are strictly separated throughout.

---

## DS-001: Repository Audit Findings

### Infrastructure state before this sprint

| File | Lines | Status |
|---|---|---|
| `research.py` | 146 | Synthetic-only tournament; `synthetic_only=True` guard already present |
| `pipeline.py` | 195 | Deduplication order-dependent; temporal coverage denominator wrong |
| `features.py` | 126 | Hebrew status → binary label; stale check; cyclic hour |
| `validation.py` | 95 | Release gate fail-closed; `synthetic_only=False` required |
| `context.py` | 57 | Event pressure; point-in-time selection correct |
| `sources.py` | 40 | GIS layer registry with HebCal; no activations |
| `collector.py` | 79 | Read-only provider probes; no DB writes |
| `export_occupancy.py` | 132 | Read-only CSV+manifest export; correct |

### Issues found

| ID | File | Issue | Fix |
|---|---|---|---|
| DS-006 | `pipeline.py` | `deduplicate()` kept first row on conflict (order-dependent) | Quarantine all conflicting rows; return `(kept, quarantined)` |
| DS-007 | `pipeline.py` | Coverage fraction denominator = received observations (not expected) | Denominator = expected slots from collection schedule |
| DS-008 | `pipeline.py` | No distinction between source outage and missing observation | Added `outage_gaps` counter; threshold = 3× collection interval |
| DS-004 | `pipeline.py` | `validate_all()` returned error strings (not counts) | Returns `(valid, rejected_future, rejected_invalid)` integer counts |
| API | `pipeline.py` | `RawObservation.fetched_at` required positionally | Made optional with `__post_init__` default |

---

## DS-002 / DS-003: Real Data Export

**Status:** Infrastructure complete; real export requires a live database connection.

`scripts/export_occupancy.py` produces:
- Deterministic gzip CSV with 8 fields (id, lot_id, observed_at, fetched_at, status, confidence, source, free_spots)
- JSON manifest with row_count, sha256, and provenance fields
- `mutates_database: false` hardcoded in every manifest

---

## DS-004 through DS-010: Data Quality Infrastructure

All implemented in `services/prediction_service/pipeline.py`.

### DS-005: Status semantics

| GIS status | Hebrew | Binary label |
|---|---|---|
| AVAILABLE / פנוי | Vacant | 1 (available) |
| LIMITED / מעט | Few spaces | 1 (available) |
| FULL / מלא | Full | 0 (unavailable) |
| CLOSED / סגור | Closed | None (exclude) |
| UNKNOWN / פעיל | Active/unknown | None (exclude) |

### DS-006: Deterministic deduplication

Policy: conflicting statuses for the same provider snapshot (same lot, observed_at, source, gis_timestamp) quarantine ALL rows. No winner selection. Exact duplicates are collapsed to one copy.

### DS-007: Temporal coverage correction

Expected collection slots = `(window_end - window_start) / 120s × n_lots`.
`schedule_coverage_fraction` = received unique slots / expected slots.
Prior calculation used received-observation count as denominator, understating outages.

### DS-008: Outage analysis

An outage gap = consecutive observation gap > 3× collection interval (> 6 min) per lot.
`AuditReport.outage_gaps` counts these; `max_gap_seconds` records the worst case.

### DS-009: Lot eligibility

Lots are eligible if they have at least one non-UNKNOWN, non-excluded observation.
Consistently-full lots remain eligible (they provide FULL→AVAILABLE transitions for training).
Never hardcoded.

### DS-010: Data quality report (new fields in AuditReport)

New fields: `exact_duplicate_observations`, `quarantined_observations`,
`expected_collection_slots`, `schedule_coverage_fraction`, `outage_gaps`,
`max_gap_seconds`, `status_counts`.

---

## DS-011 / DS-012: Urban Intelligence — Calendar Features

Implemented in `services/prediction_service/calendar.py`.

### DS-011: Local calendar features

| Feature | Description |
|---|---|
| `hour`, `hour_sin`, `hour_cos` | Hour in Jerusalem local time (cyclic-encoded) |
| `weekday` | Python Mon=0 … Sun=6 (Sunday is a workday in Israel) |
| `is_friday` | Erev Shabbat — commercial demand shifts before 13:00 |
| `is_saturday` | Shabbat — most commercial lots closed or reduced |
| `is_shabbat_approach` | Friday 12:00+ in Jerusalem |
| `is_post_shabbat` | Saturday 20:00+ — demand spike as Shabbat ends |
| `is_business_hours` | 08:00–21:00 Sun–Thu, 08:00–13:00 Fri; closed Sat |

### DS-012: Israeli holidays (HebCal)

`parse_hebcal_json()` parses the HebCal v2 JSON response (category=holiday items).
Returns `(holiday_dates, holiday_eve_dates)` as frozen sets of `date` objects.
Eve dates = day before holiday (Friday-like demand pattern).
`hebcal_url(year)` returns the read-only API URL — no authentication required.

---

## DS-016 through DS-023: Synthetic City Lab

Implemented in `services/prediction_service/synthetic.py`.

### DS-016: Existing generator inspection

`research.py::generate()` produces 12 lots × 24 hours × 120 days = 34,560 rows.
Day-based simulation at 1-hour granularity. No temporal autocorrelation.

### DS-017: Empirical calibration

`LotProfile` dataclass holds per-zone availability statistics.
`calibrate_profiles_from_real()` derives profiles from real observations when available.
Three default zones: `nightlife`, `office`, `culture` with calibrated transition rates.

### DS-018: First-order Markov simulation

`markov_lot()`: per-step transition probabilities scaled by peak/off-peak context.
Peak transitions: `p(available→full) = 0.08–0.20`, `p(full→available) = 0.08–0.22`.

### DS-019: Semi-Markov simulation

`semi_markov_lot()`: explicit sojourn times drawn from Exponential(mean = 25 min).
Preserves temporal autocorrelation better than per-step Markov.

### DS-020: Block bootstrap

`block_bootstrap()`: circular block bootstrap preserving temporal autocorrelation.
Block size configurable; circular wrapping prevents edge effects.

### DS-021: Scenario generator

`generate_scenario()`: named scenarios — `baseline`, `peak_event`, `off_peak`, `shabbat`, `holiday`.

### DS-022: Research dataset assembly

`generate_research_dataset()`: reproducible datasets with:
- Full provenance manifest (seed, method, sha256, row_count, generated_at)
- 30-day and 90-day convenience functions
- Support for Markov and semi-Markov simulation methods

### DS-023: Quality checks

`evaluate_synthetic_quality()` checks: no nulls, binary labels, no degenerate lots,
availability fraction in [0.10, 0.95], positive AR(1) autocorrelation, required columns.

---

## DS-024 through DS-028: Forecasting Data Engineering

Implemented in `services/prediction_service/forecast.py`.

### DS-024: Prediction target

Binary availability N minutes in the future. `target=1` = lot will be available.
Derived from categorical GIS status (not measured occupancy). Never a continuous value.

### DS-025: Forecast horizons

Horizons: 15, 30, 60, 120 minutes. All verified to produce non-empty datasets on
3-day synthetic data.

### DS-026: Point-in-time dataset construction

`build_horizon_targets()`: shifts the availability column forward per lot, drops rows
where the future window falls outside the dataset. No future leakage.

### DS-027: Feature engineering

`build_features()` adds: `is_friday`, `is_saturday`, `is_shabbat_approach`, `is_holiday`,
`is_holiday_eve`, `current_available` (last known status), `neighbor_pressure` (lagged
zone mean, causal). All features use only information available at prediction issue time.

### DS-028: Chronological splits

`chronological_split()` in `pipeline.py`: 70/15/7.5/7.5 split by time ordering.
Never shuffles. Train timestamp always precedes validation timestamp.

---

## DS-029 through DS-035: Model Tournament

All models implemented in `forecast.py::run_tournament()`.

| Model | DS task | Notes |
|---|---|---|
| Persistence | DS-029 | `P(available at t+h) = current_available` |
| Seasonal mean | DS-030 | `mean(available)` by `(lot_id, weekday, hour)` |
| Markov | DS-031 | Per-lot transition matrix; matrix exponentiation for multi-step |
| Logistic regression | DS-032 | Balanced class weights; isotonic calibration cv=2 |
| Random forest | DS-033 | 100 estimators; isotonic calibration cv=2 |
| HGB | DS-034 | 20 iterations; isotonic calibration cv=2 |

---

## DS-036 through DS-038: Scientific Evaluation

### Metrics implemented

| Metric | Function |
|---|---|
| Brier score | `brier_score_loss(y, probs)` |
| Log loss | `log_loss(y, clip(probs, 1e-7, 1-1e-7))` |
| PR-AUC | `average_precision_score(y, probs)` |
| Calibration error (ECE) | `calibration_error(y, probs, n_bins=10)` |
| Baseline improvement ratio | `brier_model / brier_seasonal_mean` |

### DS-038: Feature ablation

`ablation_study()` compares HGB trained on:
- `temporal_only`: hour_sin, hour_cos, hour, weekday, is_friday, is_saturday, current_available
- `full`: all features including holiday, event, neighbor_pressure

---

## DS-039: Release Gate

`validation.py::release_gate()` requires ALL of:
- `synthetic_only is False` — real data required; synthetic-only results permanently blocked
- `chronological_holdout is True` — no shuffled splits
- `independent_review is True` — human review before production
- `0.15 ≤ baseline_improvement ≤ 1.0` — model must beat seasonal mean (but not suspiciously perfectly)
- `calibration_verified is True`
- `training_weekdays_covered == 7` — full week coverage
- `training_days_covered ≥ 28` — minimum 4 weeks
- `0.70 ≤ hourly_coverage_fraction ≤ 1.0` — 70% slot coverage

**Current status: gate blocked.** All tournament results carry `synthetic_only=True`
and cannot activate production predictions.

---

## DS-040: Verification Summary

| Scope | Tests | Status |
|---|---|---|
| Pipeline v2 (DS-004–DS-010, DS-028) | 24 | All pass |
| Calendar features (DS-011–DS-012) | 20 | All pass |
| Synthetic lab (DS-016–DS-023) | 22 | All pass |
| Forecasting pipeline (DS-024–DS-040) | 28 | All pass |
| Existing prediction tests (preserved) | 82 | All pass |
| **Total** | **176** | **All pass** |

Ruff format, ruff check, and mypy: all clean.

## Scope restrictions respected

- No Computer Vision features or camera-derived inputs
- No weather features
- No production model activation
- No cloud deployment
- No destructive database operations
- No fabricated research results
- Synthetic and real datasets remain strictly separate
- Historical observations preserved (export is read-only)

## Temporal integrity follow-up, 2026-12-04

The tournament requires explicit timezone-aware observation and fetch times. Rows
with missing or invalid clocks, or an observation later than its fetch, stay out of
examples. Targets carry both their observation and fetch times. A training,
validation, or calibration row enters its partition only if its target reached
the collector before that partition's cutoff. The timeline used for partitioning
comes from issue opportunities, including times without resolved labels.

New synthetic research data records a fixed 20-second simulated fetch delay and
stores it in the manifest. Historical experiments above used an earlier temporal
protocol. Their negative findings remain part of the record. The timed revision
passed the offline forecast test suite. No revised claim about live quality or
production readiness has been made.
