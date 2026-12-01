# Context-aware demand forecasting experiment

This is an offline prototype, not a production availability source or a trained ML model.
Do not route it to lot search, the assistant, or the UI until independent validation and
approval. The existing live/forecast/unknown behavior is unchanged.

## Cold start

Use explicit, versioned hypotheses for a relative occupancy index (0 to 1), not a probability
that a space is free. Inputs: verified lot ID and area classification, arrival timestamp,
Israel calendar type (regular day, named holiday, named eve, Yom Kippur, school break or
unknown), and optional forecast hourly precipitation in mm. Local Friday and Saturday are
handled separately. The beach hypothesis reduces the index for rain; other area types do
not receive unsupported rain adjustments. No generic prior is emitted for unknown area,
unknown calendar or Yom Kippur. Missing weather is disclosed.

The coefficients are illustrative and require validation. A holiday code and calendar kind
are supplied by the caller; this prototype does not yet obtain a holiday calendar or weather
forecast. No synthetic records are stored as actual parking observations.

## Historical shrinkage

Match the same lot, day type, local hour, weekday for ordinary days and school breaks,
named holiday where applicable, and beach rain category. Use only real provider records
available at the prediction issue time, from the last 90 days. Deduplicate by observation
time, use the latest eligible correction, discard unknown/closed statuses, average within
each local date and give each date one vote. Require at least three independent dates.
The initial model uses (5 * prior + days * historical mean) / (5 + days). The weight 5 is
a provisional hyperparameter, not a trained coefficient. Output includes source and
evidence_days; it is not a confidence probability.

## Next stages (not implemented)

1. Verify holiday and weather provider contracts, licensing, freshness and failure behavior.
   Store time-of-issue and valid-time for weather forecasts. Distinguish official holidays,
   eves, school breaks and other special days; never infer closure from a generic holiday.
2. Curate verified lot-area metadata (including mixed-use locations). Collect actual demand
   labels, weather and calendar context, with source/version provenance. Keep aggregates
   over annual cycles, without retaining personal data. Do not invent missing history.
3. Evaluate against the existing weekday/hour baseline on forward-chaining date splits.
   Train CatBoost or a simple statistical alternative only when enough independent dates
   and representative labels exist. Compare MAE for ordinal index, class macro-F1 and
   calibration for separately defined availability probabilities. No random temporal split.
4. Decide whether to expose a distinct low-confidence contextual estimate in the API and UI,
   explicitly separated from observed occupancy, exact free-space counts and calibrated
   probabilities. Test unknown/closed status behavior, provider outages, stale forecasts,
   cold start, and ranking regression. Integrate only after the release gates are closed.

## Scope

No migrations, provider calls, API endpoints, production settings, ranking changes, or
trained model artifacts. The existing live-data skill invariants stay intact.
