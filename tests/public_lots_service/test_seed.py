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
