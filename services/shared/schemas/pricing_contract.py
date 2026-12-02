from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, field_validator


class CalculationStatus(StrEnum):
    exact = "exact"
    estimated = "estimated"
    unavailable = "unavailable"


class PriceLineItemSchema(BaseModel):
    label: str
    amount_agorot: int  # integer minor units


class PriceQuoteRequestSchema(BaseModel):
    lot_or_listing_id: str
    arrival_at: datetime
    exit_at: datetime
    tariff_version: str | None = None

    @field_validator("exit_at")
    @classmethod
    def exit_after_arrival(cls, v: datetime, info) -> datetime:
        if "arrival_at" in info.data and v <= info.data["arrival_at"]:
            raise ValueError("exit_at must be after arrival_at")
        return v


class PriceQuoteSchema(BaseModel):
    id: str
    lot_or_listing_id: str
    arrival_at: datetime
    exit_at: datetime
    total_agorot: int | None
    currency: Literal["ILS"] = "ILS"
    line_items: list[PriceLineItemSchema]
    tariff_source: str
    spans_midnight: bool
    spans_weekend: bool
    calculation_status: CalculationStatus
    valid_until: datetime
    unavailable_reason: str | None = None
