import uuid
from datetime import datetime
from decimal import Decimal
from typing import Self

from pydantic import AwareDatetime, BaseModel, Field, model_validator


class QuoteCreate(BaseModel):
    listing_id: uuid.UUID
    start_at: AwareDatetime
    end_at: AwareDatetime

    @model_validator(mode="after")
    def _end_after_start(self) -> Self:
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        return self


class QuoteOut(BaseModel):
    id: uuid.UUID
    listing_id: uuid.UUID
    start_at: datetime
    end_at: datetime
    total: Decimal
    expires_at: datetime


class BookingCreate(BaseModel):
    quote_id: uuid.UUID
    idempotency_key: str = Field(min_length=1, max_length=200)


class BookingOut(BaseModel):
    id: uuid.UUID
    listing_id: uuid.UUID
    start_at: datetime
    end_at: datetime
    status: str
    payment_status: str
    nav_lat: float
    nav_lon: float
    total: Decimal
