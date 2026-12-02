from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class ForecastReliability(StrEnum):
    high = "high"
    medium = "medium"
    low = "low"
    insufficient_data = "insufficient_data"


class PredictedStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    LIMITED = "LIMITED"
    FULL = "FULL"
    UNKNOWN = "UNKNOWN"


class ForecastRequestSchema(BaseModel):
    lot_id: str
    arrival_at: datetime


class ForecastResultSchema(BaseModel):
    lot_id: str
    arrival_at: datetime
    issued_at: datetime
    predicted_status: PredictedStatus
    availability_probability: float | None = None
    prediction_interval: tuple[float, float] | None = None
    reliability: ForecastReliability
    model_version: str
    evidence_volume: int
    contributing_factors: list[str]
