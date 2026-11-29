from collections.abc import Callable

import httpx
from fastapi import FastAPI

from services.shared.errors import AppError, register_error_handlers


def _app() -> FastAPI:
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/boom")
    async def boom() -> None:
        raise AppError("NOT_FOUND", "Listing missing", 404, {"id": "x"})

    @app.get("/plain")
    async def plain() -> None:
        raise AppError("CONFLICT", "Overlap", 409)

    return app


async def test_app_error_returns_structured_body(
    async_client: Callable[[FastAPI], httpx.AsyncClient],
) -> None:
    async with async_client(_app()) as client:
        resp = await client.get("/boom")
        assert resp.status_code == 404
        assert resp.json() == {
            "error": {"code": "NOT_FOUND", "message": "Listing missing", "details": {"id": "x"}}
        }
        resp = await client.get("/plain")
        assert resp.status_code == 409
        assert resp.json()["error"]["details"] is None
