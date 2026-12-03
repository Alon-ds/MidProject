import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.errors import FORBIDDEN, NOT_FOUND, AppError
from services.shared.models import SavedLocation, User
from services.shared.schemas.user import SavedLocationCreate, SavedLocationOut


def to_out(loc: SavedLocation) -> SavedLocationOut:
    return SavedLocationOut(
        id=loc.id,
        slot=loc.slot,
        name=loc.name,
        address=loc.address,
        lat=loc.lat,
        lon=loc.lon,
    )


async def _owned(session: AsyncSession, user: User, loc_id: uuid.UUID) -> SavedLocation:
    loc = await session.get(SavedLocation, loc_id)
    if loc is None:
        raise AppError(NOT_FOUND, "Saved location not found", 404)
    if loc.user_id != user.id:
        raise AppError(FORBIDDEN, "Saved location belongs to another user", 403)
    return loc


async def list_saved_locations(session: AsyncSession, user: User) -> list[SavedLocation]:
    result = await session.execute(
        select(SavedLocation)
        .where(SavedLocation.user_id == user.id)
        .order_by(SavedLocation.created_at)
    )
    return list(result.scalars())


async def upsert_saved_location(
    session: AsyncSession, user: User, data: SavedLocationCreate
) -> SavedLocation:
    if data.slot is not None:
        # Enforce unique slot per user: replace any existing entry for this slot
        await session.execute(
            delete(SavedLocation).where(
                SavedLocation.user_id == user.id,
                SavedLocation.slot == data.slot,
            )
        )
        await session.flush()

    loc = SavedLocation(
        user_id=user.id,
        slot=data.slot,
        name=data.name,
        address=data.address,
        lat=data.lat,
        lon=data.lon,
    )
    session.add(loc)
    await session.commit()
    return loc


async def update_saved_location(
    session: AsyncSession, user: User, loc_id: uuid.UUID, data: SavedLocationCreate
) -> SavedLocation:
    loc = await _owned(session, user, loc_id)
    loc.name = data.name
    loc.address = data.address
    loc.lat = data.lat
    loc.lon = data.lon
    # slot is immutable after creation
    await session.commit()
    return loc


async def delete_saved_location(session: AsyncSession, user: User, loc_id: uuid.UUID) -> None:
    loc = await _owned(session, user, loc_id)
    await session.delete(loc)
    await session.commit()
