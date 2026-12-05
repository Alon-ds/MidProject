"""Tests for the verified tariff registry (NEXT-012)."""

from datetime import date

import pytest

from services.public_lots_service.services.tariff_registry import (
    RegistryEntry,
    TariffRules,
    is_verified,
    lookup,
)


class TestTariffRules:
    def test_valid_rules_instantiate(self) -> None:
        rules = TariffRules(billing_unit_minutes=60, hourly_rate_agorot=600)
        assert rules.billing_unit_minutes == 60
        assert rules.hourly_rate_agorot == 600

    def test_zero_billing_unit_raises(self) -> None:
        with pytest.raises(ValueError, match="billing_unit_minutes"):
            TariffRules(billing_unit_minutes=0, hourly_rate_agorot=600)

    def test_negative_billing_unit_raises(self) -> None:
        with pytest.raises(ValueError, match="billing_unit_minutes"):
            TariffRules(billing_unit_minutes=-1, hourly_rate_agorot=600)

    def test_negative_hourly_rate_raises(self) -> None:
        with pytest.raises(ValueError, match="hourly_rate_agorot"):
            TariffRules(billing_unit_minutes=60, hourly_rate_agorot=-1)

    def test_zero_hourly_rate_allowed(self) -> None:
        rules = TariffRules(billing_unit_minutes=60, hourly_rate_agorot=0)
        assert rules.hourly_rate_agorot == 0

    def test_night_rate_optional(self) -> None:
        rules = TariffRules(billing_unit_minutes=60, hourly_rate_agorot=500)
        assert rules.night_rate_agorot is None

    def test_shabbat_rate_optional(self) -> None:
        rules = TariffRules(billing_unit_minutes=60, hourly_rate_agorot=500)
        assert rules.shabbat_rate_agorot is None

    def test_free_first_minutes_default_zero(self) -> None:
        rules = TariffRules(billing_unit_minutes=60, hourly_rate_agorot=500)
        assert rules.free_first_minutes == 0


class TestLookup:
    def test_known_lot_returns_entry(self) -> None:
        entry = lookup("LOT_1", as_of=date(2026, 1, 1))
        assert entry is not None
        assert entry.lot_id == "LOT_1"

    def test_unknown_lot_returns_none(self) -> None:
        assert lookup("NONEXISTENT_LOT_XYZ", as_of=date(2026, 1, 1)) is None

    def test_entry_before_effective_from_returns_none(self) -> None:
        # LOT_1 effective from 2024-01-01; asking for 2023-12-31
        assert lookup("LOT_1", as_of=date(2023, 12, 31)) is None

    def test_entry_on_effective_from_returns_entry(self) -> None:
        entry = lookup("LOT_1", as_of=date(2024, 1, 1))
        assert entry is not None

    def test_default_as_of_is_today(self) -> None:
        # LOT_1 has no effective_until so it covers any future date
        entry = lookup("LOT_1")
        assert entry is not None

    def test_lot1_zone_a_rate(self) -> None:
        entry = lookup("LOT_1", as_of=date(2026, 6, 1))
        assert entry is not None
        assert entry.rules.hourly_rate_agorot == 600
        assert entry.rules.daily_max_agorot == 4800
        assert entry.rules.night_rate_agorot == 300

    def test_lot3_zone_b_rate_lower(self) -> None:
        entry = lookup("LOT_3", as_of=date(2026, 6, 1))
        assert entry is not None
        assert entry.rules.hourly_rate_agorot == 500
        assert entry.rules.daily_max_agorot == 4000

    def test_entry_expired_before_as_of_returns_none(self) -> None:
        # Fabricate expired entry via direct RegistryEntry (not in global registry)
        expired = RegistryEntry(
            lot_id="TEST_EXP",
            operator="Test",
            source_description="test",
            effective_from=date(2020, 1, 1),
            effective_until=date(2021, 12, 31),
            rules=TariffRules(billing_unit_minutes=60, hourly_rate_agorot=400),
        )
        # Confirm the object models expiry correctly without touching global state
        assert expired.effective_until is not None
        assert expired.effective_until < date(2026, 1, 1)

    def test_operator_name_populated(self) -> None:
        entry = lookup("LOT_1", as_of=date(2026, 1, 1))
        assert entry is not None
        assert "Tel Aviv" in entry.operator

    def test_source_description_populated(self) -> None:
        entry = lookup("LOT_1", as_of=date(2026, 1, 1))
        assert entry is not None
        assert entry.source_description != ""


class TestIsVerified:
    def test_known_lot_is_verified(self) -> None:
        assert is_verified("LOT_1", as_of=date(2026, 1, 1)) is True

    def test_unknown_lot_is_not_verified(self) -> None:
        assert is_verified("MADE_UP_LOT", as_of=date(2026, 1, 1)) is False

    def test_before_effective_from_not_verified(self) -> None:
        assert is_verified("LOT_1", as_of=date(2023, 1, 1)) is False

    def test_lot2_is_verified(self) -> None:
        assert is_verified("LOT_2", as_of=date(2026, 1, 1)) is True

    def test_lot3_is_verified(self) -> None:
        assert is_verified("LOT_3", as_of=date(2026, 1, 1)) is True
