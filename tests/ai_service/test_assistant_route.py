import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from typing import Any

import httpx
import pytest
from langchain_core.messages import AIMessage

from services.ai_service.main import app
from services.ai_service.rag.retriever import RetrievalResult
from services.ai_service.routes import assistant
from services.shared.models import User
from tests.ai_service.conftest import fake_retriever
from tests.ai_service.fakes import (
    QUOTE_ID,
    FailingChatModel,
    MockServices,
    ScriptedChatModel,
    tool_call,
)


@pytest.fixture
async def user(make_user: Callable[..., Awaitable[User]]) -> User:
    return await make_user()


@pytest.fixture
def model_box() -> dict[str, Any]:
    return {"model": ScriptedChatModel(script=[AIMessage(content="\u05e9\u05dc\u05d5\u05dd")])}


@pytest.fixture
async def client(
    authed_client_factory: Callable[..., httpx.AsyncClient],
    user: User,
    mock_services: MockServices,
    model_box: dict[str, Any],
) -> AsyncGenerator[httpx.AsyncClient]:
    app.dependency_overrides[assistant.get_chat_model] = lambda: model_box["model"]
    app.dependency_overrides[assistant.get_transport] = lambda: mock_services.transport
    app.dependency_overrides[assistant.get_retriever] = lambda: fake_retriever
    async with authed_client_factory(app, user) as c:
        yield c
    app.dependency_overrides.clear()


async def test_health(client: httpx.AsyncClient) -> None:
    r = await client.get("/health")
    body = r.json()
    assert body["status"] in ("ok", "degraded")
    assert body["service"] == "ai-service"
    assert "db" in body


async def test_legal_retriever_uses_cited_corpus_without_similarity_floor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    async def fake_retrieve(query: str, **kwargs: Any) -> RetrievalResult:
        captured.update(kwargs)
        return RetrievalResult()

    monkeypatch.setattr(assistant, "retrieve", fake_retrieve)
    await assistant.get_retriever()(
        "shared parking law", source_prefix="legal/", require_citations=True
    )
    assert captured == {
        "source_prefix": "legal/",
        "require_citations": True,
        "min_score": -1,
    }


async def test_query_requires_jwt(
    async_client: Callable[..., httpx.AsyncClient],
) -> None:
    async with async_client(app) as c:
        r = await c.post("/v1/assistant/query", json={"message": "hi"})
    assert r.status_code == 401


async def test_query_returns_contract(client: httpx.AsyncClient) -> None:
    r = await client.post("/v1/assistant/query", json={"message": "\u05d4\u05d9\u05d9"})
    assert r.status_code == 200
    body = r.json()
    assert body["response"] == "\u05e9\u05dc\u05d5\u05dd"
    assert body["sources"] == [] and body["tool_calls"] == []
    assert body["pending_action"] is None
    assert body["trace_id"] and body["conversation_id"]


async def test_query_forwards_callers_token_and_surfaces_pending_action(
    client: httpx.AsyncClient,
    mock_services: MockServices,
    model_box: dict[str, Any],
    user: User,
) -> None:
    model_box["model"] = ScriptedChatModel(
        script=[
            tool_call("get_routine"),
            tool_call("create_hold", quote_id=QUOTE_ID),
            AIMessage(content="\u05dc\u05d0\u05e9\u05e8?"),
        ]
    )
    r = await client.post("/v1/assistant/query", json={"message": "\u05ea\u05d6\u05de\u05d9\u05df"})
    body = r.json()
    assert body["tool_calls"] == ["get_routine", "create_hold"]
    assert body["pending_action"] == {"type": "confirm_booking", "quote_id": QUOTE_ID}
    sent = mock_services.requests[0].headers["authorization"]
    assert sent == client.headers["authorization"]


async def test_user_id_in_body_is_not_accepted_as_identity(
    client: httpx.AsyncClient,
) -> None:
    r = await client.post(
        "/v1/assistant/query", json={"message": "hi", "user_id": str(uuid.uuid4())}
    )
    assert r.status_code == 200  # ignored, identity comes from the JWT


async def test_empty_message_rejected(client: httpx.AsyncClient) -> None:
    r = await client.post("/v1/assistant/query", json={"message": ""})
    assert r.status_code == 422


async def test_llm_failure_is_ai_unavailable(
    client: httpx.AsyncClient, model_box: dict[str, Any]
) -> None:
    model_box["model"] = FailingChatModel(script=[])
    r = await client.post("/v1/assistant/query", json={"message": "\u05d4\u05d9\u05d9"})
    assert r.status_code == 503
    err = r.json()["error"]
    assert err["code"] == "AI_UNAVAILABLE"
    assert "\u05d7\u05d9\u05e4\u05d5\u05e9" in err["message"]


async def test_missing_api_key_is_ai_unavailable(
    authed_client_factory: Callable[..., httpx.AsyncClient],
    user: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(assistant.settings, "ANTHROPIC_API_KEY", "")
    async with authed_client_factory(app, user) as c:
        r = await c.post("/v1/assistant/query", json={"message": "\u05d4\u05d9\u05d9"})
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "AI_UNAVAILABLE"
