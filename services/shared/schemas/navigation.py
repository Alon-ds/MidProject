from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class RouteQuality(StrEnum):
    best = "best"
    estimate = "estimate"
    unavailable = "unavailable"


class NavigationEtaSchema(BaseModel):
    duration_seconds: int
    duration_in_traffic_seconds: int | None = None
    distance_meters: int
    estimated_arrival_at: datetime
    calculated_at: datetime
    provider: str
    route_quality: RouteQuality
