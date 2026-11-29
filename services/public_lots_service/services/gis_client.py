import logging
from dataclasses import dataclass
from typing import Any

import httpx

from services.shared.config import settings
from services.shared.models import LotStatus

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 10.0
QUERY_PARAMS = {"where": "1=1", "outFields": "*", "f": "json", "outSR": "4326"}

# Attribute names of Tel Aviv GIS layer 970. BEST EFFORT: these were NOT verified against the
# live layer (the host was unreachable when this was written) and MUST be checked against
# the real field list before relying on ingestion in production.
FIELD_MAP = {
    "lot_id": "oid_hanaya",
    "name": "shem_hanaya",
    "status": "status_hanaya",
    "tariff_day": "taarif_yom",
    "tariff_night": "taarif_layla",
}

# Hebrew availability labels -> LotStatus. Anything else (including "פעיל", "active")
# carries no availability information and maps to UNKNOWN.
STATUS_MAP = {
    "פנוי": LotStatus.AVAILABLE,
    "מעט מקומות": LotStatus.LIMITED,
    "מלא": LotStatus.FULL,
    "סגור": LotStatus.CLOSED,
}


@dataclass
class GISLotRaw:
    lot_id: str
    name: str
    lat: float
    lon: float
    status: LotStatus
    tariff_day: float | None
    tariff_night: float | None


def _to_float(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _parse_feature(feature: dict[str, Any]) -> GISLotRaw | None:
    attrs = feature.get("attributes") or {}
    geom = feature.get("geometry") or {}
    lot_id = attrs.get(FIELD_MAP["lot_id"])
    lon, lat = _to_float(geom.get("x")), _to_float(geom.get("y"))
    if lot_id is None or lat is None or lon is None:
        return None
    raw_status = attrs.get(FIELD_MAP["status"])
    return GISLotRaw(
        lot_id=str(lot_id),
        name=str(attrs.get(FIELD_MAP["name"]) or f"Lot {lot_id}"),
        lat=lat,
        lon=lon,
        status=STATUS_MAP.get(str(raw_status).strip(), LotStatus.UNKNOWN),
        tariff_day=_to_float(attrs.get(FIELD_MAP["tariff_day"])),
        tariff_night=_to_float(attrs.get(FIELD_MAP["tariff_night"])),
    )


async def fetch_layer_970(client: httpx.AsyncClient | None = None) -> list[GISLotRaw]:
    """Fetch parking lots from the Tel Aviv GIS; any failure degrades to an empty list."""
    owns_client = client is None
    http = client or httpx.AsyncClient(timeout=TIMEOUT_SECONDS)
    try:
        resp = await http.get(settings.GIS_LAYER_970_URL, params=QUERY_PARAMS)
        resp.raise_for_status()
        features = resp.json()["features"]
        lots = [lot for f in features if (lot := _parse_feature(f)) is not None]
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
        logger.warning("GIS layer 970 fetch failed: %s", exc)
        return []
    finally:
        if owns_client:
            await http.aclose()
    return lots
