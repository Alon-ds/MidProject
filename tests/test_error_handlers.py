from collections.abc import Callable

import httpx
from fastapi import FastAPI
from pydantic import BaseModel

from services.shared.errors import register_error_handlers


class Body(BaseModel):
    n: int


def _app() -> FastAPI:
    app = FastAPI()
    register_error_handlers(app)

    @app.post("/validate")
    async def validate(body: Body) -> dict[str, int]:
        return {"n": body.n}

    @app.get("/crash")
    async def crash() -> None:
        raise RuntimeError("secret internals")

    return app


async def test_validation_error_is_422_structured(
    async_client: Callable[[FastAPI], httpx.AsyncClient],
) -> None:
    async with async_client(_app()) as client:
        resp = await client.post("/validate", json={"n": "abc"})
    assert resp.status_code == 422
    err = resp.json()["error"]
    assert err["code"] == "VALIDATION"
    assert isinstance(err["details"]["errors"], list)
    assert err["details"]["errors"][0]["loc"][-1] == "n"


async def test_unknown_route_is_404_not_found(
    async_client: Callable[[FastAPI], httpx.AsyncClient],
) -> None:
    async with async_client(_app()) as client:
        resp = await client.get("/nope")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"


async def test_other_http_exception_uses_generic_code(
    async_client: Callable[[FastAPI], httpx.AsyncClient],
) -> None:
    async with async_client(_app()) as client:
        resp = await client.get("/validate")  # wrong method
    assert resp.status_code == 405
    err = resp.json()["error"]
    assert err["code"] == "HTTP_ERROR"
    assert err["details"] is None


async def test_unhandled_exception_is_500_internal() -> None:
    transport = httpx.ASGITransport(app=_app(), raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/crash")
    assert resp.status_code == 500
    body = resp.json()
    assert body["error"]["code"] == "INTERNAL"
    assert "secret internals" not in resp.text
