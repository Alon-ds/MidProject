"""Amazon Location Routes v2 boundary for traffic aware driving estimates."""

from datetime import UTC, datetime
from typing import Any, Protocol

from botocore.exceptions import BotoCoreError, ClientError

from services.shared.errors import AppError


class RoutesClient(Protocol):
    def calculate_routes(self, **kwargs: Any) -> dict[str, Any]: ...


def driving_seconds(
    client: RoutesClient,
    origin: tuple[float, float],
    destination: tuple[float, float],
    departure: datetime,
) -> int:
    """Blocking AWS driving duration with traffic, without inventing a fallback.

    Call through ``routing_policy``, which enforces limits and runs it off the event loop.
    """
    try:
        result = client.calculate_routes(
            Origin=[origin[1], origin[0]],
            Destination=[destination[1], destination[0]],
            DepartureTime=departure.astimezone(UTC).isoformat().replace("+00:00", "Z"),
            TravelMode="Car",
            Traffic={"Usage": "UseTrafficData"},
        )
        seconds = result["Routes"][0]["Summary"]["Duration"]
        if type(seconds) not in (int, float) or not 0 < seconds <= 86400:
            raise ValueError("Invalid route duration")
    except (BotoCoreError, ClientError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise AppError("ROUTES_UNAVAILABLE", "Route estimate is unavailable", 502) from exc
    return round(seconds)


def walking_seconds(
    client: RoutesClient,
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> int:
    """Blocking pedestrian duration from lot to destination.

    Raises AppError("ROUTES_UNAVAILABLE") - never derives a duration from straight-line
    distance.
    """
    try:
        result = client.calculate_routes(
            Origin=[origin[1], origin[0]],
            Destination=[destination[1], destination[0]],
            TravelMode="Pedestrian",
        )
        seconds = result["Routes"][0]["Summary"]["Duration"]
        if type(seconds) not in (int, float) or not 0 < seconds <= 7200:
            raise ValueError("Invalid walking duration")
    except (BotoCoreError, ClientError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise AppError("ROUTES_UNAVAILABLE", "Walking estimate is unavailable", 502) from exc
    return round(seconds)
