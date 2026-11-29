import os
from collections.abc import AsyncGenerator, Callable

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

import services.shared.models  # noqa: F401  (register all tables on Base.metadata)
from services.shared.database import Base, get_session

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/just4park_test",
)


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession]:
    engine: AsyncEngine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
def async_client(
    db_session: AsyncSession,
) -> Callable[[FastAPI], httpx.AsyncClient]:
    """Factory: ``client = async_client(app)``; app's get_session uses the test session."""

    def make(app: FastAPI) -> httpx.AsyncClient:
        async def override() -> AsyncGenerator[AsyncSession]:
            yield db_session

        app.dependency_overrides[get_session] = override
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    return make
