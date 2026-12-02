"""Feature engineering: GIS status → ML features, with freshness tracking."""

import math
from datetime import UTC, datetime, timedelta, timezone
from math import cos, pi, sin

# Hebrew status_chenyon → occupancy fraction
STATUS_TO_OCCUPANCY: dict[str, float] = {
    "פנוי": 0.3,  # פנוי = vacant/available
    "מעט": 0.6,  # מעט = limited (few spots left)
    "מלא": 1.0,  # מלא = full
    "סגור": float("nan"),  # סגור = closed; exclude from training like unknown
    "פעיל": float("nan"),  # פעיל = active but status unknown
    "": float("nan"),
}

# Freshness threshold: GIS says refresh is ~2 min; beyond this we flag as stale
STALE_THRESHOLD_SECONDS = 600  # 10 min

JERUSALEM_TZ = timezone(timedelta(hours=2))  # conservative UTC+2 (winter)


def parse_uniqueid(uid: str) -> datetime | None:
    """Parse 'DD/MM/YYYY HH:MM:SS' (Jerusalem local) to a UTC-aware datetime.

    Returns None when uid is absent or malformed. We apply UTC+2 (winter
    minimum) as the conservative lower bound — freshness is a coarse signal.
    """
    if not uid:
        return None
    try:
        dt = datetime.strptime(uid, "%d/%m/%Y %H:%M:%S")
        return dt.replace(tzinfo=JERUSALEM_TZ)
    except ValueError:
        return None


def occupancy_from_attributes(attrs: dict) -> float:
    """Return 0.0–1.0 occupancy fraction, or NaN when status is unknown.

    Callers should check math.isnan(result) and treat unknown lots as
    unpredictable rather than available.
    """
    return STATUS_TO_OCCUPANCY.get(attrs.get("status_chenyon", ""), float("nan"))


def freshness_seconds(attrs: dict, now: datetime) -> float | None:
    """Seconds elapsed since the GIS UniqueId timestamp.

    Returns None when UniqueId is absent or unparseable.
    """
    ts = parse_uniqueid(attrs.get("UniqueId", ""))
    if ts is None:
        return None
    if now.tzinfo is None:
        now = now.replace(tzinfo=UTC)
    return (now - ts).total_seconds()


def is_stale(attrs: dict, now: datetime) -> bool:
    """True when the GIS reading is older than STALE_THRESHOLD_SECONDS or absent."""
    age = freshness_seconds(attrs, now)
    return age is None or age > STALE_THRESHOLD_SECONDS


def cyclic_hour(hour: int) -> tuple[float, float]:
    """Return (sin, cos) cyclic encoding of hour 0–23."""
    rad = hour * pi / 12
    return sin(rad), cos(rad)


def build_feature_vector(
    attrs: dict,
    weekday: int,
    holiday: float,
    event_pressure: float,
    neighbor_pressure: float,
    lot_zone: str,
    now: datetime,
) -> dict[str, float] | None:
    """Return a named feature dict for scikit-learn, or None on stale/unknown data.

    None means the lot should be excluded from this training row; cold-start
    callers must handle None by falling back to the seasonal mean.
    """
    if is_stale(attrs, now):
        return None
    occ = occupancy_from_attributes(attrs)
    if math.isnan(occ):
        return None

    hour = now.hour
    hour_sin, hour_cos = cyclic_hour(hour)
    return {
        "hour_sin": hour_sin,
        "hour_cos": hour_cos,
        "weekday": float(weekday),
        "nightlife": float(lot_zone == "nightlife"),
        "office": float(lot_zone == "office"),
        "culture": float(lot_zone == "culture"),
        "holiday": float(holiday),
        "event": float(event_pressure),
        "closure": 0.0,
        "neighbor_pressure": float(neighbor_pressure),
        "occupancy": occ,
    }
