"""DF-067: Concept drift monitoring (offline preparation).

Simple statistical methods for detecting distribution shifts.
No complex ML dependencies — uses basic statistics.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class DistributionStats:
    mean: float
    std: float
    count: int
    min_val: float
    max_val: float


@dataclass(frozen=True)
class DriftResult:
    metric_name: str
    reference_stats: DistributionStats
    current_stats: DistributionStats
    drift_detected: bool
    drift_score: float
    method: str


def compute_stats(values: list[float]) -> DistributionStats:
    if not values:
        return DistributionStats(0.0, 0.0, 0, 0.0, 0.0)
    n = len(values)
    mean = sum(values) / n
    variance = sum((x - mean) ** 2 for x in values) / n if n > 1 else 0.0
    return DistributionStats(
        mean=mean,
        std=math.sqrt(variance),
        count=n,
        min_val=min(values),
        max_val=max(values),
    )


def mean_shift_test(
    reference: list[float],
    current: list[float],
    threshold: float = 2.0,
) -> DriftResult:
    """Detect mean shift using z-score of the difference.

    Simple and interpretable. threshold is in standard deviations.
    """
    ref_stats = compute_stats(reference)
    cur_stats = compute_stats(current)

    if ref_stats.count == 0:
        return DriftResult("mean_shift", ref_stats, cur_stats, False, 0.0, "z_score_mean_shift")

    if ref_stats.std == 0:
        drifted = cur_stats.mean != ref_stats.mean
        return DriftResult(
            "mean_shift",
            ref_stats,
            cur_stats,
            drift_detected=drifted,
            drift_score=float("inf") if drifted else 0.0,
            method="z_score_mean_shift",
        )

    se = ref_stats.std / math.sqrt(ref_stats.count)
    z = abs(cur_stats.mean - ref_stats.mean) / se if se > 0 else 0.0

    return DriftResult(
        "mean_shift",
        ref_stats,
        cur_stats,
        drift_detected=z > threshold,
        drift_score=z,
        method="z_score_mean_shift",
    )


def variance_ratio_test(
    reference: list[float],
    current: list[float],
    threshold: float = 2.0,
) -> DriftResult:
    """Detect variance changes using F-ratio."""
    ref_stats = compute_stats(reference)
    cur_stats = compute_stats(current)

    if ref_stats.std == 0:
        ratio = float("inf") if cur_stats.std > 0 else 1.0
    else:
        ratio = (cur_stats.std / ref_stats.std) ** 2

    return DriftResult(
        "variance_ratio",
        ref_stats,
        cur_stats,
        drift_detected=ratio > threshold or (ratio < 1 / threshold if threshold > 0 else False),
        drift_score=ratio,
        method="f_ratio_variance",
    )


def missing_rate_drift(
    reference_missing_pct: float,
    current_missing_pct: float,
    threshold_pct: float = 10.0,
) -> DriftResult:
    """Detect changes in missing data rate."""
    ref = DistributionStats(
        reference_missing_pct, 0.0, 1, reference_missing_pct, reference_missing_pct
    )
    cur = DistributionStats(current_missing_pct, 0.0, 1, current_missing_pct, current_missing_pct)
    diff = abs(current_missing_pct - reference_missing_pct)
    return DriftResult(
        "missing_rate",
        ref,
        cur,
        drift_detected=diff > threshold_pct,
        drift_score=diff,
        method="absolute_difference",
    )


def run_drift_checks(
    reference: list[float],
    current: list[float],
    reference_missing_pct: float = 0.0,
    current_missing_pct: float = 0.0,
) -> list[DriftResult]:
    """Run all drift detection methods and return results."""
    return [
        mean_shift_test(reference, current),
        variance_ratio_test(reference, current),
        missing_rate_drift(reference_missing_pct, current_missing_pct),
    ]
