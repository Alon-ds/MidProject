"""Seed public lots, current snapshots and synthetic LotStat history.

Usage: ``python -m scripts.seed_lots`` (uses DATABASE_URL). Tries the Tel Aviv GIS layer
first and falls back to the bundled sample data (snapshot source "sample", ENV=dev only) if it
returns nothing.
"""

import asyncio
import json
import logging
import random
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from services.public_lots_service.services.gis_client import GISLotRaw, fetch_layer_970
from services.public_lots_service.services.ingestion import ingest_lots, lot_id_for
from services.shared.config import settings
from services.shared.database import SessionLocal
from services.shared.models import LotStat, LotStatus

logger = logging.getLogger(__name__)

SAMPLE_PATH = Path(__file__).parent / "data" / "tlv_lots_sample.json"
SEED = 42


def load_sample() -> list[GISLotRaw]:
    data = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
    return [GISLotRaw(**{**row, "status": LotStatus(row["status"])}) for row in data["lots"]]


def synthetic_stats(lot_ids: list[str], seed: int = SEED) -> list[LotStat]:
    """Deterministic occupancy for every weekday x hour: busy 8-19h on weekdays.

    Keys are Asia/Jerusalem local time (Mon=0), matching the forecast lookup.
    """
    rng = random.Random(seed)
    stats: list[LotStat] = []
    for lot_id in lot_ids:
        base = rng.uniform(0.3, 0.6)
        for day in range(7):
            for hour in range(24):
                daytime = 8 <= hour <= 19
                peak = 0.35 if daytime and day < 5 else 0.15 if daytime else -0.2
                avg = min(1.0, max(0.0, base + peak + rng.uniform(-0.1, 0.1)))
                stats.append(
                    LotStat(
                        lot_id=lot_id,
                        day_of_week=day,
                        hour=hour,
                        avg_occupancy=round(avg, 3),
                        sample_count=rng.randint(20, 60),
                    )
                )
    return stats


async def seed(session: AsyncSession) -> dict[str, int]:
    raws = await fetch_layer_970()
    source = "live"
    if not raws:
        if settings.ENV != "dev":
            raise SystemExit(
                "GIS returned no lots and the bundled sample data is only allowed when ENV=dev; "
                "refusing to seed sample data as real. Fix GIS access (see docs/deployment.md)."
            )
        logger.warning("GIS returned no lots; using bundled SAMPLE data (snapshots: 'sample')")
        raws = load_sample()
        source = "sample"
    counts = await ingest_lots(session, raws, source=source)
    lot_ids = [lot_id_for(r.lot_id) for r in raws]
    await session.execute(delete(LotStat).where(LotStat.lot_id.in_(lot_ids)))
    session.add_all(synthetic_stats(lot_ids))
    await session.commit()
    return {**counts, "lot_stats": len(lot_ids) * 7 * 24}


async def main() -> None:
    async with SessionLocal() as session:
        print(await seed(session))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
