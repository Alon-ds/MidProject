import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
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
        existing = await session.scalar(
            select(SavedLocation).where(
                SavedLocation.user_id == user.id,
                SavedLocation.slot == data.slot,
            )
        )
        if existing is not None:
            existing.name = data.name.strip()
            existing.address = data.address.strip()
            existing.lat = data.lat
            existing.lon = data.lon
            await session.commit()
            return existing

    loc = SavedLocation(
        user_id=user.id,
        slot=data.slot,
        name=data.name.strip(),
        address=data.address.strip(),
        lat=data.lat,
        lon=data.lon,
    )
    session.add(loc)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        if data.slot is None:
            raise
        existing = await session.scalar(
            select(SavedLocation).where(
                SavedLocation.user_id == user.id,
                SavedLocation.slot == data.slot,
            )
        )
        if existing is None:
            raise
        existing.name = data.name.strip()
        existing.address = data.address.strip()
        existing.lat = data.lat
        existing.lon = data.lon
        await session.commit()
        return existing
    return loc


async def update_saved_location(
    session: AsyncSession, user: User, loc_id: uuid.UUID, data: SavedLocationCreate
) -> SavedLocation:
    loc = await _owned(session, user, loc_id)
    loc.name = data.name.strip()
    loc.address = data.address.strip()
    loc.lat = data.lat
    loc.lon = data.lon
    # slot is immutable after creation
    await session.commit()
    return loc


async def delete_saved_location(session: AsyncSession, user: User, loc_id: uuid.UUID) -> None:
    loc = await _owned(session, user, loc_id)
    await session.delete(loc)
    await session.commit()
