"""Search V2 contract: typed request and ranked-recommendation response."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class ParkingKind(StrEnum):
    public = "public"
    private = "private"
    both = "both"


class AvailabilityTier(StrEnum):
    available = "AVAILABLE"
    limited = "LIMITED"
    full = "FULL"
    closed = "CLOSED"
    unknown = "UNKNOWN"


class AvailabilitySource(StrEnum):
    live = "live"
    forecast = "forecast"
    sample = "sample"
    none = "none"


class RouteStatus(StrEnum):
    exact = "exact"
    unavailable = "unavailable"


class PriceStatus(StrEnum):
    exact = "exact"
    unavailable = "unavailable"


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------


class CoordV2(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class SearchRequestV2(BaseModel):
    # Required
    destination: CoordV2

    # Optional origin — if absent, search is distance-only (no routing)
    origin: CoordV2 | None = None

    # Time window
    departure_at: datetime | None = None
    arrival_at: datetime | None = None
    exit_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=1, le=1440)  # max 24h

    # Spatial
    radius_m: int = Field(default=1000, ge=50, le=5000)
    city: str = "Tel Aviv"

    # Constraints
    max_total_agorot: int | None = Field(default=None, ge=0)
    parking_kind: ParkingKind = ParkingKind.both

    # Provider flags
    routing_enabled: bool = True  # set False to skip Amazon Location calls

    @model_validator(mode="after")
    def _require_time_anchor(self) -> SearchRequestV2:
        # At least departure or arrival must be set for time-aware pricing/routing
        # (absence is allowed; callers get distance-only results)
        return self


# ---------------------------------------------------------------------------
# Response
# ---------------------------------------------------------------------------


class JourneyLegSchema(BaseModel):
    """Duration for one leg of the journey (driving or walking)."""

    duration_seconds: int | None = None
    status: RouteStatus
    provider: str | None = None


class PriceEstimateSchema(BaseModel):
    total_agorot: int | None = None
    status: PriceStatus
    billed_hours: int | None = None
    capped_by_daily_maximum: bool = False
    unavailable_reason: str | None = None


class AvailabilityEvidenceSchema(BaseModel):
    tier: AvailabilityTier
    source: AvailabilitySource
    is_stale: bool = False
    freshness_minutes: float | None = None
    confidence: float


class RankingExplanationSchema(BaseModel):
    score: float = Field(ge=0.0, le=1.0)
    # Component scores (0–1 each)
    availability_score: float
    price_score: float
    drive_score: float
    walk_score: float
    distance_score: float
    # Human-readable reasons
    reasons: list[str]
    # Fields missing from this candidate
    missing: list[str]
    # Hard or soft limitations
    limitations: list[str]


class RecommendedLotSchema(BaseModel):
    # Identity
    lot_id: str
    name: str
    lat: float
    lon: float
    address: str | None = None

    # Timing
    parking_arrival_at: datetime | None = None  # when the driver arrives at the lot
    destination_arrival_at: datetime | None = None  # after walking from lot to destination

    # Journey legs
    driving: JourneyLegSchema
    walking: JourneyLegSchema

    # Price
    price: PriceEstimateSchema

    # Availability
    availability: AvailabilityEvidenceSchema

    # Raw
    distance_m: float

    # Explanation
    ranking: RankingExplanationSchema


class SearchResponseV2(BaseModel):
    recommendations: list[RecommendedLotSchema]  # up to 3
    total_candidates: int
    shortlisted: int
    routing_active: bool
    generated_at: datetime
    # Set when any hard constraint removed candidates
    constraint_messages: list[str] = []
    # Set when any provider degraded
    degradation_messages: list[str] = []
