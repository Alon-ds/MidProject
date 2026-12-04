"""Synthetic parking dataset lab (DS-016 through DS-023).

Extends the basic generator in research.py with:
- DS-017: Empirical calibration from real observation statistics.
- DS-018: First-order Markov simulation (status transitions).
- DS-019: Semi-Markov simulation (sojourn time distributions).
- DS-020: Block bootstrap (preserves temporal autocorrelation).
- DS-021: Scenario generator (peak, off-peak, event-day, Shabbat).
- DS-022: Research dataset assembly (30-day, 90-day).
- DS-023: Quality checks for synthetic datasets.

Synthetic data must NEVER be mixed with real observations.
All functions return a provenance dict alongside the data.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# DS-017: Empirical calibration parameters
# ---------------------------------------------------------------------------


@dataclass
class LotProfile:
    """Per-lot availability statistics derived from real observations.

    When no real data is available, use DEFAULT_PROFILE.
    """

    zone: str  # nightlife | office | culture | mixed
    p_available_weekday_peak: float  # 08:00–18:00 Mon–Thu
    p_available_weekend_peak: float  # Fri afternoon, Sat evening, Sun
    p_available_off_peak: float  # 23:00–06:00 any day
    transition_to_full: float  # per-interval P(available→unavailable) at peak
    transition_to_free: float  # per-interval P(unavailable→available) at peak
    sojourn_mean_minutes: float  # mean sojourn before status changes


DEFAULT_PROFILE = LotProfile(
    zone="mixed",
    p_available_weekday_peak=0.55,
    p_available_weekend_peak=0.45,
    p_available_off_peak=0.90,
    transition_to_full=0.12,
    transition_to_free=0.18,
    sojourn_mean_minutes=25.0,
)

ZONE_PROFILES: dict[str, LotProfile] = {
    "nightlife": LotProfile(
        zone="nightlife",
        p_available_weekday_peak=0.75,
        p_available_weekend_peak=0.25,
        p_available_off_peak=0.60,
        transition_to_full=0.08,
        transition_to_free=0.22,
        sojourn_mean_minutes=18.0,
    ),
    "office": LotProfile(
        zone="office",
        p_available_weekday_peak=0.30,
        p_available_weekend_peak=0.90,
        p_available_off_peak=0.95,
        transition_to_full=0.20,
        transition_to_free=0.08,
        sojourn_mean_minutes=35.0,
    ),
    "culture": LotProfile(
        zone="culture",
        p_available_weekday_peak=0.65,
        p_available_weekend_peak=0.35,
        p_available_off_peak=0.92,
        transition_to_full=0.10,
        transition_to_free=0.15,
        sojourn_mean_minutes=20.0,
    ),
}


def calibrate_profiles_from_real(
    real_df: pd.DataFrame,
    zone_col: str = "zone",
    available_col: str = "available",
    weekday_col: str = "weekday",
    hour_col: str = "hour",
) -> dict[str, LotProfile]:
    """DS-017: Derive per-zone LotProfiles from real observation statistics.

    Returns a dict of zone → LotProfile.  Falls back to DEFAULT_PROFILE for
    zones with insufficient data (< 50 observations per slot).
    """
    profiles: dict[str, LotProfile] = {}
    for zone in real_df[zone_col].unique():
        subset = real_df[real_df[zone_col] == zone]
        # Weekday peak: Mon–Thu (weekday 0–3), hour 8–18
        weekday_peak = subset[
            (subset[weekday_col].between(0, 3)) & (subset[hour_col].between(8, 18))
        ]
        weekend_peak = subset[
            (subset[weekday_col].isin([4, 5, 6])) & (subset[hour_col].between(16, 23))
        ]
        off_peak = subset[subset[hour_col].between(23, 6) | subset[hour_col].lt(6)]
        p_wp = weekday_peak[available_col].mean() if len(weekday_peak) >= 50 else None
        p_wknd = weekend_peak[available_col].mean() if len(weekend_peak) >= 50 else None
        p_op = off_peak[available_col].mean() if len(off_peak) >= 50 else None
        default = ZONE_PROFILES.get(str(zone), DEFAULT_PROFILE)
        profiles[str(zone)] = LotProfile(
            zone=str(zone),
            p_available_weekday_peak=float(p_wp)
            if p_wp is not None
            else default.p_available_weekday_peak,
            p_available_weekend_peak=float(p_wknd)
            if p_wknd is not None
            else default.p_available_weekend_peak,
            p_available_off_peak=float(p_op) if p_op is not None else default.p_available_off_peak,
            transition_to_full=default.transition_to_full,
            transition_to_free=default.transition_to_free,
            sojourn_mean_minutes=default.sojourn_mean_minutes,
        )
    return profiles


# ---------------------------------------------------------------------------
# DS-018: First-order Markov simulation
# ---------------------------------------------------------------------------


def _is_peak(weekday: int, hour: int) -> bool:
    """True during Tel Aviv commercial peak hours."""
    if weekday == 5:  # Saturday
        return hour >= 20  # post-Shabbat
    if weekday == 4:  # Friday
        return hour < 13  # morning rush before Shabbat
    return 8 <= hour <= 18


def markov_lot(
    rng: np.random.Generator,
    n_steps: int,
    profile: LotProfile,
    weekday_sequence: list[int],
    hour_sequence: list[int],
    initial_state: int | None = None,
) -> np.ndarray:
    """DS-018: Simulate a single lot's availability via first-order Markov chain.

    State: 1 = available, 0 = unavailable.
    Returns array of shape (n_steps,) with 0/1 values.
    """
    states = np.empty(n_steps, dtype=np.int8)
    state = (
        initial_state
        if initial_state is not None
        else int(rng.random() < profile.p_available_weekday_peak)
    )
    for i in range(n_steps):
        states[i] = state
        wd = weekday_sequence[i] if i < len(weekday_sequence) else 0
        hr = hour_sequence[i] if i < len(hour_sequence) else 12
        at_peak = _is_peak(wd, hr)
        p_to_full = profile.transition_to_full if at_peak else profile.transition_to_full * 0.3
        p_to_free = profile.transition_to_free if at_peak else profile.transition_to_free * 2.0
        if state == 1:
            if rng.random() < p_to_full:
                state = 0
        else:
            if rng.random() < p_to_free:
                state = 1
    return states


# ---------------------------------------------------------------------------
# DS-019: Semi-Markov simulation (sojourn time distributions)
# ---------------------------------------------------------------------------


def semi_markov_lot(
    rng: np.random.Generator,
    n_steps: int,
    profile: LotProfile,
    interval_seconds: int = 120,
) -> np.ndarray:
    """DS-019: Semi-Markov with exponential sojourn times.

    Models the sojourn time explicitly rather than per-step transition
    probabilities.  Sojourn ~ Exponential(mean = profile.sojourn_mean_minutes).
    Returns array of shape (n_steps,) with 0/1 values.
    """
    states = np.empty(n_steps, dtype=np.int8)
    intervals_per_minute = max(1, 60 // interval_seconds)
    mean_sojourn_intervals = max(1, int(profile.sojourn_mean_minutes * intervals_per_minute))
    state = int(rng.random() < profile.p_available_weekday_peak)
    i = 0
    while i < n_steps:
        sojourn = max(1, int(rng.exponential(mean_sojourn_intervals)))
        end = min(i + sojourn, n_steps)
        states[i:end] = state
        i = end
        state = 1 - state  # flip
    return states


# ---------------------------------------------------------------------------
# DS-020: Block bootstrap
# ---------------------------------------------------------------------------


def block_bootstrap(
    rng: np.random.Generator,
    source: np.ndarray,
    block_size: int,
    n_samples: int,
) -> np.ndarray:
    """DS-020: Circular block bootstrap preserving temporal autocorrelation.

    Resamples `n_samples` total values from `source` by drawing blocks of
    `block_size` with replacement.  Circular wrapping prevents edge effects.
    Returns array of shape (n_samples,) with the same dtype as source.
    """
    n = len(source)
    if n == 0 or block_size <= 0 or n_samples <= 0:
        return np.empty(0, dtype=source.dtype)
    result = np.empty(n_samples, dtype=source.dtype)
    idx = 0
    while idx < n_samples:
        start = int(rng.integers(0, n))
        for j in range(block_size):
            if idx >= n_samples:
                break
            result[idx] = source[(start + j) % n]
            idx += 1
    return result


# ---------------------------------------------------------------------------
# DS-021: Scenario generator
# ---------------------------------------------------------------------------

Scenario = Literal["baseline", "peak_event", "off_peak", "shabbat", "holiday"]


def generate_scenario(
    rng: np.random.Generator,
    n_lots: int,
    n_steps: int,
    scenario: Scenario,
    profiles: dict[str, LotProfile] | None = None,
    interval_seconds: int = 120,
) -> pd.DataFrame:
    """DS-021: Generate a synthetic dataset for a named demand scenario.

    Returns a DataFrame with columns: step, lot, available, zone, weekday, hour.
    """
    resolved = profiles or ZONE_PROFILES
    zones = list(resolved.keys())
    weekday_map: dict[Scenario, int] = {
        "baseline": 0,
        "peak_event": 2,  # Wednesday evening
        "off_peak": 0,
        "shabbat": 5,
        "holiday": 1,
    }
    hour_base: dict[Scenario, int] = {
        "baseline": 9,
        "peak_event": 19,
        "off_peak": 2,
        "shabbat": 15,
        "holiday": 11,
    }
    wd = weekday_map[scenario]
    hr0 = hour_base[scenario]
    rows = []
    intervals_per_hour = max(1, 3600 // interval_seconds)
    for lot in range(n_lots):
        zone = zones[lot % len(zones)]
        profile = resolved[zone]
        # For peak_event, temporarily reduce availability
        if scenario == "peak_event":
            p_initial = profile.p_available_weekend_peak * 0.6
        elif scenario in ("shabbat", "off_peak"):
            p_initial = profile.p_available_off_peak
        else:
            p_initial = profile.p_available_weekday_peak
        initial = int(rng.random() < p_initial)
        weekday_seq = [(wd + (hr0 + i // intervals_per_hour) // 24) % 7 for i in range(n_steps)]
        hour_seq = [(hr0 + i // intervals_per_hour) % 24 for i in range(n_steps)]
        availability = markov_lot(rng, n_steps, profile, weekday_seq, hour_seq, initial)
        for step, (av, wd_i, hr_i) in enumerate(
            zip(availability, weekday_seq, hour_seq, strict=False)
        ):
            rows.append(
                {
                    "step": step,
                    "lot": lot,
                    "zone": zone,
                    "weekday": wd_i,
                    "hour": hr_i,
                    "available": int(av),
                }
            )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# DS-022: Research dataset assembly
# ---------------------------------------------------------------------------


def _make_time_sequence(
    start: datetime,
    n_steps: int,
    interval_seconds: int = 120,
) -> list[datetime]:
    return [start + timedelta(seconds=i * interval_seconds) for i in range(n_steps)]


def generate_research_dataset(
    seed: int,
    n_days: int,
    n_lots: int = 12,
    zones: list[str] | None = None,
    simulation_method: Literal["markov", "semi_markov"] = "markov",
    interval_seconds: int = 120,
    start: datetime | None = None,
) -> tuple[pd.DataFrame, dict]:
    """DS-022: Generate a labeled research dataset with provenance manifest.

    Returns (df, manifest).  manifest contains hash, row_count, and all
    generation parameters so the dataset is reproducible.

    Columns include aware observed_at and fetched_at, zone, temporal features,
    and binary availability. Fetches follow a fixed simulated 20-second delay.
    """
    from math import cos, pi, sin

    rng = np.random.default_rng(seed)
    resolved_zones = zones or list(ZONE_PROFILES.keys())
    start_dt = start or datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
    fetch_delay_seconds = 20
    fetch_delay = timedelta(seconds=fetch_delay_seconds)
    intervals_per_day = (24 * 3600) // interval_seconds
    n_steps = n_days * intervals_per_day
    times = _make_time_sequence(start_dt, n_steps, interval_seconds)
    weekdays = [t.weekday() for t in times]
    hours = [t.hour for t in times]

    rows = []
    for lot in range(n_lots):
        zone = resolved_zones[lot % len(resolved_zones)]
        profile = ZONE_PROFILES.get(zone, DEFAULT_PROFILE)
        if simulation_method == "semi_markov":
            availability = semi_markov_lot(rng, n_steps, profile, interval_seconds)
        else:
            availability = markov_lot(rng, n_steps, profile, weekdays, hours)
        for step in range(n_steps):
            h = hours[step]
            hr_sin = sin(h * pi / 12)
            hr_cos = cos(h * pi / 12)
            rows.append(
                {
                    "observed_at": times[step].isoformat(),
                    "fetched_at": (times[step] + fetch_delay).isoformat(),
                    "source_type": "synthetic",
                    "lot_id": f"synthetic_lot_{lot:02d}",
                    "zone": zone,
                    "weekday": weekdays[step],
                    "hour": h,
                    "hour_sin": hr_sin,
                    "hour_cos": hr_cos,
                    "available": int(availability[step]),
                }
            )

    df = pd.DataFrame(rows)
    df_bytes = df.to_csv(index=False).encode()
    df_hash = hashlib.sha256(df_bytes).hexdigest()
    manifest: dict = {
        "synthetic_only": True,
        "generation_method": simulation_method,
        "seed": seed,
        "n_days": n_days,
        "n_lots": n_lots,
        "zones": resolved_zones,
        "interval_seconds": interval_seconds,
        "fetch_delay_seconds": fetch_delay_seconds,
        "start_utc": start_dt.isoformat(),
        "row_count": len(df),
        "sha256": df_hash,
        "generated_at": datetime.now(UTC).isoformat(),
    }
    return df, manifest


# ---------------------------------------------------------------------------
# DS-023: Synthetic data quality checks
# ---------------------------------------------------------------------------


def evaluate_synthetic_quality(df: pd.DataFrame) -> dict:
    """DS-023: Run quality checks on a synthetic dataset.

    Returns a dict with per-check pass/fail and summary statistics.
    """
    checks: dict[str, bool | str | float] = {}

    # 1. No null values
    checks["no_nulls"] = bool(df.isnull().sum().sum() == 0)

    # 2. available is binary {0, 1}
    unique_available = set(df["available"].unique().tolist())
    checks["binary_available"] = unique_available.issubset({0, 1})

    # 3. Each lot has at least two distinct availability states
    lot_variation = df.groupby("lot_id")["available"].nunique()
    n_degenerate = int((lot_variation < 2).sum())
    checks["no_degenerate_lots"] = n_degenerate == 0
    checks["n_degenerate_lots"] = n_degenerate

    # 4. Availability fraction within plausible range
    p_available = float(df["available"].mean())
    checks["availability_fraction"] = p_available
    checks["availability_in_range"] = 0.1 <= p_available <= 0.95

    # 5. Temporal autocorrelation (AR-1) > 0 (parking status should persist)
    per_lot_ar1 = []
    for _, lot_df in df.groupby("lot_id"):
        series = lot_df["available"].values
        if len(series) > 2:
            ar1 = float(np.corrcoef(series[:-1], series[1:])[0, 1])
            if np.isfinite(ar1):
                per_lot_ar1.append(ar1)
    mean_ar1 = float(np.mean(per_lot_ar1)) if per_lot_ar1 else 0.0
    checks["mean_ar1"] = mean_ar1
    checks["positive_autocorrelation"] = mean_ar1 > 0.05

    # 6. All required columns present
    required = {
        "observed_at",
        "fetched_at",
        "lot_id",
        "zone",
        "weekday",
        "hour",
        "hour_sin",
        "hour_cos",
        "available",
    }
    checks["required_columns"] = required.issubset(set(df.columns))

    checks["overall_pass"] = all(
        v is True
        for k, v in checks.items()
        if k.startswith("no_")
        or k
        in (
            "binary_available",
            "availability_in_range",
            "positive_autocorrelation",
            "required_columns",
        )
    )
    return checks


def synthetic_tournament_30d(seed: int = 42) -> tuple[pd.DataFrame, dict]:
    """Generate the 30-day research dataset with manifest."""
    return generate_research_dataset(seed=seed, n_days=30, n_lots=12)


def synthetic_tournament_90d(seed: int = 42) -> tuple[pd.DataFrame, dict]:
    """Generate the 90-day research dataset with manifest."""
    return generate_research_dataset(seed=seed, n_days=90, n_lots=12)


def build_dataset_manifest(datasets: dict[str, tuple[pd.DataFrame, dict]]) -> str:
    """Build a combined JSON manifest for a collection of synthetic datasets."""
    summary = {
        name: {k: v for k, v in manifest.items() if k != "generated_at"}
        for name, (_, manifest) in datasets.items()
    }
    return json.dumps(summary, indent=2)
