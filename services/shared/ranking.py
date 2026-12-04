"""Multi-objective parking ranking engine (DF-056 through DF-059).

Weighted scoring with configurable preference profiles, deterministic
explanations, and explicit uncertainty handling.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass

from services.shared.models import LotStatus
from services.shared.schemas.search import RankedOption

# ---------------------------------------------------------------------------
# Default weights: S = 0.35*A + 0.25*(1-P) + 0.25*(1-D) + 0.15*F
# ---------------------------------------------------------------------------
W_AVAILABILITY = 0.35
W_PRICE = 0.25
W_DISTANCE = 0.25
W_PREFERENCE = 0.15

STATUS_AVAILABILITY: dict[LotStatus, float] = {
    LotStatus.AVAILABLE: 0.9,
    LotStatus.LIMITED: 0.5,
    LotStatus.FULL: 0.05,
    LotStatus.CLOSED: 0.0,
    LotStatus.UNKNOWN: 0.3,
}

DEFAULT_PREFERENCE_FIT = 0.5
STALE_CONFIDENCE_FACTOR = 0.5
NEUTRAL_PRICE_NORM = 0.5


# ---------------------------------------------------------------------------
# DF-057  Preference profiles
# ---------------------------------------------------------------------------
class PreferenceProfile(str, enum.Enum):
    BALANCED = "balanced"
    CHEAPEST = "cheapest"
    FASTEST = "fastest"
    CLOSEST = "closest"
    MOST_AVAILABLE = "most_available"


PROFILE_WEIGHTS: dict[PreferenceProfile, tuple[float, float, float, float]] = {
    #                                   avail  price  dist   pref
    PreferenceProfile.BALANCED: (0.35, 0.25, 0.25, 0.15),
    PreferenceProfile.CHEAPEST: (0.15, 0.50, 0.20, 0.15),
    PreferenceProfile.FASTEST: (0.20, 0.10, 0.55, 0.15),
    PreferenceProfile.CLOSEST: (0.15, 0.15, 0.55, 0.15),
    PreferenceProfile.MOST_AVAILABLE: (0.55, 0.15, 0.15, 0.15),
}


@dataclass(frozen=True)
class SearchConstraints:
    """Hard constraints that override ranking scores."""

    max_budget: float | None = None
    max_distance_m: float | None = None
    max_walking_minutes: float | None = None
    profile: PreferenceProfile = PreferenceProfile.BALANCED


# ---------------------------------------------------------------------------
# DF-059  Uncertainty markers
# ---------------------------------------------------------------------------
class UncertaintyFlag(str, enum.Enum):
    MISSING_PRICE = "missing_price"
    UNKNOWN_AVAILABILITY = "unknown_availability"
    STALE_OCCUPANCY = "stale_occupancy"
    APPROXIMATE_DISTANCE = "approximate_distance"
    INCOMPLETE_METADATA = "incomplete_metadata"


def uncertainty_flags(option: RankedOption, tariff: float | None) -> list[UncertaintyFlag]:
    flags: list[UncertaintyFlag] = []
    if tariff is None:
        flags.append(UncertaintyFlag.MISSING_PRICE)
    if option.availability <= STATUS_AVAILABILITY[LotStatus.UNKNOWN]:
        flags.append(UncertaintyFlag.UNKNOWN_AVAILABILITY)
    if option.freshness_minutes > 30:
        flags.append(UncertaintyFlag.STALE_OCCUPANCY)
    return flags


# ---------------------------------------------------------------------------
# Core scoring (unchanged interface, extended internally)
# ---------------------------------------------------------------------------
def availability(status: LotStatus, confidence: float, is_stale: bool = False) -> float:
    if is_stale:
        confidence *= STALE_CONFIDENCE_FACTOR
    return STATUS_AVAILABILITY[status] * confidence


def price_norm(tariff: float | None, max_tariff: float) -> float:
    if tariff is None:
        return NEUTRAL_PRICE_NORM
    return tariff / max_tariff if max_tariff else 0.0


def score(
    option: RankedOption,
    profile: PreferenceProfile = PreferenceProfile.BALANCED,
) -> float:
    wa, wp, wd, wf = PROFILE_WEIGHTS[profile]
    return (
        wa * option.availability
        + wp * (1 - option.price_norm)
        + wd * (1 - option.distance_norm)
        + wf * option.preference_fit
    )


def apply_constraints(
    options: list[RankedOption],
    constraints: SearchConstraints,
    tariffs: dict[str, float | None] | None = None,
) -> list[RankedOption]:
    """Remove options that violate hard constraints.

    Hard constraints must NEVER be overridden by preference scores.
    """
    tariffs = tariffs or {}
    result = []
    for o in options:
        if constraints.max_distance_m is not None and o.distance_m > constraints.max_distance_m:
            continue
        if constraints.max_budget is not None:
            tariff = tariffs.get(o.lot_id)
            if tariff is not None and tariff > constraints.max_budget:
                continue
        result.append(o)
    return result


def rank(
    options: list[RankedOption],
    constraints: SearchConstraints | None = None,
) -> list[RankedOption]:
    profile = constraints.profile if constraints else PreferenceProfile.BALANCED
    if constraints:
        options = apply_constraints(options, constraints)
    return sorted(
        options,
        key=lambda o: (-score(o, profile), o.freshness_minutes, o.distance_m, o.lot_id),
    )


# ---------------------------------------------------------------------------
# DF-058  Deterministic explanation engine
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class RankingExplanation:
    lot_id: str
    reasons: list[str]


def explain(
    option: RankedOption,
    all_options: list[RankedOption],
    tariff: float | None = None,
    max_tariff: float = 0.0,
) -> RankingExplanation:
    """Generate deterministic explanations from actual ranking features."""
    reasons: list[str] = []

    if not all_options:
        return RankingExplanation(lot_id=option.lot_id, reasons=reasons)

    avg_distance = sum(o.distance_m for o in all_options) / len(all_options)
    avg_availability = sum(o.availability for o in all_options) / len(all_options)

    if option.distance_m < avg_distance * 0.7:
        reasons.append("shorter_walking_distance")

    if option.availability > avg_availability * 1.2:
        reasons.append("higher_availability")

    if tariff is not None and max_tariff > 0 and tariff < max_tariff * 0.5:
        reasons.append("cheaper_than_alternatives")

    if option.freshness_minutes < 5:
        reasons.append("recent_availability_data")

    if option.availability >= STATUS_AVAILABILITY[LotStatus.AVAILABLE] * 0.8:
        if tariff is not None:
            reasons.append("verified_price")

    return RankingExplanation(lot_id=option.lot_id, reasons=reasons)
