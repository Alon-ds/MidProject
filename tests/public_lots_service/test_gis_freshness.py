from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.public_lots_service.services.gis_client import GISLotRaw
from services.public_lots_service.services.ingestion import ingest_lots
from services.public_lots_service.services.occupancy_provider import get_occupancy
from services.shared.models import LotStatus, OccupancySnapshot
from tests.public_lots_service.conftest import CENTER, add_lot, add_snapshot

OBSERVED = datetime(2026, 11, 29, 15, 22, 23, 300000, tzinfo=UTC)
LOCAL = ZoneInfo("Asia/Jerusalem")
EPOCH_MS = int(OBSERVED.astimezone(LOCAL).replace(tzinfo=UTC).timestamp() * 1000)


async def test_polling_same_observation_does_not_refresh_it(db_session: AsyncSession):
    raw = GISLotRaw("7", "Lot", *CENTER, LotStatus.LIMITED, observed_at=EPOCH_MS)
    await ingest_lots(db_session, [raw], now=OBSERVED)
    for minutes, source, stale in [(10, "live", False), (60, "live", True), (61, "none", False)]:
        polled = OBSERVED + timedelta(minutes=minutes)
        await ingest_lots(db_session, [raw], now=polled)
        snapshot = (
            await db_session.scalars(
                select(OccupancySnapshot).where(OccupancySnapshot.fetched_at == polled)
            )
        ).one()
        assert snapshot.observed_at == OBSERVED
        reading = await get_occupancy(db_session, "tlv_7", polled, now=polled)
        assert (reading.source, reading.is_stale) == (source, stale)
        assert reading.freshness_minutes == (None if source == "none" else minutes)


@pytest.mark.parametrize("invalid", [None, "bad", True, 10**100, EPOCH_MS + 60_001])
async def test_invalid_live_timestamp_supersedes_previous_reading(
    db_session: AsyncSession, invalid
):
    raw = GISLotRaw("7", "Lot", *CENTER, LotStatus.LIMITED, observed_at=EPOCH_MS)
    await ingest_lots(db_session, [raw], now=OBSERVED)
    polled = OBSERVED + timedelta(minutes=1)
    raw.observed_at = invalid
    await ingest_lots(db_session, [raw], now=polled)
    snapshot = (
        await db_session.scalars(
            select(OccupancySnapshot).where(OccupancySnapshot.fetched_at == polled)
        )
    ).one()
    assert (snapshot.status, snapshot.confidence) == (LotStatus.UNKNOWN, 0)
    reading = await get_occupancy(db_session, "tlv_7", polled, now=polled)
    assert (reading.status, reading.source, reading.freshness_minutes) == (
        LotStatus.UNKNOWN,
        "none",
        None,
    )


async def test_expired_status_hidden_in_lot_detail_and_search(
    db_session: AsyncSession, authed_client: httpx.AsyncClient
):
    lot = await add_lot(db_session, "expired", *CENTER)
    lot.status = LotStatus.AVAILABLE
    await add_snapshot(db_session, lot.id, minutes_ago=90)
    await db_session.commit()

    detail = await authed_client.get("/v1/lots/expired")
    search = await authed_client.get("/v1/lots/search", params={"lat": CENTER[0], "lon": CENTER[1]})
    assert detail.status_code == search.status_code == 200
    [match] = search.json()["lots"]
    for body in (detail.json(), match):
        assert (body["source"], body["status"], body["confidence"]) == ("none", "UNKNOWN", 0)
        assert body["freshness_minutes"] is None
