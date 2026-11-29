from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from scripts import seed_lots
from services.shared.models import LotStat, PublicLot


async def test_seed_falls_back_to_sample_and_is_idempotent(db_session: AsyncSession, monkeypatch):
    async def no_gis() -> list:
        return []

    monkeypatch.setattr(seed_lots, "fetch_layer_970", no_gis)
    counts = await seed_lots.seed(db_session)
    await seed_lots.seed(db_session)
    n_lots = await db_session.scalar(select(func.count()).select_from(PublicLot))
    n_stats = await db_session.scalar(select(func.count()).select_from(LotStat))
    assert n_lots == counts["lots_upserted"] >= 15
    assert n_stats == n_lots * 7 * 24


async def test_sample_fallback_writes_sample_source_snapshots(
    db_session: AsyncSession, monkeypatch
):
    from services.shared.models import OccupancySnapshot

    async def no_gis() -> list:
        return []

    monkeypatch.setattr(seed_lots, "fetch_layer_970", no_gis)
    await seed_lots.seed(db_session)
    sources = set((await db_session.execute(select(OccupancySnapshot.source))).scalars().all())
    assert sources == {"sample"}


async def test_real_gis_data_keeps_live_source(db_session: AsyncSession, monkeypatch):
    from services.public_lots_service.services.gis_client import GISLotRaw
    from services.shared.models import LotStatus, OccupancySnapshot

    async def gis() -> list:
        return [GISLotRaw("1", "A", 32.07, 34.77, LotStatus.AVAILABLE, 10.0, 5.0)]

    monkeypatch.setattr(seed_lots, "fetch_layer_970", gis)
    await seed_lots.seed(db_session)
    sources = set((await db_session.execute(select(OccupancySnapshot.source))).scalars().all())
    assert sources == {"live"}


async def test_sample_fallback_refused_outside_dev(db_session: AsyncSession, monkeypatch):
    import pytest

    from services.shared.config import settings

    async def no_gis() -> list:
        return []

    monkeypatch.setattr(seed_lots, "fetch_layer_970", no_gis)
    monkeypatch.setattr(settings, "ENV", "prod")
    with pytest.raises(SystemExit) as exc:
        await seed_lots.seed(db_session)
    assert exc.value.code != 0
    assert await db_session.scalar(select(func.count()).select_from(PublicLot)) == 0
