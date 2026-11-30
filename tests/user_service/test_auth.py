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

CB = "/auth/google/callback?code=fake&state=n1"
STATE = {"oauth_state": "n1"}


async def _callback(client: httpx.AsyncClient, url: str, cookies: dict[str, str]) -> httpx.Response:
    for name, value in cookies.items():
        client.cookies.set(name, value)
    return await client.get(url)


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


def test_jwt_without_exp_is_invalid() -> None:
    token = jwt.encode({"sub": str(uuid.uuid4())}, settings.JWT_SECRET, algorithm="HS256")
    with pytest.raises(AppError) as exc:
        verify_jwt(token)
    assert exc.value.code == "TOKEN_INVALID"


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
        resp = await _callback(client, CB, STATE)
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
        resp = await _callback(client, CB, STATE)
    assert resp.status_code == 200
    assert verify_jwt(resp.json()["access_token"])["sub"] == str(existing.id)
    rows = (await db_session.execute(select(User))).scalars().all()
    assert len(rows) == 1
    assert rows[0].email == "new@gmail.com"


@pytest.mark.parametrize(
    ("query", "cookies"),
    [
        ("code=x", {"oauth_state": "n1"}),
        ("code=x&state=n1", {}),
        ("code=x&state=other", {"oauth_state": "n1"}),
    ],
)
async def test_google_callback_rejects_bad_state(
    async_client: Callable[[object], httpx.AsyncClient],
    monkeypatch: pytest.MonkeyPatch,
    query: str,
    cookies: dict[str, str],
) -> None:
    exchange = AsyncMock(return_value={"sub": "g1", "email": "e@x.com"})
    monkeypatch.setattr("services.user_service.services.oauth.exchange_code", exchange)
    async with async_client(app) as client:
        resp = await _callback(client, f"/auth/google/callback?{query}", cookies)
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "OAUTH_STATE_INVALID"
    exchange.assert_not_called()


async def test_google_callback_clears_state_cookie(
    async_client: Callable[[object], httpx.AsyncClient],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "services.user_service.services.oauth.exchange_code",
        AsyncMock(return_value={"sub": "g9", "email": "e9@x.com"}),
    )
    async with async_client(app) as client:
        resp = await _callback(client, CB, STATE)
    assert "oauth_state" in resp.headers["set-cookie"]
    assert "max-age=0" in resp.headers["set-cookie"].lower()


async def test_exchange_code_upstream_failures_are_502(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from services.user_service.services import oauth

    real = httpx.AsyncClient

    def client_with(handler: Callable[[httpx.Request], httpx.Response]) -> None:
        monkeypatch.setattr(
            oauth.httpx,
            "AsyncClient",
            lambda **kw: real(transport=httpx.MockTransport(handler), **kw),
        )

    def network_error(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    def token_500(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    def no_access_token(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={})

    def no_email(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "t"})
        return httpx.Response(200, json={"sub": "s"})

    for handler in (network_error, token_500, no_access_token, no_email):
        client_with(handler)
        with pytest.raises(AppError) as exc:
            await oauth.exchange_code("c")
        assert exc.value.code == "OAUTH_FAILED"
        assert exc.value.status == 502


@pytest.mark.parametrize(
    ("claims", "status"),
    [
        ({"sub": "subject", "email": "driver@example.org", "email_verified": True}, 200),
        ({"sub": "subject", "email": "driver@example.org", "email_verified": False}, 403),
        ({"sub": "subject", "email": "driver@example.org"}, 502),
        ({"sub": "subject", "email": "driver@example.org", "email_verified": "true"}, 502),
        ({"sub": "subject", "email": "driver@example.org", "email_verified": 1}, 502),
        ({"sub": " ", "email": "driver@example.org", "email_verified": True}, 502),
        ({"sub": "subject", "email": None, "email_verified": True}, 502),
    ],
)
async def test_google_userinfo_requires_verified_identity(
    claims: dict[str, object], status: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    from services.user_service.services import oauth

    def google(request: httpx.Request) -> httpx.Response:
        if str(request.url) == oauth.TOKEN_URL:
            return httpx.Response(200, json={"access_token": "token"})
        assert str(request.url) == oauth.USERINFO_URL
        assert request.headers["Authorization"] == "Bearer token"
        return httpx.Response(200, json=claims)

    client = httpx.AsyncClient(transport=httpx.MockTransport(google))
    monkeypatch.setattr(oauth.httpx, "AsyncClient", lambda **kwargs: client)
    if status == 200:
        assert await oauth.exchange_code("code") == {
            "sub": "subject",
            "email": "driver@example.org",
        }
    else:
        with pytest.raises(AppError) as exc:
            await oauth.exchange_code("code")
        assert exc.value.status == status
        assert exc.value.code == "OAUTH_FAILED"


async def test_google_callback_missing_code_is_validation_error(
    async_client: Callable[[object], httpx.AsyncClient],
) -> None:
    async with async_client(app) as client:
        resp = await _callback(client, "/auth/google/callback", {"oauth_state": "n1"})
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
    cookie = resp.cookies["oauth_state"]
    assert f"state={cookie}" in loc
    set_cookie = resp.headers["set-cookie"].lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert "max-age=600" in set_cookie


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
    assert resp.headers["www-authenticate"] == "Bearer"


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
    body = resp.json()
    assert body["status"] in ("ok", "degraded")
    assert body["service"] == "user-service"
    assert "db" in body


async def test_dev_login_upserts_user_and_returns_token(
    async_client: Callable[[object], httpx.AsyncClient],
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "ENV", "dev")
    async with async_client(app) as client:
        first = await client.post(
            "/auth/dev-login", json={"email": "dev@example.com", "roles": ["driver", "host"]}
        )
        second = await client.post(
            "/auth/dev-login", json={"email": "dev@example.com", "roles": ["driver"]}
        )
    assert first.status_code == 200
    assert first.json()["token_type"] == "bearer"
    assert verify_jwt(first.json()["access_token"])["roles"] == ["driver", "host"]
    assert (
        verify_jwt(second.json()["access_token"])["sub"]
        == (verify_jwt(first.json()["access_token"])["sub"])
    )
    rows = (await db_session.execute(select(User))).scalars().all()
    assert [(u.google_sub, u.roles) for u in rows] == [("dev:dev@example.com", ["driver"])]


async def test_dev_login_rejects_unknown_role(
    async_client: Callable[[object], httpx.AsyncClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "ENV", "dev")
    async with async_client(app) as client:
        resp = await client.post(
            "/auth/dev-login", json={"email": "x@example.com", "roles": ["admin"]}
        )
    assert resp.status_code == 422


async def test_dev_login_is_404_outside_dev(
    async_client: Callable[[object], httpx.AsyncClient],
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "ENV", "prod")
    async with async_client(app) as client:
        resp = await client.post(
            "/auth/dev-login", json={"email": "x@example.com", "roles": ["host"]}
        )
    assert resp.status_code == 404
    assert (await db_session.execute(select(User))).scalars().all() == []


async def test_become_host_adds_role_and_is_idempotent(
    authed_client: httpx.AsyncClient, db_session: AsyncSession, user_a: User
) -> None:
    r = await authed_client.post("/auth/me/become-host")
    assert r.status_code == 200
    assert sorted(r.json()["roles"]) == ["driver", "host"]
    r2 = await authed_client.post("/auth/me/become-host")
    assert r2.status_code == 200
    assert sorted(r2.json()["roles"]) == ["driver", "host"]
    await db_session.refresh(user_a)
    assert sorted(user_a.roles) == ["driver", "host"]
    assert (await authed_client.get("/auth/me")).json()["roles"].count("host") == 1


async def test_become_host_requires_auth() -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await client.post("/auth/me/become-host")).status_code == 401
