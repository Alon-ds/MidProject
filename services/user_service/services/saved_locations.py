import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.errors import FORBIDDEN, NOT_FOUND, AppError
from services.shared.models import SavedLocation, User
from services.shared.schemas.user import SavedLocationCreate, SavedLocationOut


def to_out(location: SavedLocation) -> SavedLocationOut:
    return SavedLocationOut.model_validate(location)


async def list_locations(session: AsyncSession, user: User) -> list[SavedLocation]:
    result = await session.execute(
        select(SavedLocation).where(SavedLocation.user_id == user.id).order_by(SavedLocation.key)
    )
    return list(result.scalars())


async def create_location(
    session: AsyncSession, user: User, data: SavedLocationCreate
) -> SavedLocation:
    existing = await session.scalar(
        select(SavedLocation).where(SavedLocation.user_id == user.id, SavedLocation.key == data.key)
    )
    if existing is not None:
        existing.name = data.name
        existing.address = data.address
        existing.lat = data.lat
        existing.lon = data.lon
        await session.commit()
        return existing
    location = SavedLocation(user_id=user.id, **data.model_dump())
    session.add(location)
    await session.commit()
    return location


async def update_location(
    session: AsyncSession, user: User, location_id: uuid.UUID, data: SavedLocationCreate
) -> SavedLocation:
    location = await session.get(SavedLocation, location_id)
    if location is None:
        raise AppError(NOT_FOUND, "Saved location not found", 404)
    if location.user_id != user.id:
        raise AppError(FORBIDDEN, "Saved location belongs to another user", 403)
    for key, value in data.model_dump().items():
        setattr(location, key, value)
    await session.commit()
    return location


async def delete_location(session: AsyncSession, user: User, location_id: uuid.UUID) -> None:
    location = await session.get(SavedLocation, location_id)
    if location is None:
        raise AppError(NOT_FOUND, "Saved location not found", 404)
    if location.user_id != user.id:
        raise AppError(FORBIDDEN, "Saved location belongs to another user", 403)
    await session.delete(location)
    await session.commit()
