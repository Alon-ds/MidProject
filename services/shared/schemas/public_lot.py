from pydantic import BaseModel

from services.shared.models import LotStatus


class LotOut(BaseModel):
    id: str
    name: str
    lat: float
    lon: float
    city: str
    status: LotStatus
    source: str
    freshness_minutes: float | None = None
    is_stale: bool = False
    tariff_day: float | None = None
    tariff_night: float | None = None
    confidence: float
    # Gate-camera lots: total spots and the free spots in the latest live count.
    capacity: int | None = None
    free_spots: int | None = None
    distance_m: float | None = None
    score: float | None = None


class LotSearchResult(BaseModel):
    lots: list[LotOut]
    partial_error: str | None = None
