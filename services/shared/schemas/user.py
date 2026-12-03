import re
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

_HHMM = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    roles: list[str]


class SavedLocationCreate(BaseModel):
    key: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    address: str = Field(min_length=1, max_length=240)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class SavedLocationOut(SavedLocationCreate):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID


class RoutineCreate(BaseModel):
    destination_lat: float = Field(ge=-90, le=90)
    destination_lon: float = Field(ge=-180, le=180)
    day_of_week: int = Field(ge=0, le=6)
    departure_time: str
    label: str = ""
    enabled: bool = True

    @field_validator("departure_time")
    @classmethod
    def _check_time(cls, v: str) -> str:
        if not _HHMM.match(v):
            raise ValueError("departure_time must be HH:MM (24h)")
        return v


class RoutineOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    label: str
    destination_lat: float
    destination_lon: float
    day_of_week: int
    departure_time: str
    city: str
    enabled: bool
