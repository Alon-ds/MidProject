"""Authenticated route estimate endpoint."""

from datetime import UTC, datetime
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends
from pydantic import AwareDatetime, BaseModel, Field

from services.public_lots_service.services.navigation_provider import driving_eta
from services.shared.auth import get_current_user
from services.shared.config import settings
from services.shared.models import User

router = APIRouter(prefix="/v1/navigation", tags=["navigation"])


class Coordinate(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class RouteRequest(BaseModel):
    origin: Coordinate
    destination: Coordinate
    departure_at: AwareDatetime | None = None


class RouteEstimate(BaseModel):
    departure_at: datetime
    arrival_at: datetime
    duration_seconds: int
    source: str = "google_routes"


@router.post("/driving-eta")
async def estimate_route(
    request: RouteRequest, _user: Annotated[User, Depends(get_current_user)]
) -> RouteEstimate:
    departure = request.departure_at or datetime.now(UTC)
    async with httpx.AsyncClient(timeout=5.0) as client:
        seconds, arrival = await driving_eta(
            client,
            settings.GOOGLE_MAPS_SERVER_KEY,
            (request.origin.lat, request.origin.lon),
            (request.destination.lat, request.destination.lon),
            departure,
        )
    return RouteEstimate(
        departure_at=departure.astimezone(UTC), arrival_at=arrival, duration_seconds=seconds
    )
