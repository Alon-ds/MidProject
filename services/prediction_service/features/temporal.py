"""DF-064: Temporal demand profiles with hierarchical fallback.

Profiles by lot/hour/day with fallback: lot -> zone -> city -> global.
Prevents future observations from influencing historical profiles.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class DemandObservation:
    lot_id: str
    zone: str
    city: str
    hour: int  # 0-23
    day_of_week: int  # 1=Mon .. 7=Sun
    occupancy_pct: float
    observed_at: datetime


@dataclass(frozen=True)
class DemandProfile:
    level: str  # "lot", "zone", "city", "global"
    key: str  # lot_id, zone name, city name, or "global"
    hour: int
    day_of_week: int
    mean_occupancy: float
    observation_count: int


@dataclass
class TemporalProfileBuilder:
    """Builds hierarchical demand profiles from observations.

    All queries use a cutoff_time to prevent future data leakage.
    """

    _observations: list[DemandObservation] = field(default_factory=list)

    def add(self, obs: DemandObservation) -> None:
        self._observations.append(obs)

    def add_batch(self, observations: list[DemandObservation]) -> None:
        self._observations.extend(observations)

    def _filtered(self, cutoff: datetime) -> list[DemandObservation]:
        return [o for o in self._observations if o.observed_at < cutoff]

    def _mean(self, values: list[float]) -> float:
        return sum(values) / len(values) if values else 0.0

    def lot_profile(
        self, lot_id: str, hour: int, day_of_week: int, cutoff: datetime
    ) -> DemandProfile | None:
        values = [
            o.occupancy_pct
            for o in self._filtered(cutoff)
            if o.lot_id == lot_id and o.hour == hour and o.day_of_week == day_of_week
        ]
        if not values:
            return None
        return DemandProfile("lot", lot_id, hour, day_of_week, self._mean(values), len(values))

    def zone_profile(
        self, zone: str, hour: int, day_of_week: int, cutoff: datetime
    ) -> DemandProfile | None:
        values = [
            o.occupancy_pct
            for o in self._filtered(cutoff)
            if o.zone == zone and o.hour == hour and o.day_of_week == day_of_week
        ]
        if not values:
            return None
        return DemandProfile("zone", zone, hour, day_of_week, self._mean(values), len(values))

    def city_profile(
        self, city: str, hour: int, day_of_week: int, cutoff: datetime
    ) -> DemandProfile | None:
        values = [
            o.occupancy_pct
            for o in self._filtered(cutoff)
            if o.city == city and o.hour == hour and o.day_of_week == day_of_week
        ]
        if not values:
            return None
        return DemandProfile("city", city, hour, day_of_week, self._mean(values), len(values))

    def global_profile(self, hour: int, day_of_week: int, cutoff: datetime) -> DemandProfile:
        values = [
            o.occupancy_pct
            for o in self._filtered(cutoff)
            if o.hour == hour and o.day_of_week == day_of_week
        ]
        return DemandProfile("global", "global", hour, day_of_week, self._mean(values), len(values))

    def get_profile(
        self,
        lot_id: str,
        zone: str,
        city: str,
        hour: int,
        day_of_week: int,
        cutoff: datetime,
        min_observations: int = 3,
    ) -> DemandProfile:
        """Hierarchical fallback: lot -> zone -> city -> global."""
        lot = self.lot_profile(lot_id, hour, day_of_week, cutoff)
        if lot is not None and lot.observation_count >= min_observations:
            return lot

        z = self.zone_profile(zone, hour, day_of_week, cutoff)
        if z is not None and z.observation_count >= min_observations:
            return z

        c = self.city_profile(city, hour, day_of_week, cutoff)
        if c is not None and c.observation_count >= min_observations:
            return c

        return self.global_profile(hour, day_of_week, cutoff)
