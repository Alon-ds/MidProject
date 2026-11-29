import uuid
from collections.abc import Awaitable, Callable
from datetime import timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
from jose import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.auth import create_jwt, require_role, verify_jwt
from services.shared.config import settings
from services.shared.errors import AppError
from services.shared.models import User
from services.user_service.main import app


def test_create_and_verify_jwt() -> None:
    uid = uuid.uuid4()
    token = create_jwt(user_id=uid, roles=["driver"])
    payload = verify_jwt(token)
    assert payload["roles"] == ["driver"]
    assert payload["sub"] == str(uid)
    assert "exp" in payload and "iat" in payload


def test_expired_jwt_raises() -> None:
    token = create_jwt(user_id=uuid.uuid4(), roles=["driver"], expires_delta=timedelta(seconds=-1))
    with pytest.raises(AppError) as exc:
        verify_jwt(token)
    assert exc.value.code == "TOKEN_EXPIRED"
    assert exc.value.status == 401


def test_garbage_and_wrong_signature_jwt_raise_invalid() -> None:
    forged = jwt.encode({"sub": "x"}, "other-secret", algorithm="HS256")
    for token in ("garbage", forged):
        with pytest.raises(AppError) as exc:
            verify_jwt(token)
        assert exc.value.code == "TOKEN_INVALID"
        assert exc.value.status == 401


async def test_google_callback_creates_user(
    async_client: Callable[[object], httpx.AsyncClient],
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "services.user_service.services.oauth.exchange_code",
        AsyncMock(return_value={"sub": "g123", "email": "test@gmail.com"}),
    )
    async with async_client(app) as client:
        resp = await client.get("/auth/google/callback?code=fake")
    assert resp.status_code == 200
    assert resp.json()["token_type"] == "bearer"
    assert verify_jwt(resp.json()["access_token"])["roles"] == ["driver"]
    user = await db_session.execute(select(User).where(User.google_sub == "g123"))
    assert user.scalar_one().email == "test@gmail.com"


async def test_google_callback_upserts_existing_user(
    async_client: Callable[[object], httpx.AsyncClient],
    db_session: AsyncSession,
    make_user: Callable[..., Awaitable[User]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    existing = await make_user(google_sub="g-same", email="old@gmail.com")
    monkeypatch.setattr(
        "services.user_service.services.oauth.exchange_code",
        AsyncMock(return_value={"sub": "g-same", "email": "new@gmail.com"}),
    )
    async with async_client(app) as client:
        resp = await client.get("/auth/google/callback?code=fake")
    assert resp.status_code == 200
    assert verify_jwt(resp.json()["access_token"])["sub"] == str(existing.id)
    rows = (await db_session.execute(select(User))).scalars().all()
    assert len(rows) == 1
    assert rows[0].email == "new@gmail.com"


async def test_google_callback_missing_code_is_validation_error(
    async_client: Callable[[object], httpx.AsyncClient],
) -> None:
    async with async_client(app) as client:
        resp = await client.get("/auth/google/callback")
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION"


async def test_google_redirect_is_public(
    async_client: Callable[[object], httpx.AsyncClient],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "cid")
    async with async_client(app) as client:
        resp = await client.get("/auth/google", follow_redirects=False)
    assert resp.status_code in (302, 307)
    loc = resp.headers["location"]
    assert loc.startswith("https://accounts.google.com/")
    assert "client_id=cid" in loc
    assert "redirect_uri=" in loc


async def test_me_returns_current_user(authed_client: httpx.AsyncClient, user_a: User) -> None:
    resp = await authed_client.get("/auth/me")
    assert resp.status_code == 200
    assert resp.json() == {"id": str(user_a.id), "email": user_a.email, "roles": ["driver"]}


async def test_me_without_token_is_unauthenticated(
    async_client: Callable[[object], httpx.AsyncClient],
) -> None:
    async with async_client(app) as client:
        resp = await client.get("/auth/me")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHENTICATED"


async def test_me_with_expired_and_invalid_tokens(
    async_client: Callable[[object], httpx.AsyncClient], user_a: User
) -> None:
    expired = create_jwt(user_a.id, ["driver"], expires_delta=timedelta(seconds=-1))
    async with async_client(app) as client:
        r1 = await client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})
        r2 = await client.get("/auth/me", headers={"Authorization": "Bearer nope"})
    assert r1.json()["error"]["code"] == "TOKEN_EXPIRED"
    assert r2.json()["error"]["code"] == "TOKEN_INVALID"


async def test_me_for_deleted_user_is_401(
    async_client: Callable[[object], httpx.AsyncClient],
) -> None:
    token = create_jwt(uuid.uuid4(), ["driver"])
    async with async_client(app) as client:
        resp = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


async def test_require_role_forbids_missing_role(
    async_client: Callable[[object], httpx.AsyncClient],
    make_user: Callable[..., Awaitable[User]],
    auth_headers: Callable[[User], dict[str, str]],
) -> None:
    from fastapi import Depends, FastAPI

    from services.shared.errors import register_error_handlers

    admin_only = require_role("admin")
    mini = FastAPI()
    register_error_handlers(mini)

    @mini.get("/admin")
    async def admin(_: User = Depends(admin_only)) -> dict[str, bool]:
        return {"ok": True}

    driver = await make_user()
    admin_user = await make_user(roles=["admin"])
    async with async_client(mini) as client:
        denied = await client.get("/admin", headers=auth_headers(driver))
        allowed = await client.get("/admin", headers=auth_headers(admin_user))
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "FORBIDDEN"
    assert allowed.status_code == 200


async def test_health(async_client: Callable[[object], httpx.AsyncClient]) -> None:
    async with async_client(app) as client:
        resp = await client.get("/health")
    assert resp.json() == {"status": "ok", "service": "user-service"}
