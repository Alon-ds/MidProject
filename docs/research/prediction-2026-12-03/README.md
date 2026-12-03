# Parking availability prediction research, 2026-12-03 (CX-R23 to CX-R30)

Status: offline research. No model is saved, registered or activated. No weather and no
camera-derived features are used. Nothing here is a real-world accuracy claim.
These commits have not had an independent review.

## 1. Protocol corrections (R23, R25, R27)

Findings against the previous `run_tournament`, all fixed and covered by
`tests/prediction_service/test_tournament_protocol.py`:

| Earlier behaviour | Now |
|---|---|
| Split by row position on data concatenated per lot, so not chronological | Split by issue time, 120 minute embargo, target may not cross a boundary |
| Validation and calibration partitions unused | Validation selects, calibration fits sigmoid calibrators, holdout only reports |
| Best model and ablation chosen on holdout | Both use validation |
| Target taken by row shift | Matched by timestamp within +/-150 s; gaps give no label |
| Neighbor pressure backfilled with the lot's full-series mean | Strictly lagged, neutral when unknown |
| Internal random calibration folds; baselines uncalibrated | Every candidate calibrated on the same chronological partition |
| Caller could pass `synthetic_only=False` | Derived from rows; anything not marked `real_gis` is synthetic or unknown |
| `baseline_improvement` was a ratio (about 0.98 for a 2% gain) | Removed Brier fraction, so the 15% release gate means 15% |

Residual limitation: provenance is derived from a column in the input file. Someone who
edits a file can mislabel it. Reports therefore keep `calibration_verified=false` and
`independent_review=false`, and the release gate stays closed.

Not done: the older `build_features` / `ablation_study` helpers remain for their existing
callers; the tournament does not use them.

## 2. Synthetic 90 day experiment (R24, R26)

Input: `j4p-synthetic-aggregate-v1`, 2,435,352 rows, SHA-256
`701b2cf70de9bbcf670f8ea79eb511bf2d41037afe870fa6c40895c625c130c1` (not committed).
Hourly issue stride. Partitions are about 45/15/15/15 days. Full report with periods,
hashes, log loss, PR-AUC, calibration error and latency:
`synthetic-90d-tournament.json`. Two runs on the same machine gave identical dataset
hashes, artifact hashes and Brier scores.

```
python -m scripts.run_prediction_experiment <observations.csv.gz> <report.json>
```

Holdout Brier score, calibrated (lower is better):

| Model | 15 m | 30 m | 60 m | 120 m |
|---|---|---|---|---|
| Persistence | .050651 | .068836 | .077514 | .080972 |
| Persistence, uncalibrated | .062127 | .096705 | .125054 | .143294 |
| Seasonal baseline | .077771 | .078318 | .077172 | .077160 |
| Markov | .049817 | .067160 | .074461 | .076979 |
| Logistic regression | .050605 | .068240 | .075683 | .079004 |
| Random forest (selected on validation) | .049990 | .066994 | .074654 | .077647 |
| Histogram gradient boosting | .050053 | .067027 | .074712 | .077730 |
| Selected model vs calibrated Markov | -0.35% | +0.25% | -0.26% | -0.87% |
| Selected model vs uncalibrated persistence | +19.5% | +30.7% | +40.3% | +45.8% |

Selected model against the calibrated Markov baseline:

| Horizon | Log loss (RF / Markov) | PR-AUC of FULL | Calibration error | False availability | ms per 1000 rows |
|---|---|---|---|---|---|
| 15 | .1852 / .1873 | .549 / .564 | .0050 / .0027 | .0350 / .0360 | 2.7 / 0.1 |
| 30 | .2385 / .2397 | .373 / .373 | .0044 / .0039 | .0755 / .0766 | 2.4 / 0.1 |
| 60 | .2657 / .2643 | .258 / .258 | .0048 / .0055 | .0904 / .0904 | 2.4 / 0.1 |
| 120 | .2772 / .2742 | .205 / .219 | .0084 / .0051 | .0906 / .0906 | 2.3 / 0.1 |

Coverage (share of issue slots with a fresh known state and a known target) is about 55%,
bounded by the 39 lots without any signal.

Reading:

* The learned models do **not** beat a calibrated per-lot Markov table. The release
  threshold of 15% is not approached at any horizon.
* Large gains over uncalibrated persistence come from calibration and should not be
  quoted as model skill.
* At 60 and 120 minutes the false-availability rate is about the base rate of FULL, so
  the models barely identify full lots that far ahead.
* An externally reported run on the same archive (PR #62 comment) gave lower HGB Brier
  scores (.049753 / .066042 / .072495 / .073746) and 1.8% to 6.6% gains over its
  baseline. That code is not in this repository and its numbers were **not reproduced**.
  A difference in lot-level features is a plausible, unverified explanation. Adding
  features now would be tuning against a holdout already seen; test that on a new
  holdout (for example a new generator seed or new real weeks).

## 3. Real GIS observations (R28, R29)

Exported from the local development database in a REPEATABLE READ, READ ONLY transaction
(`scripts/export_occupancy.py`, manifest in `real-export-manifest.json`). The raw file is
kept outside the repository. Aggregates: `data-quality-real-vs-synthetic.json`.

| Check | Result |
|---|---|
| Rows / unique lot observations | 90,334 / 21,426 |
| Duplicate rows (repeat polls of one provider timestamp) | 68,908; conflicting statuses: 0 |
| Period | 2026-11-30 to 2026-12-03 (4 local dates, none complete at both ends) |
| 2 minute poll slots present | 958 of 2,278; longest gap 988 minutes |
| Lots / lots never reporting a known status | 94 / 39 |
| Lots with at least 100 known observations | 55 |
| Weekdays present | Monday to Thursday only; no Friday, Saturday or Sunday |
| Holidays | None identified in the window by manual reading; HebCal was not queried |
| Hours | No known observation at 02:00 local; other hours uneven |
| UNKNOWN share of unique observations | 46% |
| Provider update spacing | Mostly 10 minutes |
| Age at fetch | median 325 s, p90 574 s, max 1,181 s |
| Observed after fetched | 0 rows |

Temporal leakage risks:

* Repeat polls must be removed before splitting, otherwise one observation lands on both
  sides of a boundary.
* Availability must be keyed on `fetched_at`; the provider timestamp is minutes older.
* The provider timestamp is a local wall clock encoded as an epoch. A wrong conversion
  would shift features by the UTC offset.
* With four days, any weekday or hour effect is confounded with the particular day.

Consequence: with a 10 minute provider cadence, the **15 minute horizon cannot be
evaluated** at +/-150 s (0 observation pairs). Either drop that horizon for real data or
define a different matching rule before looking at results.

Exploratory tournament (`real-exploratory-tournament.json`) only proves the pipeline runs
on real rows. 15 and 120 minutes could not form four partitions with labels. At 30 and 60
minutes validation holds 162 and 54 rows from a single evening, so model selection is
noise. `training_days_covered` is 2 and the release gate is closed. Do not quote these
scores.

## 4. Synthetic against real (R30)

| Property | Real (4 days) | Synthetic (90 days) | Standing |
|---|---|---|---|
| Status mix, unique observations (A / L / F / C / U) | .436 / .033 / .057 / .010 / .463 | .474 / .040 / .053 / .010 / .422 | Calibrated to an earlier audit marginal; close |
| Lots with no signal | 39 of 94 | 39 of 94 | Copied from the audit |
| State unchanged after 30 / 60 / 120 minutes | .919 / .897 / .862 | .809 / .749 / .722 | **Contradicted**: synthetic is far more volatile |
| Direct AVAILABLE/FULL changes vs LIMITED/FULL changes | 84 vs 276 | 28,677 vs 5,444 | **Contradicted**: real lots mostly pass through LIMITED |
| Poll completeness | 42% of slots | 99.9% | **Contradicted** |
| Observation cadence and delay | 10 min, median age 325 s | 5 min, fixed 20 s | **Contradicted** |
| Weekend, holiday, event, road closure, outage effects | Not observed | Assumed | Hypothetical |
| Zones, spatial correlation, per-lot demand profiles | Not measured | Assumed | Hypothetical |

The real window is short and gap-ridden, so even the empirical column is provisional.

## 5. Blockers and next steps

1. At least 28 days of real observations covering all seven weekdays (the release gate
   minimum). Today there are 4 partial days. Collection continuity is the first problem.
2. Rebuild the generator from real deduplicated sequences: persistence, LIMITED-mediated
   transitions, 10 minute cadence and outages.
3. Decide the real-data horizon set before the next evaluation.
4. Independent review of this protocol and code.
