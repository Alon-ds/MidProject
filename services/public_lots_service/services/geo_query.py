"""PostgreSQL great-circle distance expression for parking-lot radius searches."""

from sqlalchemy import func
from sqlalchemy.sql.elements import ColumnElement

from services.shared.geo import EARTH_RADIUS_M
from services.shared.models import PublicLot


def distance_m(lat: float, lon: float) -> ColumnElement[float]:
    """Return a Haversine SQL expression in metres; clamp rounding near the poles."""
    lat_delta = func.radians(PublicLot.lat - lat)
    lon_delta = func.radians(PublicLot.lon - lon)
    half_lat = func.sin(lat_delta / 2)
    half_lon = func.sin(lon_delta / 2)
    a = (
        half_lat * half_lat
        + func.cos(func.radians(lat))
        * func.cos(func.radians(PublicLot.lat))
        * half_lon
        * half_lon
    )
    return 2 * EARTH_RADIUS_M * func.asin(func.sqrt(func.least(1.0, func.greatest(0.0, a))))
