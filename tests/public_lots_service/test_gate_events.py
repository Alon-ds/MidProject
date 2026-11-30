import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from services.public_lots_service.main import app
from services.public_lots_service.services.gis_client import GISLotRaw
from services.public_lots_service.services.ingestion import ingest_lots
from services.shared.config import settings
from services.shared.models import GateEvent, LotStatus, OccupancySnapshot, PublicLot, User
from tests.public_lots_service.conftest import add_lot

KEY = {"X-Internal-Key": "edge-key"}


@pytest.fixture(autouse=True)
def internal_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "INTERNAL_API_KEY", "edge-key")


@pytest.fixture
async def host_client(
    make_user: Callable[..., Awaitable[User]],
    authed_client_factory: Callable[..., httpx.AsyncClient],
) -> AsyncGenerator[httpx.AsyncClient]:
    host = await make_user(roles=["driver", "host"])
    async with authed_client_factory(app, host) as client:
        yield client


@pytest.fixture
async def gate_lot(db_session: AsyncSession, host_client: httpx.AsyncClient) -> str:
    await add_lot(db_session, "gate", 32.0853, 34.7818)
    await db_session.commit()
    r = await host_client.put("/v1/lots/gate/gate", json={"capacity": 100, "occupied": 0})
    assert r.status_code == 200, r.text
    return "gate"


def event(kind: str, event_id: uuid.UUID | None = None, confidence: float = 0.9) -> dict:
    return {
        "event_id": str(event_id or uuid.uuid4()),
        "type": kind,
        "timestamp": datetime.now(UTC).isoformat(),
        "confidence": confidence,
    }


async def test_enter_takes_a_spot_and_exit_gives_it_back(
    anon_client: httpx.AsyncClient, host_client: httpx.AsyncClient, gate_lot: str
):
    r = await anon_client.post(f"/v1/lots/{gate_lot}/events", json=event("entered"), headers=KEY)
    assert r.status_code == 200, r.text
    assert r.json() == {
        "lot_id": "gate",
        "capacity": 100,
        "occupied": 1,
        "free_spots": 99,
        "status": "AVAILABLE",
        "applied": True,
    }
    r = await anon_client.post(f"/v1/lots/{gate_lot}/events", json=event("exited"), headers=KEY)
    assert r.json()["free_spots"] == 100

    lot = (await host_client.get(f"/v1/lots/{gate_lot}")).json()
    assert lot["capacity"] == 100 and lot["free_spots"] == 100
    assert lot["source"] == "live" and lot["status"] == "AVAILABLE"


async def test_status_follows_the_count(
    anon_client: httpx.AsyncClient, host_client: httpx.AsyncClient, db_session: AsyncSession
):
    await add_lot(db_session, "small", 32.0853, 34.7818)
    await db_session.commit()
    await host_client.put("/v1/lots/small/gate", json={"capacity": 10, "occupied": 8})
    r = await anon_client.post("/v1/lots/small/events", json=event("entered"), headers=KEY)
    assert r.json()["status"] == "LIMITED" and r.json()["free_spots"] == 1
    r = await anon_client.post("/v1/lots/small/events", json=event("entered"), headers=KEY)
    assert r.json()["status"] == "FULL" and r.json()["free_spots"] == 0
    lot = await db_session.get(PublicLot, "small")
    await db_session.refresh(lot)
    assert lot is not None and lot.status == LotStatus.FULL and lot.occupied_count == 10


async def test_count_is_clamped_to_capacity_and_zero(
    anon_client: httpx.AsyncClient, host_client: httpx.AsyncClient, db_session: AsyncSession
):
    await add_lot(db_session, "tiny", 32.0853, 34.7818)
    await db_session.commit()
    await host_client.put("/v1/lots/tiny/gate", json={"capacity": 1, "occupied": 0})
    r = await anon_client.post("/v1/lots/tiny/events", json=event("exited"), headers=KEY)
    assert r.json()["occupied"] == 0
    for _ in range(3):
        r = await anon_client.post("/v1/lots/tiny/events", json=event("entered"), headers=KEY)
    assert r.json()["occupied"] == 1 and r.json()["free_spots"] == 0


async def test_retried_event_counts_once(
    anon_client: httpx.AsyncClient, gate_lot: str, db_session: AsyncSession
):
    same = uuid.uuid4()
    url = f"/v1/lots/{gate_lot}/events"
    first = await anon_client.post(url, json=event("entered", same), headers=KEY)
    again = await anon_client.post(url, json=event("entered", same), headers=KEY)
    assert first.json()["occupied"] == 1 and first.json()["applied"] is True
    assert again.status_code == 200
    assert again.json()["occupied"] == 1 and again.json()["applied"] is False
    n = await db_session.scalar(select(func.count()).select_from(GateEvent))
    assert n == 1


async def test_each_event_writes_a_cv_snapshot(
    anon_client: httpx.AsyncClient, gate_lot: str, db_session: AsyncSession
):
    url = f"/v1/lots/{gate_lot}/events"
    await anon_client.post(url, json=event("entered", confidence=0.7), headers=KEY)
    snaps = (
        (
            await db_session.execute(
                select(OccupancySnapshot)
                .where(OccupancySnapshot.lot_id == gate_lot)
                .order_by(OccupancySnapshot.id)
            )
        )
        .scalars()
        .all()
    )
    # one from enabling the gate, one from the event
    assert [s.source for s in snaps] == ["cv", "cv"]
    assert [s.free_spots for s in snaps] == [100, 99]
    assert snaps[-1].confidence == pytest.approx(0.7)


async def test_events_need_the_internal_key(anon_client: httpx.AsyncClient, gate_lot: str):
    r = await anon_client.post(f"/v1/lots/{gate_lot}/events", json=event("entered"))
    assert r.status_code == 401
    r = await anon_client.post(
        f"/v1/lots/{gate_lot}/events", json=event("entered"), headers={"X-Internal-Key": "nope"}
    )
    assert r.status_code == 401


async def test_events_on_a_lot_without_a_camera_are_rejected(
    anon_client: httpx.AsyncClient, db_session: AsyncSession
):
    await add_lot(db_session, "plain", 32.0853, 34.7818)
    await db_session.commit()
    r = await anon_client.post("/v1/lots/plain/events", json=event("entered"), headers=KEY)
    assert r.status_code == 409 and r.json()["error"]["code"] == "CV_NOT_ENABLED"
    r = await anon_client.post("/v1/lots/missing/events", json=event("entered"), headers=KEY)
    assert r.status_code == 404


async def test_bad_event_payload_is_rejected(anon_client: httpx.AsyncClient, gate_lot: str):
    bad = event("parked")
    r = await anon_client.post(f"/v1/lots/{gate_lot}/events", json=bad, headers=KEY)
    assert r.status_code == 422
    naive = event("entered") | {"timestamp": "2026-11-29T10:00:00"}
    r = await anon_client.post(f"/v1/lots/{gate_lot}/events", json=naive, headers=KEY)
    assert r.status_code == 422


async def test_gate_config_is_host_only(
    authed_client: httpx.AsyncClient, host_client: httpx.AsyncClient, db_session: AsyncSession
):
    await add_lot(db_session, "cfg", 32.0853, 34.7818)
    await db_session.commit()
    r = await authed_client.put("/v1/lots/cfg/gate", json={"capacity": 10})
    assert r.status_code == 403
    r = await host_client.put("/v1/lots/cfg/gate", json={"capacity": 10, "occupied": 11})
    assert r.status_code == 422
    r = await host_client.put("/v1/lots/nope/gate", json={"capacity": 10})
    assert r.status_code == 404
    r = await host_client.put("/v1/lots/cfg/gate", json={"capacity": 10, "occupied": 3})
    assert r.json()["free_spots"] == 7


async def test_gis_poll_does_not_overwrite_a_counted_lot(
    db_session: AsyncSession, anon_client: httpx.AsyncClient, host_client: httpx.AsyncClient
):
    await ingest_lots(
        db_session, [GISLotRaw("7", "Gate lot", 32.08, 34.78, LotStatus.FULL, 12.0, 6.0)]
    )
    await host_client.put("/v1/lots/tlv_7/gate", json={"capacity": 50, "occupied": 10})
    counts = await ingest_lots(
        db_session,
        [
            GISLotRaw("7", "Gate lot (renamed)", 32.08, 34.78, LotStatus.FULL, 14.0, 6.0),
            GISLotRaw("8", "Other", 32.09, 34.78, LotStatus.FULL, 12.0, 6.0),
        ],
    )
    assert counts == {"lots_upserted": 2, "snapshots_created": 1, "forecast_bins": 0}
    lot = (await host_client.get("/v1/lots/tlv_7")).json()
    assert lot["name"] == "Gate lot (renamed)" and lot["tariff_day"] == 14.0
    assert lot["status"] == "AVAILABLE" and lot["free_spots"] == 40


async def test_plain_lots_have_no_count(host_client: httpx.AsyncClient, seeded_lots: list[str]):
    lot = (await host_client.get("/v1/lots/near")).json()
    assert lot["capacity"] is None and lot["free_spots"] is None
