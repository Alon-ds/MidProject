"""Ingest live GIS data into a local dev database and verify an authenticated API read."""

import asyncio
import json
import secrets
from datetime import datetime

import httpx
from sqlalchemy import select
from sqlalchemy.engine import make_url

from services.public_lots_service.main import app as lots_app
from services.shared.config import settings
from services.shared.database import SessionLocal, engine
from services.shared.models import LotStatus, OccupancySnapshot, PublicLot
from services.user_service.main import app as user_app


async def check() -> dict:
    url = make_url(settings.DATABASE_URL)
    if settings.ENV != "dev" or url.host not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("This check requires a local development database and ENV=dev")
    # These ASGI clients run inside this process and never expose credentials on a port.
    settings.INTERNAL_API_KEY = secrets.token_urlsafe(32)
    async with (
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=user_app), base_url="http://user"
        ) as user,
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=lots_app), base_url="http://lots"
        ) as lots,
    ):
        login = await user.post("/auth/dev-login", json={"email": "live-check@example.invalid"})
        login.raise_for_status()
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        profile = await user.get("/auth/me", headers=headers)
        profile.raise_for_status()
        result = await lots.post(
            "/v1/lots/ingest", headers={"X-Internal-Key": settings.INTERNAL_API_KEY}
        )
        result.raise_for_status()
        async with SessionLocal() as session:
            snapshot = (
                await session.scalars(
                    select(OccupancySnapshot)
                    .where(
                        OccupancySnapshot.source == "live",
                        OccupancySnapshot.status != LotStatus.UNKNOWN,
                    )
                    .order_by(OccupancySnapshot.id.desc())
                    .limit(1)
                )
            ).one()
            row = await session.get(PublicLot, snapshot.lot_id)
            assert row is not None
            response = await lots.get(f"/v1/lots/{row.id}", headers=headers)
            response.raise_for_status()
            lot = response.json()
            for key in ("id", "name", "address", "tariff_day_text", "lat", "lon"):
                if lot[key] != getattr(row, key):
                    raise RuntimeError(f"API and database disagree on {key}")
            if lot["source"] != "live" or lot["status"] != row.status.value:
                raise RuntimeError("API did not expose the latest live occupancy")
            api_observed_at = datetime.fromisoformat(lot["observed_at"].replace("Z", "+00:00"))
            if api_observed_at != snapshot.observed_at:
                raise RuntimeError("API and database disagree on provider observation time")
            return {
                "ingestion": result.json(),
                "lot": lot,
                "observed_at": snapshot.observed_at.isoformat() if snapshot.observed_at else None,
                "fetched_at": snapshot.fetched_at.isoformat(),
            }


async def main() -> None:
    try:
        print(json.dumps(await check(), ensure_ascii=False, indent=2))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
