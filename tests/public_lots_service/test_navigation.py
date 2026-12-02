from datetime import UTC, datetime, timedelta

import pytest

from services.public_lots_service.services.navigation_provider import driving_eta
from services.shared.errors import AppError


class RoutesClient:
    def __init__(self, response: dict | None = None) -> None:
        self.response = (
            response if response is not None else {"Routes": [{"Summary": {"Duration": 1860}}]}
        )
        self.request: dict | None = None

    def calculate_routes(self, **kwargs: object) -> dict:
        self.request = kwargs
        return self.response


@pytest.mark.asyncio
async def test_aws_route_uses_selected_departure_and_traffic() -> None:
    client = RoutesClient()
    departure = datetime(2026, 12, 2, 16, 0, tzinfo=UTC)
    duration, arrival = await driving_eta(client, (31.9, 34.8), (32.1, 34.8), departure)
    assert client.request == {
        "Origin": [34.8, 31.9],
        "Destination": [34.8, 32.1],
        "DepartureTime": departure,
        "TravelMode": "Car",
        "Traffic": {"Usage": "UseTrafficData"},
    }
    assert duration == 1860
    assert arrival == departure + timedelta(minutes=31)


@pytest.mark.asyncio
async def test_missing_duration_is_unavailable() -> None:
    with pytest.raises(AppError) as error:
        await driving_eta(
            RoutesClient({"Routes": []}), (31.9, 34.8), (32.1, 34.8), datetime.now(UTC)
        )
    assert error.value.status == 502
