from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.public_lots_service.services.forecast_training import refresh_real_stats
from services.shared.models import LotStat, LotStatus, OccupancySnapshot
from tests.public_lots_service.conftest import CENTER, add_lot


async def test_training_requires_three_unique_real_observations(db_session: AsyncSession) -> None:
    lot = await add_lot(db_session, "history", *CENTER)
    now = datetime(2026, 11, 30, 10, tzinfo=UTC)
    for observed, status in [
        (now - timedelta(days=7), LotStatus.AVAILABLE),
        (now - timedelta(days=14), LotStatus.LIMITED),
        (now - timedelta(days=21), LotStatus.FULL),
    ]:
        for fetched_offset in (0, 2):
            db_session.add(
                OccupancySnapshot(
                    lot_id=lot.id,
                    observed_at=observed,
                    fetched_at=observed + timedelta(minutes=fetched_offset),
                    status=status,
                    confidence=1,
                    source="live",
                )
            )
    db_session.add(
        OccupancySnapshot(
            lot_id=lot.id,
            observed_at=now - timedelta(days=28),
            fetched_at=now - timedelta(days=28),
            status=LotStatus.FULL,
            confidence=1,
            source="sample",
        )
    )
    await db_session.flush()

    assert await refresh_real_stats(db_session, [lot.id], now) == 1
    stat = (await db_session.scalars(select(LotStat))).one()
    assert stat.sample_count == 3
    assert stat.avg_occupancy == (0.25 + 0.75 + 1.0) / 3


async def test_training_does_not_publish_thin_history(db_session: AsyncSession) -> None:
    lot = await add_lot(db_session, "thin", *CENTER)
    now = datetime(2026, 11, 30, 10, tzinfo=UTC)
    db_session.add(
        OccupancySnapshot(
            lot_id=lot.id,
            observed_at=now,
            fetched_at=now,
            status=LotStatus.AVAILABLE,
            confidence=1,
            source="live",
        )
    )
    await db_session.flush()
    assert await refresh_real_stats(db_session, [lot.id], now) == 0
    assert list(await db_session.scalars(select(LotStat))) == []
