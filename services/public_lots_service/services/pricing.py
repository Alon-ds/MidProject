"""Conservative parking price calculations from verified tariff data."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Tariff:
    """A parking tariff with explicit provenance and billing semantics.

    All fields default to safe/unknown values.  An exact calculation requires
    verified=True and all four provenance fields to be populated.
    """

    hourly_agorot: int | None
    daily_max_agorot: int | None = None
    # Fail-closed: unverified by default so callers must opt in explicitly.
    verified: bool = False
    source: str | None = None
    currency: str | None = None
    billing_unit: str | None = None
    billing_increment_minutes: int | None = None


@dataclass(frozen=True)
class PriceCalculation:
    status: str
    total_agorot: int | None
    billed_hours: int
    capped_by_daily_maximum: bool
    reason: str | None = None


def calculate_price(*, duration_minutes: int, tariff: Tariff) -> PriceCalculation:
    """Calculate a conservative estimate; unknown tariffs never become free."""
    if duration_minutes <= 0:
        return PriceCalculation("unavailable", None, 0, False, "duration must be positive")
    if not tariff.verified or not _has_exact_evidence(tariff):
        return PriceCalculation("unavailable", None, 0, False, "tariff provenance is not verified")
    if tariff.hourly_agorot is None or tariff.hourly_agorot < 0:
        return PriceCalculation("unavailable", None, 0, False, "hourly tariff is unavailable")
    if tariff.daily_max_agorot is not None and tariff.daily_max_agorot < 0:
        return PriceCalculation("unavailable", None, 0, False, "daily maximum is invalid")

    billed_hours = math.ceil(duration_minutes / 60)
    hourly_total = billed_hours * tariff.hourly_agorot
    total = hourly_total
    capped = False
    if tariff.daily_max_agorot is not None and total > tariff.daily_max_agorot:
        total = tariff.daily_max_agorot
        capped = True
    return PriceCalculation("exact", total, billed_hours, capped)


def _has_exact_evidence(tariff: Tariff) -> bool:
    """All provenance fields required for an exact hourly calculation."""
    return (
        bool(tariff.source)
        and tariff.currency == "ILS"
        and tariff.billing_unit == "hour"
        and tariff.billing_increment_minutes == 60
    )
