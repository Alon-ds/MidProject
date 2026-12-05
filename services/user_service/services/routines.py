import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.errors import FORBIDDEN, NOT_FOUND, AppError
from services.shared.models import Routine, User
from services.shared.schemas.user import RoutineCreate, RoutineOut


def to_out(r: Routine) -> RoutineOut:
    return RoutineOut(
        id=r.id,
        user_id=r.user_id,
        label=r.label,
        destination_lat=r.dest_lat,
        destination_lon=r.dest_lon,
        day_of_week=r.day_of_week,
        departure_time=f"{r.hour:02d}:{r.minute:02d}",
        city=r.city,
        enabled=r.enabled,
        origin_lat=r.origin_lat,
        origin_lon=r.origin_lon,
        days_of_week=r.days_of_week,
        duration_minutes=r.duration_minutes,
        max_budget_agorot=r.max_budget_agorot,
        radius_m=r.radius_m,
        parking_kind=r.parking_kind,
    )


def _apply(r: Routine, data: RoutineCreate) -> None:
    r.label = data.label
    r.dest_lat = data.destination_lat
    r.dest_lon = data.destination_lon
    r.day_of_week = data.day_of_week
    r.hour = int(data.departure_time[:2])
    r.minute = int(data.departure_time[3:])
    if "enabled" in data.model_fields_set:
        r.enabled = data.enabled
    if "origin_lat" in data.model_fields_set or "origin_lon" in data.model_fields_set:
        r.origin_lat = data.origin_lat
        r.origin_lon = data.origin_lon
    if "days_of_week" in data.model_fields_set:
        r.days_of_week = data.days_of_week
    if "duration_minutes" in data.model_fields_set:
        r.duration_minutes = data.duration_minutes
    if "max_budget_agorot" in data.model_fields_set:
        r.max_budget_agorot = data.max_budget_agorot
    if "radius_m" in data.model_fields_set:
        r.radius_m = data.radius_m
    if "parking_kind" in data.model_fields_set:
        r.parking_kind = data.parking_kind


async def _owned(session: AsyncSession, user: User, routine_id: uuid.UUID) -> Routine:
    routine = await session.get(Routine, routine_id)
    if routine is None:
        raise AppError(NOT_FOUND, "Routine not found", 404)
    if routine.user_id != user.id:
        raise AppError(FORBIDDEN, "Routine belongs to another user", 403)
    return routine


async def list_routines(session: AsyncSession, user: User) -> list[Routine]:
    result = await session.execute(
        select(Routine)
        .where(Routine.user_id == user.id)
        .order_by(Routine.day_of_week, Routine.hour)
    )
    return list(result.scalars())


async def create_routine(session: AsyncSession, user: User, data: RoutineCreate) -> Routine:
    routine = Routine(user_id=user.id)
    _apply(routine, data)
    session.add(routine)
    await session.commit()
    return routine


async def update_routine(
    session: AsyncSession, user: User, routine_id: uuid.UUID, data: RoutineCreate
) -> Routine:
    routine = await _owned(session, user, routine_id)
    _apply(routine, data)
    await session.commit()
    return routine


async def delete_routine(session: AsyncSession, user: User, routine_id: uuid.UUID) -> None:
    routine = await _owned(session, user, routine_id)
    await session.delete(routine)
    await session.commit()
