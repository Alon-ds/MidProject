import asyncio
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatResult
from sqlalchemy import func, select, update

from services.ai_service.main import app as ai_app
from services.ai_service.routes import assistant
from services.public_lots_service.services.gis_client import GISLotRaw
from services.shared.models import Booking, BookingStatus, LotStatus, OccupancySnapshot, Payment
from tests.ai_service.conftest import fake_retriever
from tests.ai_service.fakes import ScriptedChatModel, tool_call
from tests.integration.conftest import INTERNAL_KEY, Services

pytestmark = pytest.mark.integration

DIZENGOFF = (32.0753, 34.7747)
SLOT_DAY = (datetime.now(UTC) + timedelta(days=2)).replace(
    hour=0, minute=0, second=0, microsecond=0
)


def at(hour: int) -> datetime:
    return SLOT_DAY + timedelta(hours=hour)


GIS_LOTS = [
    GISLotRaw(
        "1",
        "\u05d7\u05e0\u05d9\u05d5\u05df \u05d3\u05d9\u05d6\u05e0\u05d2\u05d5\u05e3 \u05e1\u05e0\u05d8\u05e8",
        32.0757,
        34.7750,
        LotStatus.AVAILABLE,
        12.0,
        6.0,
    ),
    GISLotRaw(
        "2",
        "\u05d7\u05e0\u05d9\u05d5\u05df \u05d2\u05d5\u05e8\u05d3\u05d5\u05df",
        32.0790,
        34.7700,
        LotStatus.LIMITED,
        10.0,
        None,
    ),
    GISLotRaw(
        "3",
        "\u05d7\u05e0\u05d9\u05d5\u05df \u05e8\u05d7\u05d5\u05e7",
        32.2000,
        34.9000,
        LotStatus.FULL,
        9.0,
        None,
    ),
]


def live_gis_lots() -> list[GISLotRaw]:
    provider_clock = datetime.now(UTC).astimezone(ZoneInfo("Asia/Jerusalem")).replace(tzinfo=UTC)
    observed_at = int(provider_clock.timestamp() * 1000)
    return [GISLotRaw(**{**lot.__dict__, "observed_at": observed_at}) for lot in GIS_LOTS]


def listing_body(lat: float, lon: float) -> dict[str, Any]:
    return {
        "lat": lat,
        "lon": lon,
        "access_type": "gate_code",
        "parking_right_type": "owned",
        "rental_eligibility": "permitted",
        "availability_windows": [
            {
                "start_at": SLOT_DAY.isoformat(),
                "end_at": (SLOT_DAY + timedelta(days=1)).isoformat(),
                "package_type": "hourly",
                "price": "15.00",
            }
        ],
    }


async def make_listing(stack: Services, host: dict[str, str]) -> str:
    resp = await stack.marketplace.post(
        "/v1/listings", json=listing_body(32.0755, 34.7749), headers=host
    )
    assert resp.status_code == 201, resp.text
    return str(resp.json()["id"])


async def get_quote(
    stack: Services, headers: dict[str, str], listing_id: str, start: int, end: int
) -> Any:
    return await stack.marketplace.post(
        "/v1/quotes",
        json={
            "listing_id": listing_id,
            "start_at": at(start).isoformat(),
            "end_at": at(end).isoformat(),
        },
        headers=headers,
    )


async def book(stack: Services, headers: dict[str, str], quote_id: str, key: str) -> Any:
    return await stack.marketplace.post(
        "/v1/bookings", json={"quote_id": quote_id, "idempotency_key": key}, headers=headers
    )


async def search_listings(stack: Services, headers: dict[str, str]) -> list[dict[str, Any]]:
    resp = await stack.marketplace.get(
        "/v1/listings/search",
        params={
            "lat": DIZENGOFF[0],
            "lon": DIZENGOFF[1],
            "radius_m": 1000,
            "start_at": at(10).isoformat(),
            "end_at": at(12).isoformat(),
        },
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    return list(resp.json())


class QuoteAwareModel(ScriptedChatModel):
    """Scripted LLM whose create_hold quote_id is read from the preceding get_quote result."""

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        message = self.script[self.cursor]
        for call in message.tool_calls:
            if call["name"] == "create_hold":
                text = next(
                    str(m.content) for m in reversed(messages) if isinstance(m, ToolMessage)
                )
                call["args"]["quote_id"] = re.search(r"quote_id=([0-9a-f-]{36})", text).group(1)  # type: ignore[union-attr]
        return super()._generate(messages, *args, **kwargs)


async def count_confirmed(stack: Services) -> int:
    async with stack.session_factory() as session:
        return int(
            await session.scalar(
                select(func.count())
                .select_from(Booking)
                .where(Booking.status == BookingStatus.CONFIRMED)
            )
            or 0
        )


async def test_full_search_to_booking_flow(
    services_up: Services, stub_gis: Callable[[list], None]
) -> None:
    stack = services_up
    stub_gis(live_gis_lots())

    # 1. Auth through dev-login for a host, a driver and a second driver.
    host = await stack.login("host@example.com", ["driver", "host"])
    driver = await stack.login("driver@example.com")
    driver2 = await stack.login("driver2@example.com")
    me = await stack.user.get("/auth/me", headers=driver)
    assert me.json()["email"] == "driver@example.com"

    # 2. Public lots are ingested (internal key required) and searchable near Dizengoff.
    denied = await stack.lots.post("/v1/lots/ingest", headers={"X-Internal-Key": "wrong"})
    assert denied.status_code == 401
    ingest = await stack.lots.post("/v1/lots/ingest", headers={"X-Internal-Key": INTERNAL_KEY})
    assert ingest.json() == {
        "lots_upserted": 3,
        "snapshots_created": 3,
        "forecast_bins": 0,
    }
    resp = await stack.lots.get(
        "/v1/lots/search",
        params={"lat": DIZENGOFF[0], "lon": DIZENGOFF[1], "radius_m": 1000},
        headers=driver,
    )
    lots = resp.json()["lots"]

    # 3. Lots carry status and freshness; the far lot is outside the radius.
    assert {lot["name"] for lot in lots} == {
        "\u05d7\u05e0\u05d9\u05d5\u05df \u05d3\u05d9\u05d6\u05e0\u05d2\u05d5\u05e3 \u05e1\u05e0\u05d8\u05e8",
        "\u05d7\u05e0\u05d9\u05d5\u05df \u05d2\u05d5\u05e8\u05d3\u05d5\u05df",
    }
    for lot in lots:
        assert lot["source"] == "live"
        assert lot["freshness_minutes"] is not None and not lot["is_stale"]
        assert lot["status"] in {"AVAILABLE", "LIMITED"}

    # 4-5. Host lists a private spot; before that nothing, afterwards it appears in search.
    assert await search_listings(stack, driver) == []
    listing_id = await make_listing(stack, host)
    found = await search_listings(stack, driver)
    assert [item["id"] for item in found] == [listing_id]
    assert found[0]["total"] == "30.00"

    # 6. Two drivers quote overlapping slots before either books.
    q1 = await get_quote(stack, driver, listing_id, 10, 12)
    q2 = await get_quote(stack, driver2, listing_id, 11, 13)
    assert q1.status_code == q2.status_code == 201
    assert q1.json()["total"] == "30.00"

    # 7-8. First driver books; booking is confirmed and paid.
    booked = await book(stack, driver, q1.json()["id"], "flow-key-1")
    assert booked.status_code == 201, booked.text
    booking = booked.json()
    assert (booking["status"], booking["payment_status"], booking["total"]) == (
        "confirmed",
        "paid",
        "30.00",
    )
    assert await search_listings(stack, driver) == []  # slot is taken

    # 9. The overlapping quote can no longer be booked, nor re-quoted.
    clash = await book(stack, driver2, q2.json()["id"], "flow-key-2")
    assert clash.status_code == 409
    assert clash.json()["error"]["code"] == "CONFLICT"
    assert (await get_quote(stack, driver2, listing_id, 11, 13)).status_code == 409

    # 10. Cancelling refunds and releases the inventory.
    cancelled = await stack.marketplace.post(f"/v1/bookings/{booking['id']}/cancel", headers=driver)
    assert (cancelled.json()["status"], cancelled.json()["payment_status"]) == (
        "cancelled",
        "refunded",
    )
    assert [i["id"] for i in await search_listings(stack, driver)] == [listing_id]

    # 11. The slot can be booked again.
    q3 = await get_quote(stack, driver2, listing_id, 11, 13)
    assert q3.status_code == 201
    rebooked = await book(stack, driver2, q3.json()["id"], "flow-key-3")
    assert rebooked.status_code == 201
    assert rebooked.json()["status"] == "confirmed"
    assert await count_confirmed(stack) == 1


async def test_assistant_finds_private_listing_and_never_books(
    services_up: Services, stub_gis: Callable[[list], None], monkeypatch: pytest.MonkeyPatch
) -> None:
    stack = services_up
    stub_gis(live_gis_lots())
    host = await stack.login("host@example.com", ["driver", "host"])
    driver = await stack.login("driver@example.com")
    await stack.lots.post("/v1/lots/ingest", headers={"X-Internal-Key": INTERNAL_KEY})
    listing_id = await make_listing(stack, host)

    window = {"start_at": at(10).isoformat(), "end_at": at(12).isoformat()}
    model = QuoteAwareModel(
        script=[
            tool_call(
                "search_parking",
                destination_lat=DIZENGOFF[0],
                destination_lon=DIZENGOFF[1],
                radius_m=1000,
                **window,
            ),
            tool_call("get_quote", listing_id=listing_id, **window),
            tool_call("create_hold", quote_id="placeholder"),
            AIMessage(
                content="\u05de\u05e6\u05d0\u05ea\u05d9 \u05d7\u05e0\u05d9\u05d4 \u05e4\u05e8\u05d8\u05d9\u05ea. \u05dc\u05d0\u05e9\u05e8 \u05d0\u05ea \u05d4\u05d4\u05d6\u05de\u05e0\u05d4?"
            ),
        ]
    )
    ai_app.dependency_overrides[assistant.get_chat_model] = lambda: model
    ai_app.dependency_overrides[assistant.get_transport] = lambda: stack.ai_transport
    ai_app.dependency_overrides[assistant.get_retriever] = lambda: fake_retriever

    resp = await stack.ai.post(
        "/v1/assistant/query",
        json={
            "message": "\u05ea\u05de\u05e6\u05d0 \u05dc\u05d9 \u05d7\u05e0\u05d9\u05d4 \u05dc\u05d9\u05d3 \u05d3\u05d9\u05d6\u05e0\u05d2\u05d5\u05e3"
        },
        headers=driver,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["tool_calls"] == ["search_parking", "get_quote", "create_hold"]
    assert f"listing:{listing_id}" in body["sources"]
    assert any(s.startswith("lot:tlv_") for s in body["sources"])
    action = body["pending_action"]
    assert action["type"] == "confirm_booking"

    # The pending quote is a real, retrievable quote of the caller; the AI created no booking.
    quote = await stack.marketplace.get(f"/v1/quotes/{action['quote_id']}", headers=driver)
    assert quote.status_code == 200
    assert quote.json()["listing_id"] == listing_id
    async with stack.session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(Booking)) == 0
        assert await session.scalar(select(func.count()).select_from(Payment)) == 0

    # The user then confirms explicitly through the marketplace.
    confirmed = await book(stack, driver, action["quote_id"], "ai-confirm-1")
    assert confirmed.status_code == 201


async def test_concurrent_bookings_only_one_wins(services_up: Services) -> None:
    stack = services_up
    host = await stack.login("host@example.com", ["driver", "host"])
    listing_id = await make_listing(stack, host)

    drivers = [await stack.login(f"racer{i}@example.com") for i in range(20)]
    quotes = []
    for headers in drivers:
        q = await get_quote(stack, headers, listing_id, 10, 12)
        assert q.status_code == 201, q.text
        quotes.append(q.json()["id"])

    results = await asyncio.gather(
        *(
            book(stack, h, q, f"key_{i}")
            for i, (h, q) in enumerate(zip(drivers, quotes, strict=True))
        )
    )
    codes = sorted(r.status_code for r in results)
    assert codes == [201] + [409] * 19
    assert await count_confirmed(stack) == 1
    async with stack.session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(Payment)) == 1


async def test_ingested_readings_turn_stale_after_ten_minutes(
    services_up: Services, stub_gis: Callable[[list], None]
) -> None:
    stack = services_up
    stub_gis(live_gis_lots())
    driver = await stack.login("driver@example.com")
    await stack.lots.post("/v1/lots/ingest", headers={"X-Internal-Key": INTERNAL_KEY})
    params = {"lat": DIZENGOFF[0], "lon": DIZENGOFF[1], "radius_m": 1000}

    fresh = (await stack.lots.get("/v1/lots/search", params=params, headers=driver)).json()["lots"]
    assert fresh and not any(lot["is_stale"] for lot in fresh)

    async with stack.session_factory() as session:
        await session.execute(
            update(OccupancySnapshot).values(
                observed_at=OccupancySnapshot.observed_at - timedelta(minutes=11)
            )
        )
        await session.commit()
    aged = (await stack.lots.get("/v1/lots/search", params=params, headers=driver)).json()["lots"]
    assert aged and all(lot["is_stale"] and lot["freshness_minutes"] > 10 for lot in aged)
