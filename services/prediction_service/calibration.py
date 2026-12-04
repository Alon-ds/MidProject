"""DF-065: Probability calibration pipeline.

Offline calibration evaluation: Brier score, ECE, reliability diagram data.
Production prediction remains disabled.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CalibrationBin:
    bin_start: float
    bin_end: float
    mean_predicted: float
    mean_observed: float
    count: int


def brier_score(predicted: list[float], observed: list[bool]) -> float:
    """Mean squared error between predicted probabilities and binary outcomes."""
    if not predicted:
        return 0.0
    return sum((p - float(o)) ** 2 for p, o in zip(predicted, observed, strict=False)) / len(
        predicted
    )


def reliability_diagram(
    predicted: list[float],
    observed: list[bool],
    n_bins: int = 10,
) -> list[CalibrationBin]:
    """Compute reliability diagram bins for calibration evaluation."""
    bins: list[CalibrationBin] = []
    for i in range(n_bins):
        lo = i / n_bins
        hi = (i + 1) / n_bins
        indices = [
            j for j, p in enumerate(predicted) if lo <= p < hi or (i == n_bins - 1 and p == hi)
        ]
        if not indices:
            bins.append(CalibrationBin(lo, hi, (lo + hi) / 2, 0.0, 0))
            continue
        mean_p = sum(predicted[j] for j in indices) / len(indices)
        mean_o = sum(float(observed[j]) for j in indices) / len(indices)
        bins.append(CalibrationBin(lo, hi, mean_p, mean_o, len(indices)))
    return bins


def expected_calibration_error(
    predicted: list[float],
    observed: list[bool],
    n_bins: int = 10,
) -> float:
    """Weighted average of |predicted - observed| across bins."""
    diagram = reliability_diagram(predicted, observed, n_bins)
    total = sum(b.count for b in diagram)
    if total == 0:
        return 0.0
    return sum(b.count * abs(b.mean_predicted - b.mean_observed) for b in diagram) / total


def log_loss(predicted: list[float], observed: list[bool], eps: float = 1e-15) -> float:
    """Binary cross-entropy loss."""
    import math

    if not predicted:
        return 0.0
    total = 0.0
    for p, o in zip(predicted, observed, strict=False):
        p_clipped = max(eps, min(1 - eps, p))
        if o:
            total -= math.log(p_clipped)
        else:
            total -= math.log(1 - p_clipped)
    return total / len(predicted)
