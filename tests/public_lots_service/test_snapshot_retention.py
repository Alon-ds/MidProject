from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.public_lots_service.services.forecast_training import (
    HISTORY_WINDOW,
    prune_old_snapshots,
)
from services.shared.models import LotStatus, OccupancySnapshot
from tests.public_lots_service.conftest import CENTER, add_lot


async def test_retention_deletes_only_observations_older_than_90_days(
    db_session: AsyncSession,
) -> None:
    now = datetime(2026, 11, 30, 12, tzinfo=UTC)
    lot = await add_lot(db_session, "retention", *CENTER)
    boundary = now - HISTORY_WINDOW
    observations = [
        (boundary - timedelta(seconds=1), "live"),
        (boundary - timedelta(days=1), "sample"),
        (boundary, "live"),
        (boundary + timedelta(seconds=1), "live"),
    ]
    for observed_at, source in observations:
        db_session.add(
            OccupancySnapshot(
                lot_id=lot.id,
                observed_at=observed_at,
                fetched_at=now,
                status=LotStatus.AVAILABLE,
                confidence=1,
                source=source,
            )
        )
    await db_session.flush()

    assert await prune_old_snapshots(db_session, now) == 2
    remaining = (
        await db_session.scalars(
            select(OccupancySnapshot)
            .where(OccupancySnapshot.lot_id == lot.id)
            .order_by(OccupancySnapshot.observed_at)
        )
    ).all()
    assert [row.observed_at for row in remaining] == [
        boundary,
        boundary + timedelta(seconds=1),
    ]
    assert await prune_old_snapshots(db_session, now) == 0


async def test_retention_does_not_remove_current_unknown_observation(
    db_session: AsyncSession,
) -> None:
    now = datetime(2026, 11, 30, 12, tzinfo=UTC)
    lot = await add_lot(db_session, "unknown-retention", *CENTER)
    db_session.add(
        OccupancySnapshot(
            lot_id=lot.id,
            observed_at=now,
            fetched_at=now,
            status=LotStatus.UNKNOWN,
            confidence=0,
            source="live",
        )
    )
    await db_session.flush()

    assert await prune_old_snapshots(db_session, now) == 0
    rows = (
        await db_session.scalars(
            select(OccupancySnapshot).where(OccupancySnapshot.lot_id == lot.id)
        )
    ).all()
    assert len(rows) == 1
    assert rows[0].status == LotStatus.UNKNOWN
