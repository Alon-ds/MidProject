"""Point-in-time event selection and spatial features."""

from dataclasses import dataclass
from datetime import datetime
from math import asin, cos, exp, radians, sin, sqrt


@dataclass(frozen=True)
class Event:
    key: str
    known_at: datetime
    starts_at: datetime
    ends_at: datetime
    lat: float
    lon: float
    cancelled: bool = False


def distance_m(lat: float, lon: float, other_lat: float, other_lon: float) -> float:
    a, b = radians(lat), radians(other_lat)
    h = sin((b - a) / 2) ** 2 + cos(a) * cos(b) * sin(radians(other_lon - lon) / 2) ** 2
    return 12742000 * asin(sqrt(min(1, max(0, h))))


def event_pressure(
    events: list[Event],
    issued_at: datetime,
    arrival_at: datetime,
    lat: float,
    lon: float,
) -> float:
    latest: dict[str, Event] = {}
    for event in events:
        if event.known_at <= issued_at and (
            event.key not in latest or latest[event.key].known_at < event.known_at
        ):
            latest[event.key] = event
    return sum(
        exp(-distance_m(lat, lon, e.lat, e.lon) / 650)
        for e in latest.values()
        if not e.cancelled
        and e.starts_at <= arrival_at
        and (e.ends_at is None or arrival_at <= e.ends_at)
    )


def explain_scenario(predict: object, features: dict, reference: dict) -> list[tuple[str, float]]:
    """One-at-a-time sensitivity, not SHAP or causal attribution."""
    base = float(predict(features))  # type: ignore[operator]
    return sorted(
        [
            (key, base - float(predict({**features, key: value})))  # type: ignore[operator]
            for key, value in reference.items()
        ],
        key=lambda pair: abs(pair[1]),
        reverse=True,
    )
