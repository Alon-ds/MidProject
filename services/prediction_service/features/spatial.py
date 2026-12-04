"""DF-063: Offline spatial feature calculations.

Haversine distance and cluster density at multiple radii.
No PostGIS dependency — pure Python for offline use.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

EARTH_RADIUS_M = 6_371_000


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres between two WGS84 points."""
    rlat1, rlon1, rlat2, rlon2 = (math.radians(x) for x in (lat1, lon1, lat2, lon2))
    dlat = rlat2 - rlat1
    dlon = rlon2 - rlon1
    a = math.sin(dlat / 2) ** 2 + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


@dataclass(frozen=True)
class LotLocation:
    lot_id: str
    lat: float
    lon: float


CANDIDATE_RADII_M = (100, 250, 500, 1000)


@dataclass(frozen=True)
class ClusterDensity:
    radius_m: int
    count: int
    lot_ids: tuple[str, ...]


def nearby_lots(
    target: LotLocation,
    all_lots: list[LotLocation],
    radius_m: int,
) -> list[tuple[LotLocation, float]]:
    """Return lots within radius_m of target, with distances."""
    result = []
    for lot in all_lots:
        if lot.lot_id == target.lot_id:
            continue
        d = haversine_m(target.lat, target.lon, lot.lat, lot.lon)
        if d <= radius_m:
            result.append((lot, d))
    return sorted(result, key=lambda x: x[1])


def cluster_density(
    target: LotLocation,
    all_lots: list[LotLocation],
    radii: tuple[int, ...] = CANDIDATE_RADII_M,
) -> list[ClusterDensity]:
    """Compute parking density at multiple radii around a target lot."""
    results = []
    for r in radii:
        near = nearby_lots(target, all_lots, r)
        results.append(
            ClusterDensity(
                radius_m=r,
                count=len(near),
                lot_ids=tuple(lot.lot_id for lot, _ in near),
            )
        )
    return results


def alternative_parking_density(
    target: LotLocation,
    all_lots: list[LotLocation],
    radius_m: int = 500,
) -> float:
    """Fraction of nearby lots relative to total lots (0-1)."""
    if len(all_lots) <= 1:
        return 0.0
    near = nearby_lots(target, all_lots, radius_m)
    return len(near) / (len(all_lots) - 1)
