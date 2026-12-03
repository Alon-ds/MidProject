"""Descriptive data-quality analysis of observation exports (real or synthetic).

Counts only; nothing here estimates model accuracy.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from services.prediction_service.tournament import (
    HORIZONS_MINUTES,
    TARGET_TOLERANCE_SECONDS,
    TIMEZONE,
    normalize,
)

KNOWN = ("AVAILABLE", "LIMITED", "FULL", "CLOSED")
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _unchanged_after(known: pd.DataFrame, minutes: int) -> dict[str, float | int | None]:
    """How often a lot's known state is the same ``minutes`` later (gaps give no pair)."""
    left = known.assign(arrival=known["observed_at"] + pd.Timedelta(minutes=minutes))
    right = known[["lot_id", "observed_at", "status"]].rename(
        columns={"observed_at": "later_at", "status": "later"}
    )
    joined = pd.merge_asof(
        left.sort_values("arrival"),
        right.sort_values("later_at"),
        left_on="arrival",
        right_on="later_at",
        by="lot_id",
        direction="nearest",
        tolerance=pd.Timedelta(seconds=TARGET_TOLERANCE_SECONDS),
    )
    joined = joined[joined["later_at"] > joined["observed_at"]]
    if joined.empty:
        return {"pairs": 0, "share": None}
    changed = joined[joined["status"] != joined["later"]]
    return {"pairs": len(joined), "share": round(1 - len(changed) / len(joined), 4)}


def analyze(
    df: pd.DataFrame,
    poll_seconds: int = 120,
    max_transition_minutes: int = 15,
    min_known: int = 100,
) -> dict[str, Any]:
    """Summarize raw observation rows (lot_id, observed_at, fetched_at, status)."""
    raw = df[df["status"].fillna("") != ""]
    observed = pd.to_datetime(raw["observed_at"], utc=True, format="ISO8601")
    fetched = pd.to_datetime(raw["fetched_at"], utc=True, format="ISO8601")
    keyed = pd.DataFrame({"lot_id": raw["lot_id"], "at": observed, "status": raw["status"]})
    per_key = keyed.groupby(["lot_id", "at"])["status"].nunique()

    poll_slots = pd.Series(fetched.dt.floor(f"{poll_seconds}s").unique()).sort_values()
    expected = int((poll_slots.iat[-1] - poll_slots.iat[0]).total_seconds() // poll_seconds) + 1
    gaps = poll_slots.diff().dt.total_seconds().dropna()

    obs = normalize(df)
    local = obs["observed_at"].dt.tz_convert(TIMEZONE)
    known = obs[obs["status"].isin(KNOWN)]
    known_per_lot = known.groupby("lot_id").size()
    previous = obs.groupby("lot_id")[["observed_at", "status"]].shift(1)
    close = (obs["observed_at"] - previous["observed_at"]) <= pd.Timedelta(
        minutes=max_transition_minutes
    )
    moved = close & obs["status"].isin(KNOWN) & previous["status"].isin(KNOWN)
    moved &= obs["status"] != previous["status"]
    pairs = previous.loc[moved, "status"] + ">" + obs.loc[moved, "status"]
    age = (fetched - observed).dt.total_seconds()
    by_weekday = local.dt.day_name().value_counts()

    return {
        "rows": len(raw),
        "rows_without_observation": len(df) - len(raw),
        "unique_observations": int(len(per_key)),
        "duplicate_rows": int(len(raw) - len(per_key)),
        "conflicting_keys": int((per_key > 1).sum()),
        "period": {
            "observed_min": observed.min().isoformat(),
            "observed_max": observed.max().isoformat(),
            "local_dates": int(local.dt.date.nunique()),
        },
        "polls": {
            "observed": int(len(poll_slots)),
            "expected": expected,
            "missing": expected - int(len(poll_slots)),
            "max_gap_minutes": float(gaps.max() / 60) if len(gaps) else 0.0,
        },
        "status_share_of_unique": {
            k: round(float(v), 4)
            for k, v in obs["status"].value_counts(normalize=True).sort_index().items()
        },
        "lots": int(obs["lot_id"].nunique()),
        "lots_without_known_status": int(obs["lot_id"].nunique() - known["lot_id"].nunique()),
        "eligible_lots": int((known_per_lot >= min_known).sum()),
        "known_observations_per_lot": {
            "min": int(known_per_lot.min()) if len(known_per_lot) else 0,
            "median": float(known_per_lot.median()) if len(known_per_lot) else 0.0,
            "max": int(known_per_lot.max()) if len(known_per_lot) else 0,
        },
        "known_by_local_hour": {
            str(k): int(v)
            for k, v in known["observed_at"]
            .dt.tz_convert(TIMEZONE)
            .dt.hour.value_counts()
            .sort_index()
            .items()
        },
        "observations_by_weekday": {d: int(by_weekday[d]) for d in WEEKDAYS if d in by_weekday},
        "weekdays_missing": [d for d in WEEKDAYS if d not in by_weekday],
        "transitions": {k: int(v) for k, v in pairs.value_counts().sort_index().items()},
        "state_unchanged_after": {str(h): _unchanged_after(known, h) for h in HORIZONS_MINUTES},
        "age_at_fetch_seconds": {
            "median": float(age.median()),
            "p90": float(age.quantile(0.9)),
            "max": float(age.max()),
        },
        "observed_after_fetched": int((age < 0).sum()),
    }
