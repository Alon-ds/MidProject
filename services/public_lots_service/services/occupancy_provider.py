from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.models import LotStat, LotStatus, OccupancySnapshot

# LotStat rows are keyed by Asia/Jerusalem local weekday (Mon=0) and hour.
LOCAL_TZ = ZoneInfo("Asia/Jerusalem")
STALE_AFTER = timedelta(minutes=10)  # older live readings are flagged is_stale
SNAPSHOT_MAX_AGE = timedelta(minutes=60)  # older snapshots are ignored (-> forecast)
FORECAST_AFTER = timedelta(minutes=30)  # a start time further out than this is forecast-only
FORECAST_CONFIDENCE = 0.6
FULL_THRESHOLD = 0.9
LIMITED_THRESHOLD = 0.6


@dataclass(frozen=True)
class OccupancyReading:
    status: LotStatus
    confidence: float
    # "sample" = bundled demo data (scripts/seed_lots.py fallback), never a real reading.
    source: Literal["live", "sample", "forecast", "none"]
    is_stale: bool
    freshness_minutes: float | None = None
    free_spots: int | None = None  # exact count, only from a gate camera
    observed_at: datetime | None = None
    fetched_at: datetime | None = None


def _forecast_status(avg_occupancy: float) -> LotStatus:
    if avg_occupancy >= FULL_THRESHOLD:
        return LotStatus.FULL
    if avg_occupancy >= LIMITED_THRESHOLD:
        return LotStatus.LIMITED
    return LotStatus.AVAILABLE


async def _forecast(session: AsyncSession, lot_id: str, at: datetime) -> OccupancyReading | None:
    local = (at if at.tzinfo else at.replace(tzinfo=UTC)).astimezone(LOCAL_TZ)
    stat = (
        await session.execute(
            select(LotStat)
            .where(
                LotStat.lot_id == lot_id,
                LotStat.day_of_week == local.weekday(),
                LotStat.hour == local.hour,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if stat is None:
        return None
    return OccupancyReading(
        status=_forecast_status(stat.avg_occupancy),
        confidence=FORECAST_CONFIDENCE,
        source="forecast",
        is_stale=False,
    )


async def get_occupancy(
    session: AsyncSession, lot_id: str, at: datetime, now: datetime | None = None
) -> OccupancyReading:
    """Occupancy of a lot for the arrival time ``at``.

    * ``at`` more than 30 minutes ahead of ``now``: the LotStat forecast only (a current reading
      says nothing about then); no forecast -> unknown.
    * Otherwise the latest snapshot: <= 10 min fresh, 10-60 min live but ``is_stale``.
    * A snapshot that is UNKNOWN or older than 60 min counts as missing -> forecast -> unknown.
    """
    now = now or datetime.now(UTC)
    at = at if at.tzinfo else at.replace(tzinfo=UTC)
    unknown = OccupancyReading(
        status=LotStatus.UNKNOWN, confidence=0.0, source="none", is_stale=False
    )
    if at - now > FORECAST_AFTER:
        return await _forecast(session, lot_id, at) or unknown

    snapshot = (
        await session.execute(
            select(OccupancySnapshot)
            .where(OccupancySnapshot.lot_id == lot_id)
            .order_by(OccupancySnapshot.fetched_at.desc(), OccupancySnapshot.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if snapshot is not None and snapshot.status != LotStatus.UNKNOWN:
        age = now - snapshot.observed_at
        if timedelta(0) <= age <= SNAPSHOT_MAX_AGE:
            return OccupancyReading(
                status=snapshot.status,
                confidence=snapshot.confidence,
                source="sample" if snapshot.source == "sample" else "live",
                is_stale=age > STALE_AFTER,
                freshness_minutes=age.total_seconds() / 60,
                free_spots=snapshot.free_spots,
                observed_at=snapshot.observed_at,
                fetched_at=snapshot.fetched_at,
            )
    return await _forecast(session, lot_id, at) or unknown
