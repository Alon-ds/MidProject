from datetime import UTC, datetime

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from services.public_lots_service.services.gis_client import GISLotRaw
from services.shared.models import LotStatus, OccupancySnapshot, PublicLot
from services.shared.models.user import DEFAULT_CITY

LOT_ID_PREFIX = "tlv_"


def lot_id_for(source_id: str) -> str:
    return f"{LOT_ID_PREFIX}{source_id}"


async def ingest_lots(
    session: AsyncSession,
    raws: list[GISLotRaw],
    now: datetime | None = None,
    source: str = "live",
) -> dict[str, int]:
    """Upsert lots and record one snapshot per lot (``source``: live | sample). Commits."""
    now = now or datetime.now(UTC)
    for raw in raws:
        values = {
            "id": lot_id_for(raw.lot_id),
            "source_id": raw.lot_id,
            "name": raw.name,
            "lat": raw.lat,
            "lon": raw.lon,
            "status": raw.status,
            "city": DEFAULT_CITY,
            "tariff_day": raw.tariff_day,
            "tariff_night": raw.tariff_night,
        }
        stmt = insert(PublicLot).values(**values)
        update = {k: v for k, v in values.items() if k not in ("id", "city")}
        await session.execute(stmt.on_conflict_do_update(index_elements=["id"], set_=update))
        session.add(
            OccupancySnapshot(
                lot_id=values["id"],
                observed_at=now,
                fetched_at=now,
                status=raw.status,
                confidence=0.0 if raw.status == LotStatus.UNKNOWN else 1.0,
                source=source,
            )
        )
    await session.commit()
    return {"lots_upserted": len(raws), "snapshots_created": len(raws)}
