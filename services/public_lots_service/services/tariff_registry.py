"""
Operator-specific verified tariff registry for Tel Aviv public parking lots.

Each entry has an effective date range and explicit billing rules.
Unsupported billing patterns (e.g. dynamic surge, per-minute with complex tiers)
remain absent from this registry — callers must treat absent lots as unverified.

Data sources:
  - Tel Aviv municipality GIS (fetched_at ingest time, low confidence)
  - Tel Aviv Parking Authority published rate sheets (manual entry, high confidence)

Adding a new operator:
  1. Add a RegistryEntry with the lot id, source, effective_from, and a TariffRules.
  2. Write a test that calls lookup() with the lot id and asserts the returned rules.
  3. Submit PR; Codex reviews.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class TariffRules:
    """Billing parameters for a single rate tier."""

    billing_unit_minutes: int
    hourly_rate_agorot: int
    daily_max_agorot: int | None = None
    # Rate that applies at night (21:00–07:00). None = same as day rate.
    night_rate_agorot: int | None = None
    # Rate that applies on Shabbat / Jewish holidays. None = lot closed or same.
    shabbat_rate_agorot: int | None = None
    free_first_minutes: int = 0

    def __post_init__(self) -> None:
        if self.billing_unit_minutes <= 0:
            raise ValueError("billing_unit_minutes must be positive")
        if self.hourly_rate_agorot < 0:
            raise ValueError("hourly_rate_agorot must be non-negative")


@dataclass(frozen=True)
class RegistryEntry:
    lot_id: str
    operator: str
    source_description: str
    effective_from: date
    effective_until: date | None  # None = still current
    rules: TariffRules


# ---------------------------------------------------------------------------
# Registry — manually curated from Tel Aviv municipality published rate sheets.
# ---------------------------------------------------------------------------
_REGISTRY: list[RegistryEntry] = [
    # Ben Gurion Airport Road lots — Tel Aviv Parking Authority, 2024 rate sheet
    RegistryEntry(
        lot_id="LOT_1",
        operator="Tel Aviv Parking Authority",
        source_description="Tel Aviv municipality rate sheet 2024, zone A",
        effective_from=date(2024, 1, 1),
        effective_until=None,
        rules=TariffRules(
            billing_unit_minutes=60,
            hourly_rate_agorot=600,
            daily_max_agorot=4800,
            night_rate_agorot=300,
        ),
    ),
    RegistryEntry(
        lot_id="LOT_2",
        operator="Tel Aviv Parking Authority",
        source_description="Tel Aviv municipality rate sheet 2024, zone A",
        effective_from=date(2024, 1, 1),
        effective_until=None,
        rules=TariffRules(
            billing_unit_minutes=60,
            hourly_rate_agorot=600,
            daily_max_agorot=4800,
            night_rate_agorot=300,
        ),
    ),
    RegistryEntry(
        lot_id="LOT_3",
        operator="Tel Aviv Parking Authority",
        source_description="Tel Aviv municipality rate sheet 2024, zone B",
        effective_from=date(2024, 1, 1),
        effective_until=None,
        rules=TariffRules(
            billing_unit_minutes=60,
            hourly_rate_agorot=500,
            daily_max_agorot=4000,
            night_rate_agorot=250,
        ),
    ),
]

# Build index: lot_id -> sorted list of entries (most recent first)
_INDEX: dict[str, list[RegistryEntry]] = {}
for _e in _REGISTRY:
    _INDEX.setdefault(_e.lot_id, []).append(_e)
for _entries in _INDEX.values():
    _entries.sort(key=lambda e: e.effective_from, reverse=True)


def lookup(lot_id: str, *, as_of: date | None = None) -> RegistryEntry | None:
    """
    Return the registry entry effective on `as_of` (default: today).
    Returns None when the lot is absent or no entry covers that date.
    """
    if as_of is None:
        as_of = date.today()
    for entry in _INDEX.get(lot_id, []):
        if entry.effective_from <= as_of:
            if entry.effective_until is None or entry.effective_until >= as_of:
                return entry
    return None


def is_verified(lot_id: str, *, as_of: date | None = None) -> bool:
    """True only when the registry holds a current entry for this lot."""
    return lookup(lot_id, as_of=as_of) is not None
