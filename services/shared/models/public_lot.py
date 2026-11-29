import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from services.shared.database import Base
from services.shared.models.user import DEFAULT_CITY


class LotStatus(enum.StrEnum):
    AVAILABLE = "AVAILABLE"
    LIMITED = "LIMITED"
    FULL = "FULL"
    CLOSED = "CLOSED"
    UNKNOWN = "UNKNOWN"


class PublicLot(Base):
    __tablename__ = "public_lots"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    source_id: Mapped[str] = mapped_column(String, index=True)
    name: Mapped[str] = mapped_column(String)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    status: Mapped[LotStatus] = mapped_column(
        Enum(LotStatus, name="lot_status"), default=LotStatus.UNKNOWN
    )
    city: Mapped[str] = mapped_column(String, default=DEFAULT_CITY, index=True)
    tariff_day: Mapped[float | None] = mapped_column(Float, default=None)
    tariff_night: Mapped[float | None] = mapped_column(Float, default=None)


class OccupancySnapshot(Base):
    __tablename__ = "occupancy_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    lot_id: Mapped[str] = mapped_column(ForeignKey("public_lots.id"), index=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[LotStatus] = mapped_column(Enum(LotStatus, name="lot_status"))
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    source: Mapped[str] = mapped_column(String)


class LotStat(Base):
    """Average occupancy per lot, weekday (Mon=0) and hour; keys are Asia/Jerusalem local time."""

    __tablename__ = "lot_stats"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    lot_id: Mapped[str] = mapped_column(ForeignKey("public_lots.id"), index=True)
    day_of_week: Mapped[int]
    hour: Mapped[int]
    avg_occupancy: Mapped[float] = mapped_column(Float)
    sample_count: Mapped[int] = mapped_column(default=0)
