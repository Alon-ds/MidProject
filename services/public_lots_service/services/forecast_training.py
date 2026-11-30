"""Build coarse parking forecasts from unique real provider observations."""

from collections import defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.models import LotStat, LotStatus, OccupancySnapshot

LOCAL_TZ = ZoneInfo("Asia/Jerusalem")
HISTORY_WINDOW = timedelta(days=90)
MIN_SAMPLES = 3
OCCUPANCY_VALUE = {
    LotStatus.AVAILABLE: 0.25,
    LotStatus.LIMITED: 0.75,
    LotStatus.FULL: 1.0,
}


async def refresh_real_stats(
    session: AsyncSession, lot_ids: list[str], now: datetime
) -> int:
    """Replace affected forecast bins using distinct live source observations."""
    if not lot_ids:
        return 0
    rows = (
        await session.execute(
            select(OccupancySnapshot).where(
                OccupancySnapshot.lot_id.in_(lot_ids),
                OccupancySnapshot.source == "live",
                OccupancySnapshot.observed_at >= now - HISTORY_WINDOW,
                OccupancySnapshot.status.in_(tuple(OCCUPANCY_VALUE)),
            )
        )
    ).scalars()
    unique: dict[tuple[str, datetime], LotStatus] = {}
    for row in rows:
        unique[(row.lot_id, row.observed_at)] = row.status

    bins: dict[tuple[str, int, int], list[float]] = defaultdict(list)
    for (lot_id, observed_at), status in unique.items():
        local = observed_at.astimezone(LOCAL_TZ)
        bins[(lot_id, local.weekday(), local.hour)].append(OCCUPANCY_VALUE[status])

    await session.execute(delete(LotStat).where(LotStat.lot_id.in_(lot_ids)))
    stats = [
        LotStat(
            lot_id=lot_id,
            day_of_week=day,
            hour=hour,
            avg_occupancy=sum(values) / len(values),
            sample_count=len(values),
        )
        for (lot_id, day, hour), values in bins.items()
        if len(values) >= MIN_SAMPLES
    ]
    session.add_all(stats)
    return len(stats)
