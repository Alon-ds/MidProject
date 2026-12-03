import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.models import SavedLocation

PAYLOAD = {
    "key": "home",
    "name": "Home",
    "address": "1 Example Street",
    "lat": 32.0853,
    "lon": 34.7818,
}


async def test_saved_locations_are_persisted_and_upserted(
    authed_client: httpx.AsyncClient,
) -> None:
    created = await authed_client.post("/v1/saved-locations", json=PAYLOAD)
    assert created.status_code == 201
    updated = await authed_client.post(
        "/v1/saved-locations", json={**PAYLOAD, "name": "Updated home"}
    )
    assert updated.status_code == 201
    assert updated.json()["id"] == created.json()["id"]
    listed = await authed_client.get("/v1/saved-locations")
    assert [item["name"] for item in listed.json()] == ["Updated home"]


async def test_saved_locations_normalize_text_fields(
    authed_client: httpx.AsyncClient,
) -> None:
    created = await authed_client.post(
        "/v1/saved-locations",
        json={**PAYLOAD, "key": "  home  ", "name": " Home ", "address": " 1 Example Street "},
    )
    assert created.status_code == 201
    assert created.json()["key"] == "home"
    assert created.json()["name"] == "Home"
    assert created.json()["address"] == "1 Example Street"


async def test_saved_locations_are_user_isolated(
    authed_client: httpx.AsyncClient,
    authed_client_b: httpx.AsyncClient,
) -> None:
    created = await authed_client.post("/v1/saved-locations", json=PAYLOAD)
    location_id = created.json()["id"]
    assert (await authed_client_b.get("/v1/saved-locations")).json() == []
    forbidden = await authed_client_b.put(
        f"/v1/saved-locations/{location_id}", json={**PAYLOAD, "name": "Nope"}
    )
    assert forbidden.status_code == 403
    deleted = await authed_client_b.delete(f"/v1/saved-locations/{location_id}")
    assert deleted.status_code == 403


async def test_saved_location_delete_removes_owned_record(
    authed_client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    created = await authed_client.post("/v1/saved-locations", json=PAYLOAD)
    location_id = created.json()["id"]
    assert await authed_client.delete(f"/v1/saved-locations/{location_id}")
    assert await db_session.get(SavedLocation, location_id) is None
