import pytest
from httpx import ASGITransport, AsyncClient

from services.user_service.main import app


@pytest.mark.asyncio
async def test_health_reports_db_status(db_session):
    """Health endpoint includes db status."""
    from services.shared.database import get_session

    async def override():
        yield db_session

    app.dependency_overrides[get_session] = override
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/health")
            assert resp.status_code == 200
            body = resp.json()
            assert body["status"] in ("ok", "degraded")
            assert "db" in body
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_cors_headers_in_dev():
    """Dev mode returns CORS headers for localhost:5173."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.options(
            "/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
