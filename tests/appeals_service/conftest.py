from collections.abc import AsyncGenerator, Awaitable, Callable, Iterator
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from services.appeals_service.main import app
from services.appeals_service.services import clock, extraction
from services.shared.models import User

NOW = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)

# Minimal valid file headers; content beyond the magic bytes is irrelevant to the fake extractor.
PNG = b"\x89PNG\r\n\x1a\n" + b"ticket-image-bytes"
PDF = b"%PDF-1.4\n" + b"ticket-pdf-bytes"

GOOD_RAW: dict[str, Any] = {
    "ticket_number": {"value": "12345678", "confidence": 0.97},
    "authority": {"value": "עיריית תל אביב-יפו", "confidence": 0.95},
    "violation_date": {"value": "2026-11-20", "confidence": 0.9},
    "violation_reason": {"value": "חניה באזור אדום לבן", "confidence": 0.85},
    "vehicle_plate": {"value": "12-345-67", "confidence": 0.6},
    "location": {"value": "רחוב דיזנגוף 100", "confidence": 0.9},
    "amount": {"value": "250 ₪", "confidence": 0.9},
}


class FakeExtractor:
    def __init__(self, raw: dict[str, Any] | None = None, fail: bool = False) -> None:
        self.raw = GOOD_RAW if raw is None else raw
        self.fail = fail
        self.calls: list[tuple[str, bytes]] = []

    async def extract(self, content_type: str, data: bytes) -> dict[str, Any]:
        self.calls.append((content_type, data))
        if self.fail:
            raise RuntimeError("model unavailable")
        return self.raw


@pytest.fixture(autouse=True)
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> dict[str, datetime]:
    state = {"now": NOW}
    monkeypatch.setattr(clock, "utcnow", lambda: state["now"])
    return state


@pytest.fixture
def fake_extractor() -> Iterator[FakeExtractor]:
    fake = FakeExtractor()
    extraction.set_extractor(fake)
    yield fake
    extraction.set_extractor(None)


@pytest.fixture
async def driver(make_user: Callable[..., Awaitable[User]]) -> User:
    return await make_user(email="appeal-driver@example.com")


@pytest.fixture
async def other_driver(make_user: Callable[..., Awaitable[User]]) -> User:
    return await make_user(email="appeal-other@example.com")


@pytest.fixture
async def client(
    authed_client_factory: Callable[..., httpx.AsyncClient], driver: User
) -> AsyncGenerator[httpx.AsyncClient]:
    async with authed_client_factory(app, driver) as c:
        yield c


@pytest.fixture
async def other_client(
    authed_client_factory: Callable[..., httpx.AsyncClient], other_driver: User
) -> AsyncGenerator[httpx.AsyncClient]:
    async with authed_client_factory(app, other_driver) as c:
        yield c


async def upload(
    client: httpx.AsyncClient, data: bytes = PNG, content_type: str = "image/png"
) -> httpx.Response:
    return await client.post("/v1/appeals", files={"file": ("ticket", data, content_type)})


FIELDS_BODY = {
    "ticket_number": "12345678",
    "authority": "tel_aviv",
    "violation_date": "2026-11-20",
    "violation_reason": "חניה באזור אדום לבן",
    "vehicle_plate": "1234567",
    "location": "רחוב דיזנגוף 100",
    "amount": "250",
}

ANSWERS_BODY = {
    "ground": "signage_unclear",
    "facts": "התמרור היה מוסתר על ידי ענפי עץ ולא נראה מהמקום שבו חניתי.",
    "evidence": "צילום של התמרור המוסתר",
}


async def to_draft(client: httpx.AsyncClient, data: bytes = PNG) -> dict[str, Any]:
    resp = await upload(client, data)
    assert resp.status_code == 201, resp.text
    aid = resp.json()["id"]
    assert (await client.put(f"/v1/appeals/{aid}/fields", json=FIELDS_BODY)).status_code == 200
    assert (await client.put(f"/v1/appeals/{aid}/answers", json=ANSWERS_BODY)).status_code == 200
    resp = await client.post(f"/v1/appeals/{aid}/drafts")
    assert resp.status_code == 201, resp.text
    return dict(resp.json())


def fill_placeholders(body: str) -> str:
    return body.replace("[שם מלא]", "ישראל ישראלי").replace("[מספר תעודת זהות]", "000000018")


async def to_approved(client: httpx.AsyncClient, data: bytes = PNG) -> dict[str, Any]:
    appeal = await to_draft(client, data)
    aid = appeal["id"]
    resp = await client.put(
        f"/v1/appeals/{aid}/drafts/current",
        json={"body": fill_placeholders(appeal["draft"]["body"])},
    )
    assert resp.status_code == 200, resp.text
    draft = resp.json()["draft"]
    resp = await client.post(
        f"/v1/appeals/{aid}/approve",
        json={"draft_id": draft["id"], "text_hash": draft["text_hash"]},
    )
    assert resp.status_code == 200, resp.text
    return dict(resp.json())
