import logging
from dataclasses import dataclass
from typing import Any

import httpx

from services.shared.config import settings
from services.shared.models import LotStatus

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 10.0
QUERY_PARAMS = {"where": "1=1", "outFields": "*", "f": "json", "outSR": "4326"}

# Attribute names of Tel Aviv GIS layer 970.
FIELD_MAP = {
    "lot_id": "code_achoza",
    "name": "shem_chenyon",
    "status": "status_chenyon",
    "address": "ktovet",
    "observed_at": "tr_status_chenyon",
    "capacity": "mispar_mekomot_bchenyon",
    "tariff_day": "taarif_yom",
    "tariff_night": "taarif_layla",
    "tariff_daily": "taarif_yomi",
    "tariff_notes": "hearot_taarif",
    "opening_hours": "chalon_zman_chenyon_patoach",
}

# Source availability labels to LotStatus. Unknown labels map to UNKNOWN.
STATUS_MAP = {
    "\u05e4\u05e0\u05d5\u05d9": LotStatus.AVAILABLE,
    "\u05de\u05e2\u05d8": LotStatus.LIMITED,
    "\u05de\u05e2\u05d8 \u05de\u05e7\u05d5\u05de\u05d5\u05ea": LotStatus.LIMITED,
    "\u05de\u05dc\u05d0": LotStatus.FULL,
    "\u05e1\u05d2\u05d5\u05e8": LotStatus.CLOSED,
}


@dataclass
class GISLotRaw:
    lot_id: str
    name: str
    lat: float
    lon: float
    status: LotStatus
    tariff_day: float | None = None
    tariff_night: float | None = None
    address: str | None = None
    observed_at: int | None = None
    capacity: int | None = None
    tariff_daily: float | None = None
    tariff_notes: str | None = None
    opening_hours: str | None = None
    tariff_day_text: str | None = None
    tariff_night_text: str | None = None
    tariff_daily_text: str | None = None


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
        address=attrs.get(FIELD_MAP["address"]),
        observed_at=attrs.get(FIELD_MAP["observed_at"]),
        capacity=attrs.get(FIELD_MAP["capacity"]),
        tariff_day=_to_float(attrs.get(FIELD_MAP["tariff_day"])),
        tariff_night=_to_float(attrs.get(FIELD_MAP["tariff_night"])),
        tariff_daily=_to_float(attrs.get(FIELD_MAP["tariff_daily"])),
        tariff_notes=attrs.get(FIELD_MAP["tariff_notes"]),
        opening_hours=attrs.get(FIELD_MAP["opening_hours"]),
        tariff_day_text=attrs.get(FIELD_MAP["tariff_day"]) or None,
        tariff_night_text=attrs.get(FIELD_MAP["tariff_night"]) or None,
        tariff_daily_text=attrs.get(FIELD_MAP["tariff_daily"]) or None,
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
