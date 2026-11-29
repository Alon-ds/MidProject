import uuid
from collections.abc import Callable

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.models import Routine, User

PAYLOAD = {
    "destination_lat": 32.0853,
    "destination_lon": 34.7818,
    "day_of_week": 0,
    "departure_time": "08:30",
}


async def test_create_routine(authed_client: httpx.AsyncClient, user_a: User) -> None:
    resp = await authed_client.post("/v1/routines", json=PAYLOAD)
    assert resp.status_code == 201
    body = resp.json()
    assert body["day_of_week"] == 0
    assert body["user_id"] == str(user_a.id)
    assert body["destination_lat"] == 32.0853
    assert body["departure_time"] == "08:00"  # model stores the hour only


async def test_list_returns_only_own_routines(
    authed_client: httpx.AsyncClient,
    authed_client_b: httpx.AsyncClient,
    routine_of_a: Routine,
) -> None:
    mine = await authed_client.get("/v1/routines")
    theirs = await authed_client_b.get("/v1/routines")
    assert [r["id"] for r in mine.json()] == [str(routine_of_a.id)]
    assert theirs.json() == []


async def test_update_routine(authed_client: httpx.AsyncClient, routine_of_a: Routine) -> None:
    resp = await authed_client.put(
        f"/v1/routines/{routine_of_a.id}",
        json={**PAYLOAD, "day_of_week": 3, "departure_time": "17:45"},
    )
    assert resp.status_code == 200
    assert resp.json()["day_of_week"] == 3
    assert resp.json()["departure_time"] == "17:00"


async def test_delete_routine(
    authed_client: httpx.AsyncClient, routine_of_a: Routine, db_session: AsyncSession
) -> None:
    resp = await authed_client.delete(f"/v1/routines/{routine_of_a.id}")
    assert resp.status_code == 204
    assert await db_session.get(Routine, routine_of_a.id) is None


async def test_delete_other_users_routine_forbidden(
    authed_client_b: httpx.AsyncClient, routine_of_a: Routine
) -> None:
    resp = await authed_client_b.delete(f"/v1/routines/{routine_of_a.id}")
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FORBIDDEN"


async def test_update_other_users_routine_forbidden(
    authed_client_b: httpx.AsyncClient, routine_of_a: Routine
) -> None:
    resp = await authed_client_b.put(f"/v1/routines/{routine_of_a.id}", json=PAYLOAD)
    assert resp.status_code == 403


async def test_missing_routine_is_404(authed_client: httpx.AsyncClient) -> None:
    resp = await authed_client.delete(f"/v1/routines/{uuid.uuid4()}")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    "patch",
    [
        {"day_of_week": 7},
        {"day_of_week": -1},
        {"departure_time": "8:30"},
        {"departure_time": "24:00"},
        {"departure_time": "08:60"},
        {"departure_time": "nonsense"},
        {"destination_lat": 91},
        {"destination_lon": 181},
    ],
)
async def test_invalid_payload_is_422(
    authed_client: httpx.AsyncClient, patch: dict[str, object]
) -> None:
    resp = await authed_client.post("/v1/routines", json={**PAYLOAD, **patch})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION"


async def test_routines_require_auth(
    async_client: Callable[[object], httpx.AsyncClient],
) -> None:
    from services.user_service.main import app

    async with async_client(app) as client:
        resp = await client.get("/v1/routines")
    assert resp.status_code == 401
