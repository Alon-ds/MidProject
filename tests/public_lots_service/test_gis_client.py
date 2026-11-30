import json

import httpx

from services.public_lots_service.services.gis_client import fetch_layer_970
from services.shared.models import LotStatus

PAYLOAD = {
    "features": [
        {
            "attributes": {
                "code_achoza": 1,
                "shem_chenyon": "Dizengoff Center",
                "status_chenyon": "\u05e4\u05e0\u05d5\u05d9",
                "ktovet": "Dizengoff 100",
                "tr_status_chenyon": 1795965743300,
                "mispar_mekomot_bchenyon": 200,
                "taarif_yom": "18.5",
                "taarif_layla": 9,
                "hearot_taarif": "Resident discount",
                "chalon_zman_chenyon_patoach": "07:00-23:00",
            },
            "geometry": {"x": 34.7750, "y": 32.0750},
        },
        {
            "attributes": {
                "code_achoza": 2,
                "shem_chenyon": "Gordon",
                "status_chenyon": "\u05d0\u05d9\u05df \u05de\u05d9\u05d3\u05e2",
                "taarif_yom": None,
            },
            "geometry": {"x": 34.7690, "y": 32.0810},
        },
        {"attributes": {"code_achoza": 3, "shem_chenyon": "No geometry"}},
    ]
}


def _client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_fetch_layer_970_parses_features():
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(request.url.params)
        return httpx.Response(200, content=json.dumps(PAYLOAD))

    async with _client(handler) as client:
        lots = await fetch_layer_970(client=client)
    assert seen["f"] == "json" and seen["outSR"] == "4326" and seen["outFields"] == "*"
    assert len(lots) == 2  # feature without geometry is skipped
    assert lots[0].name == "Dizengoff Center"
    assert lots[0].status == "AVAILABLE"
    assert (lots[0].lat, lots[0].lon) == (32.0750, 34.7750)
    assert lots[0].tariff_day == 18.5 and lots[0].tariff_night == 9.0
    assert lots[1].status == LotStatus.UNKNOWN
    assert lots[1].tariff_day is None


async def test_fetch_layer_970_handles_timeout():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    async with _client(handler) as client:
        assert await fetch_layer_970(client=client) == []


async def test_fetch_layer_970_handles_http_error_and_bad_json():
    async with _client(lambda r: httpx.Response(503)) as client:
        assert await fetch_layer_970(client=client) == []
    async with _client(lambda r: httpx.Response(200, content=b"<html>")) as client:
        assert await fetch_layer_970(client=client) == []
    async with _client(lambda r: httpx.Response(200, json={"error": {"code": 400}})) as client:
        assert await fetch_layer_970(client=client) == []
