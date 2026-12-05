"""Authenticated route estimate endpoint."""

import asyncio
from datetime import UTC, datetime
from typing import Annotated

import boto3
from botocore.config import Config
from fastapi import APIRouter, Depends
from pydantic import AwareDatetime, BaseModel, Field

from services.public_lots_service.services.navigation_provider import driving_eta
from services.shared.auth import get_current_user
from services.shared.config import settings
from services.shared.errors import AppError
from services.shared.models import User

router = APIRouter(prefix="/v1/navigation", tags=["navigation"])
_route_semaphore = asyncio.Semaphore(4)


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
    source: str = "amazon_location_routes"


@router.post("/driving-eta")
async def estimate_route(
    request: RouteRequest, _user: Annotated[User, Depends(get_current_user)]
) -> RouteEstimate:
    if not settings.SEARCH_V2_ROUTING_ENABLED:
        raise AppError("ROUTES_DISABLED", "Route estimation is disabled by server policy", 503)
    departure = request.departure_at or datetime.now(UTC)
    client = boto3.client(
        "geo-routes",
        region_name=settings.AWS_REGION,
        config=Config(connect_timeout=3, read_timeout=5, retries={"max_attempts": 1}),
    )
    async with _route_semaphore:
        seconds, arrival = await asyncio.wait_for(
            driving_eta(
                client,
                (request.origin.lat, request.origin.lon),
                (request.destination.lat, request.destination.lon),
                departure,
            ),
            timeout=settings.SEARCH_V2_ROUTE_TIMEOUT_SECONDS,
        )
    return RouteEstimate(
        departure_at=departure.astimezone(UTC), arrival_at=arrival, duration_seconds=seconds
    )
