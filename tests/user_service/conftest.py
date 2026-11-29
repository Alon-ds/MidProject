from collections.abc import AsyncGenerator, Awaitable, Callable

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.models import Routine, User
from services.user_service.main import app


@pytest.fixture
async def user_a(make_user: Callable[..., Awaitable[User]]) -> User:
    return await make_user(email="a@example.com")


@pytest.fixture
async def user_b(make_user: Callable[..., Awaitable[User]]) -> User:
    return await make_user(email="b@example.com")


@pytest.fixture
async def authed_client(
    authed_client_factory: Callable[..., httpx.AsyncClient], user_a: User
) -> AsyncGenerator[httpx.AsyncClient]:
    async with authed_client_factory(app, user_a) as client:
        yield client


@pytest.fixture
async def authed_client_b(
    authed_client_factory: Callable[..., httpx.AsyncClient], user_b: User
) -> AsyncGenerator[httpx.AsyncClient]:
    async with authed_client_factory(app, user_b) as client:
        yield client


@pytest.fixture
async def routine_of_a(db_session: AsyncSession, user_a: User) -> Routine:
    routine = Routine(
        user_id=user_a.id, label="work", day_of_week=1, hour=9, dest_lat=32.08, dest_lon=34.78
    )
    db_session.add(routine)
    await db_session.commit()
    return routine
