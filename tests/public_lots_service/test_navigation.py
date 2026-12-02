from datetime import UTC, datetime, timedelta

import httpx
import pytest

from services.public_lots_service.services.navigation_provider import driving_eta
from services.shared.errors import AppError


@pytest.mark.asyncio
async def test_route_duration_sets_arrival() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["X-Goog-FieldMask"] == "routes.duration"
        assert request.headers["X-Goog-Api-Key"] == "test-key"
        assert request.read().decode().count("TRAFFIC_AWARE") == 1
        return httpx.Response(200, json={"routes": [{"duration": "1860s"}]})

    departure = datetime(2026, 12, 2, 16, 0, tzinfo=UTC)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        duration, arrival = await driving_eta(
            client, "test-key", (31.9, 34.8), (32.1, 34.8), departure
        )
    assert duration == 1860
    assert arrival == departure + timedelta(minutes=31)


@pytest.mark.asyncio
async def test_missing_duration_is_unavailable() -> None:
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"routes": [{}]}))
    ) as client:
        with pytest.raises(AppError) as error:
            await driving_eta(client, "test-key", (31.9, 34.8), (32.1, 34.8), datetime.now(UTC))
    assert error.value.status == 502


@pytest.mark.asyncio
async def test_unconfigured_key_never_calls_provider() -> None:
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: pytest.fail("provider called"))
    ) as client:
        with pytest.raises(AppError) as error:
            await driving_eta(client, "", (31.9, 34.8), (32.1, 34.8), datetime.now(UTC))
    assert error.value.status == 503
