"""Google Routes boundary for traffic aware driving estimates."""

import re
from datetime import UTC, datetime, timedelta

import httpx

from services.shared.errors import AppError

ROUTES_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
DURATION = re.compile(r"^(\d+(?:\.\d+)?)s$")


async def driving_eta(
    client: httpx.AsyncClient,
    key: str,
    origin: tuple[float, float],
    destination: tuple[float, float],
    departure: datetime,
) -> tuple[int, datetime]:
    """Return provider duration and computed arrival; reject missing route data."""
    if not key:
        raise AppError("ROUTES_UNAVAILABLE", "Route estimates are not configured", 503)
    body = {
        "origin": {"location": {"latLng": {"latitude": origin[0], "longitude": origin[1]}}},
        "destination": {
            "location": {"latLng": {"latitude": destination[0], "longitude": destination[1]}}
        },
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_AWARE",
        "departureTime": departure.astimezone(UTC).isoformat(),
    }
    try:
        response = await client.post(
            ROUTES_URL,
            json=body,
            headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": "routes.duration"},
        )
        response.raise_for_status()
        routes = response.json().get("routes", [])
        match = DURATION.fullmatch(routes[0]["duration"]) if routes else None
        if match is None:
            raise ValueError("Missing route duration")
        seconds = float(match.group(1))
        if seconds <= 0 or seconds > 86400:
            raise ValueError("Invalid route duration")
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        raise AppError("ROUTES_UNAVAILABLE", "Route estimate is unavailable", 502) from exc
    duration_seconds = round(seconds)
    return duration_seconds, departure.astimezone(UTC) + timedelta(seconds=duration_seconds)
