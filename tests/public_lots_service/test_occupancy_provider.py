from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from services.public_lots_service.services.occupancy_provider import get_occupancy
from services.shared.models import LotStat, LotStatus
from tests.public_lots_service.conftest import add_lot, add_snapshot


async def test_live_reading_used_when_fresh(db_session: AsyncSession):
    await add_lot(db_session, "lot1", 32.08, 34.78)
    await add_snapshot(db_session, "lot1", minutes_ago=5, status=LotStatus.LIMITED)
    reading = await get_occupancy(db_session, "lot1", datetime.now(UTC))
    assert reading.source == "live"
    assert reading.is_stale is False
    assert reading.status == LotStatus.LIMITED
    assert reading.confidence == 1.0
    assert 4.9 < (reading.freshness_minutes or 0) < 5.5


async def test_stale_reading_flagged(db_session: AsyncSession):
    await add_lot(db_session, "lot1", 32.08, 34.78)
    await add_snapshot(db_session, "lot1", minutes_ago=11)
    reading = await get_occupancy(db_session, "lot1", datetime.now(UTC))
    assert reading.source == "live"
    assert reading.is_stale is True


async def test_staleness_boundary_is_ten_minutes(db_session: AsyncSession):
    await add_lot(db_session, "fresh", 32.08, 34.78)
    await add_lot(db_session, "old", 32.08, 34.78)
    await add_snapshot(db_session, "fresh", minutes_ago=9.5)
    await add_snapshot(db_session, "old", minutes_ago=10.5)
    now = datetime.now(UTC)
    assert (await get_occupancy(db_session, "fresh", now)).is_stale is False
    assert (await get_occupancy(db_session, "old", now)).is_stale is True


async def test_forecast_used_when_no_live(db_session: AsyncSession):
    await add_lot(db_session, "lot1", 32.08, 34.78)
    at = datetime(2026, 11, 30, 7, 15, tzinfo=UTC)  # Monday 09:15 in Asia/Jerusalem (UTC+2)
    db_session.add(
        LotStat(lot_id="lot1", day_of_week=0, hour=9, avg_occupancy=0.95, sample_count=40)
    )
    db_session.add(
        LotStat(lot_id="lot1", day_of_week=0, hour=10, avg_occupancy=0.1, sample_count=40)
    )
    await db_session.flush()
    reading = await get_occupancy(db_session, "lot1", at)
    assert reading.source == "forecast"
    assert reading.status == LotStatus.FULL
    assert 0 < reading.confidence < 1.0
    assert reading.is_stale is False


async def test_unknown_when_nothing(db_session: AsyncSession):
    await add_lot(db_session, "lot1", 32.08, 34.78)
    reading = await get_occupancy(db_session, "lot1", datetime.now(UTC))
    assert reading.status == LotStatus.UNKNOWN
    assert reading.confidence == 0.0
    assert reading.source == "none"
    assert reading.is_stale is False


async def test_forecast_keyed_by_local_time_across_dst(db_session: AsyncSession):
    await add_lot(db_session, "lot1", 32.08, 34.78)
    db_session.add(
        LotStat(lot_id="lot1", day_of_week=0, hour=9, avg_occupancy=0.95, sample_count=40)
    )
    db_session.add(
        LotStat(lot_id="lot1", day_of_week=0, hour=10, avg_occupancy=0.1, sample_count=40)
    )
    await db_session.flush()
    # Summer (UTC+3): 07:15 UTC is 10:15 local -> the hour-10 row.
    summer = await get_occupancy(db_session, "lot1", datetime(2026, 6, 15, 7, 15, tzinfo=UTC))
    assert summer.status == LotStatus.AVAILABLE
    # Late Sunday UTC is already Monday in Tel Aviv: Sun 22:30 UTC (winter) = Mon 00:30 local.
    db_session.add(
        LotStat(lot_id="lot1", day_of_week=0, hour=0, avg_occupancy=0.95, sample_count=40)
    )
    await db_session.flush()
    late = await get_occupancy(db_session, "lot1", datetime(2026, 11, 29, 22, 30, tzinfo=UTC))
    assert late.status == LotStatus.FULL
