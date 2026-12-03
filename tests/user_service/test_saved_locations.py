import uuid
from collections.abc import Callable

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.models import SavedLocation, User

PAYLOAD = {
    "slot": "home",
    "name": "My Home",
    "address": "Dizengoff 1, Tel Aviv",
    "lat": 32.0853,
    "lon": 34.7818,
}

CUSTOM_PAYLOAD = {
    "slot": None,
    "name": "Coffee Shop",
    "address": "Rothschild 22, Tel Aviv",
    "lat": 32.0640,
    "lon": 34.7742,
}


async def test_create_saved_location(authed_client: httpx.AsyncClient, user_a: User) -> None:
    resp = await authed_client.post("/v1/saved-locations", json=PAYLOAD)
    assert resp.status_code == 201
    body = resp.json()
    assert body["slot"] == "home"
    assert body["name"] == "My Home"
    assert body["lat"] == 32.0853
    assert "id" in body


async def test_list_returns_own_locations(
    authed_client: httpx.AsyncClient,
    authed_client_b: httpx.AsyncClient,
    db_session: AsyncSession,
    user_a: User,
) -> None:
    await authed_client.post("/v1/saved-locations", json=PAYLOAD)
    mine = await authed_client.get("/v1/saved-locations")
    theirs = await authed_client_b.get("/v1/saved-locations")
    assert len(mine.json()) == 1
    assert theirs.json() == []


async def test_home_slot_is_unique_per_user(
    authed_client: httpx.AsyncClient,
) -> None:
    await authed_client.post("/v1/saved-locations", json=PAYLOAD)
    r2 = await authed_client.post(
        "/v1/saved-locations",
        json={**PAYLOAD, "address": "Allenby 10, Tel Aviv"},
    )
    assert r2.status_code == 201
    # Only one home should exist
    locations = (await authed_client.get("/v1/saved-locations")).json()
    homes = [loc for loc in locations if loc["slot"] == "home"]
    assert len(homes) == 1
    assert homes[0]["address"] == "Allenby 10, Tel Aviv"


async def test_home_slot_upsert_preserves_location_id(
    authed_client: httpx.AsyncClient,
) -> None:
    first = (await authed_client.post("/v1/saved-locations", json=PAYLOAD)).json()
    second = (
        await authed_client.post("/v1/saved-locations", json={**PAYLOAD, "name": "Renamed"})
    ).json()
    assert second["id"] == first["id"]


async def test_custom_location_no_slot(authed_client: httpx.AsyncClient) -> None:
    resp = await authed_client.post("/v1/saved-locations", json=CUSTOM_PAYLOAD)
    assert resp.status_code == 201
    assert resp.json()["slot"] is None


async def test_multiple_custom_locations_allowed(authed_client: httpx.AsyncClient) -> None:
    await authed_client.post("/v1/saved-locations", json=CUSTOM_PAYLOAD)
    await authed_client.post(
        "/v1/saved-locations",
        json={**CUSTOM_PAYLOAD, "name": "Library", "lat": 32.0700, "lon": 34.7900},
    )
    locations = (await authed_client.get("/v1/saved-locations")).json()
    assert len(locations) == 2


async def test_update_saved_location(
    authed_client: httpx.AsyncClient,
    db_session: AsyncSession,
    user_a: User,
) -> None:
    created = (await authed_client.post("/v1/saved-locations", json=PAYLOAD)).json()
    loc_id = created["id"]
    resp = await authed_client.put(
        f"/v1/saved-locations/{loc_id}",
        json={**PAYLOAD, "name": "Updated Home"},
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Updated Home"


async def test_delete_saved_location(
    authed_client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    created = (await authed_client.post("/v1/saved-locations", json=PAYLOAD)).json()
    loc_id = created["id"]
    resp = await authed_client.delete(f"/v1/saved-locations/{loc_id}")
    assert resp.status_code == 204
    loc = await db_session.get(SavedLocation, uuid.UUID(loc_id))
    assert loc is None


async def test_other_user_cannot_update(
    authed_client: httpx.AsyncClient,
    authed_client_b: httpx.AsyncClient,
) -> None:
    created = (await authed_client.post("/v1/saved-locations", json=PAYLOAD)).json()
    loc_id = created["id"]
    resp = await authed_client_b.put(
        f"/v1/saved-locations/{loc_id}",
        json={**PAYLOAD, "name": "Stolen"},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FORBIDDEN"


async def test_other_user_cannot_delete(
    authed_client: httpx.AsyncClient,
    authed_client_b: httpx.AsyncClient,
) -> None:
    created = (await authed_client.post("/v1/saved-locations", json=PAYLOAD)).json()
    loc_id = created["id"]
    resp = await authed_client_b.delete(f"/v1/saved-locations/{loc_id}")
    assert resp.status_code == 403


async def test_invalid_slot_is_422(authed_client: httpx.AsyncClient) -> None:
    resp = await authed_client.post(
        "/v1/saved-locations",
        json={**PAYLOAD, "slot": "garage"},
    )
    assert resp.status_code == 422


async def test_invalid_lat_is_422(authed_client: httpx.AsyncClient) -> None:
    resp = await authed_client.post(
        "/v1/saved-locations",
        json={**PAYLOAD, "lat": 95.0},
    )
    assert resp.status_code == 422


async def test_saved_location_text_is_trimmed(authed_client: httpx.AsyncClient) -> None:
    resp = await authed_client.post(
        "/v1/saved-locations",
        json={**PAYLOAD, "name": " Home ", "address": " Dizengoff 1 "},
    )
    assert resp.status_code == 201
    assert resp.json()["name"] == "Home"
    assert resp.json()["address"] == "Dizengoff 1"


async def test_missing_location_is_404(authed_client: httpx.AsyncClient) -> None:
    resp = await authed_client.delete(f"/v1/saved-locations/{uuid.uuid4()}")
    assert resp.status_code == 404


async def test_saved_locations_require_auth(
    async_client: Callable[[object], httpx.AsyncClient],
) -> None:
    from services.user_service.main import app

    async with async_client(app) as client:
        resp = await client.get("/v1/saved-locations")
    assert resp.status_code == 401
