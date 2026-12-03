"""Amazon Location Routes v2 boundary for traffic aware driving estimates."""

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from botocore.exceptions import BotoCoreError, ClientError

from services.shared.errors import AppError


class RoutesClient(Protocol):
    def calculate_routes(self, **kwargs: Any) -> dict[str, Any]: ...


@dataclass(frozen=True)
class RouteResult:
    duration_seconds: int
    arrival: datetime
    provider: str = "amazon_location_routes_v2"


async def driving_eta(
    client: RoutesClient,
    origin: tuple[float, float],
    destination: tuple[float, float],
    departure: datetime,
) -> tuple[int, datetime]:
    """Return AWS route duration and UTC arrival, without inventing a fallback."""
    departure_utc = departure.astimezone(UTC)
    try:
        result = await asyncio.to_thread(
            client.calculate_routes,
            Origin=[origin[1], origin[0]],
            Destination=[destination[1], destination[0]],
            DepartureTime=departure_utc.isoformat().replace("+00:00", "Z"),
            TravelMode="Car",
            Traffic={"Usage": "UseTrafficData"},
        )
        seconds = result["Routes"][0]["Summary"]["Duration"]
        if type(seconds) not in (int, float) or not 0 < seconds <= 86400:
            raise ValueError("Invalid route duration")
    except (BotoCoreError, ClientError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise AppError("ROUTES_UNAVAILABLE", "Route estimate is unavailable", 502) from exc
    duration_seconds = round(seconds)
    return duration_seconds, departure_utc + timedelta(seconds=duration_seconds)


async def walking_eta(
    client: RoutesClient,
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> RouteResult:
    """Pedestrian walking duration from lot to destination.

    Amazon Location Routes V2 supports TravelMode=Pedestrian.  Returns a
    RouteResult or raises AppError("ROUTES_UNAVAILABLE") — never fabricates a
    duration from straight-line distance.
    """
    try:
        result = await asyncio.to_thread(
            client.calculate_routes,
            Origin=[origin[1], origin[0]],
            Destination=[destination[1], destination[0]],
            TravelMode="Pedestrian",
        )
        seconds = result["Routes"][0]["Summary"]["Duration"]
        if type(seconds) not in (int, float) or not 0 < seconds <= 7200:
            raise ValueError("Invalid walking duration")
    except (BotoCoreError, ClientError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise AppError("ROUTES_UNAVAILABLE", "Walking estimate is unavailable", 502) from exc
    duration_seconds = round(seconds)
    return RouteResult(duration_seconds=duration_seconds, arrival=datetime.now(UTC))
