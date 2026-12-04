"""Tests for DF-064: Temporal demand profiles."""

from datetime import UTC, datetime

from services.prediction_service.features.temporal import (
    DemandObservation,
    TemporalProfileBuilder,
)


def _obs(lot: str, zone: str, hour: int, dow: int, occ: float, day: int = 1) -> DemandObservation:
    return DemandObservation(
        lot_id=lot,
        zone=zone,
        city="tel_aviv",
        hour=hour,
        day_of_week=dow,
        occupancy_pct=occ,
        observed_at=datetime(2026, 11, day, hour, 0, tzinfo=UTC),
    )


CUTOFF = datetime(2026, 11, 20, 0, 0, tzinfo=UTC)


class TestTemporalProfiles:
    def _builder(self) -> TemporalProfileBuilder:
        b = TemporalProfileBuilder()
        for day in range(1, 15):
            b.add(_obs("lot1", "zone_a", 9, 1, 70.0 + day, day))
            b.add(_obs("lot2", "zone_a", 9, 1, 50.0 + day, day))
            b.add(_obs("lot3", "zone_b", 9, 1, 30.0, day))
        return b

    def test_lot_profile(self):
        b = self._builder()
        p = b.lot_profile("lot1", 9, 1, CUTOFF)
        assert p is not None
        assert p.level == "lot"
        assert p.observation_count == 14

    def test_zone_profile(self):
        b = self._builder()
        p = b.zone_profile("zone_a", 9, 1, CUTOFF)
        assert p is not None
        assert p.level == "zone"
        assert p.observation_count == 28

    def test_city_profile(self):
        b = self._builder()
        p = b.city_profile("tel_aviv", 9, 1, CUTOFF)
        assert p is not None
        assert p.level == "city"
        assert p.observation_count == 42

    def test_global_profile(self):
        b = self._builder()
        p = b.global_profile(9, 1, CUTOFF)
        assert p.level == "global"

    def test_hierarchical_fallback_to_zone(self):
        b = TemporalProfileBuilder()
        b.add(_obs("lot1", "zone_a", 9, 1, 70.0, 1))
        for day in range(1, 10):
            b.add(_obs("lot2", "zone_a", 9, 1, 50.0, day))
        p = b.get_profile("lot1", "zone_a", "tel_aviv", 9, 1, CUTOFF, min_observations=3)
        assert p.level == "zone"

    def test_hierarchical_fallback_to_global(self):
        b = TemporalProfileBuilder()
        b.add(_obs("lot1", "zone_a", 9, 1, 70.0, 1))
        p = b.get_profile("lot1", "zone_a", "tel_aviv", 9, 1, CUTOFF, min_observations=3)
        assert p.level == "global"

    def test_cutoff_prevents_future_leak(self):
        b = TemporalProfileBuilder()
        b.add(_obs("lot1", "zone_a", 9, 1, 70.0, 1))
        future = datetime(2026, 10, 15, 0, 0, tzinfo=UTC)
        p = b.lot_profile("lot1", 9, 1, future)
        assert p is None

    def test_sufficient_lot_data_stays_at_lot_level(self):
        b = TemporalProfileBuilder()
        for day in range(1, 10):
            b.add(_obs("lot1", "zone_a", 9, 1, 80.0, day))
        p = b.get_profile("lot1", "zone_a", "tel_aviv", 9, 1, CUTOFF, min_observations=3)
        assert p.level == "lot"
