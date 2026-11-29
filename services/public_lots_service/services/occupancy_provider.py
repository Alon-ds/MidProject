from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.models import LotStat, LotStatus, OccupancySnapshot

# LotStat rows are keyed by Asia/Jerusalem local weekday (Mon=0) and hour.
LOCAL_TZ = ZoneInfo("Asia/Jerusalem")
STALE_AFTER = timedelta(minutes=10)
FORECAST_CONFIDENCE = 0.6
FULL_THRESHOLD = 0.9
LIMITED_THRESHOLD = 0.6


@dataclass(frozen=True)
class OccupancyReading:
    status: LotStatus
    confidence: float
    source: Literal["live", "forecast", "none"]
    is_stale: bool
    freshness_minutes: float | None = None


def _forecast_status(avg_occupancy: float) -> LotStatus:
    if avg_occupancy >= FULL_THRESHOLD:
        return LotStatus.FULL
    if avg_occupancy >= LIMITED_THRESHOLD:
        return LotStatus.LIMITED
    return LotStatus.AVAILABLE


async def get_occupancy(
    session: AsyncSession, lot_id: str, at: datetime, now: datetime | None = None
) -> OccupancyReading:
    """Latest live snapshot (flagged stale after 10 min) -> forecast from LotStat -> unknown."""
    now = now or datetime.now(UTC)
    snapshot = (
        await session.execute(
            select(OccupancySnapshot)
            .where(OccupancySnapshot.lot_id == lot_id)
            .order_by(OccupancySnapshot.fetched_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if snapshot is not None:
        age = now - snapshot.fetched_at
        return OccupancyReading(
            status=snapshot.status,
            confidence=snapshot.confidence,
            source="live",
            is_stale=age > STALE_AFTER,
            freshness_minutes=age.total_seconds() / 60,
        )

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
    if stat is not None:
        return OccupancyReading(
            status=_forecast_status(stat.avg_occupancy),
            confidence=FORECAST_CONFIDENCE,
            source="forecast",
            is_stale=False,
        )
    return OccupancyReading(status=LotStatus.UNKNOWN, confidence=0.0, source="none", is_stale=False)
