"""Deterministic stand-ins for the LLM and the downstream services."""

import json
import uuid
from collections.abc import Callable, Sequence
from typing import Any

import httpx
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

QUOTE_ID = "11111111-1111-4111-8111-111111111111"
LISTING_ID = "22222222-2222-4222-8222-222222222222"


def tool_call(name: str, **args: Any) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": args, "id": f"call_{uuid.uuid4().hex[:8]}"}],
    )


class ScriptedChatModel(BaseChatModel):
    """Replays pre-scripted AIMessages; records what it was shown on every turn."""

    script: list[AIMessage]
    seen: list[list[BaseMessage]] = []
    cursor: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "ScriptedChatModel":
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.seen.append(list(messages))
        message = self.script[self.cursor]
        self.cursor += 1
        return ChatResult(generations=[ChatGeneration(message=message)])


class FailingChatModel(ScriptedChatModel):
    def _generate(self, *args: Any, **kwargs: Any) -> ChatResult:
        raise RuntimeError("anthropic is down")


LOTS = {
    "lots": [
        {
            "id": "lot-near",
            "name": "\u05d7\u05e0\u05d9\u05d5\u05df \u05d3\u05d9\u05d6\u05e0\u05d2\u05d5\u05e3 \u05e1\u05e0\u05d8\u05e8",
            "lat": 32.0753,
            "lon": 34.7747,
            "city": "tel_aviv",
            "status": "AVAILABLE",
            "source": "live",
            "freshness_minutes": 2.0,
            "is_stale": False,
            "tariff_day": 12.0,
            "tariff_night": 6.0,
            "confidence": 1.0,
            "distance_m": 150.0,
            "score": 0.8,
        },
        {
            "id": "lot-unknown",
            "name": "\u05d7\u05e0\u05d9\u05d5\u05df \u05d2\u05d5\u05e8\u05d3\u05d5\u05df",
            "lat": 32.08,
            "lon": 34.77,
            "city": "tel_aviv",
            "status": "UNKNOWN",
            "source": "none",
            "freshness_minutes": None,
            "is_stale": False,
            "tariff_day": 10.0,
            "tariff_night": None,
            "confidence": 0.0,
            "distance_m": 300.0,
            "score": 0.4,
        },
        {
            "id": "lot-stale",
            "name": "\u05d7\u05e0\u05d9\u05d5\u05df \u05d4\u05d1\u05d9\u05de\u05d4",
            "lat": 32.07,
            "lon": 34.78,
            "city": "tel_aviv",
            "status": "AVAILABLE",
            "source": "live",
            "freshness_minutes": 25.0,
            "is_stale": True,
            "tariff_day": 14.0,
            "tariff_night": 7.0,
            "confidence": 0.5,
            "distance_m": 400.0,
            "score": 0.5,
        },
    ]
}
LISTINGS = [
    {
        "id": LISTING_ID,
        "lat": 32.0755,
        "lon": 34.775,
        "city": "tel_aviv",
        "access_type": "gate",
        "package_type": "hourly",
        "distance_m": 220.0,
        "total": "30.00",
    }
]
ROUTINES = [
    {
        "id": "33333333-3333-4333-8333-333333333333",
        "user_id": "44444444-4444-4444-8444-444444444444",
        "label": "\u05e2\u05d1\u05d5\u05d3\u05d4",
        "destination_lat": 32.0853,
        "destination_lon": 34.7818,
        "day_of_week": 0,
        "departure_time": "08:30",
        "city": "tel_aviv",
    }
]


class MockServices:
    """httpx.MockTransport emulating user, public-lots and marketplace services."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.failing_prefixes: set[str] = set()
        self.lots: dict[str, Any] = LOTS
        self.transport = httpx.MockTransport(self._handle)

    def paths(self, method: str | None = None) -> list[str]:
        return [r.url.path for r in self.requests if method is None or r.method == method]

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        if any(path.startswith(p) for p in self.failing_prefixes):
            return httpx.Response(503, json={"error": {"code": "INTERNAL", "message": "down"}})
        routes: dict[tuple[str, str], Callable[[], httpx.Response]] = {
            ("GET", "/v1/lots/search"): lambda: httpx.Response(200, json=self.lots),
            ("GET", "/v1/listings/search"): lambda: httpx.Response(200, json=LISTINGS),
            ("GET", "/v1/routines"): lambda: httpx.Response(200, json=ROUTINES),
            ("POST", "/v1/quotes"): lambda: httpx.Response(
                201,
                json={
                    "id": QUOTE_ID,
                    "listing_id": json.loads(request.content)["listing_id"],
                    "start_at": "2030-01-02T07:00:00Z",
                    "end_at": "2030-01-02T09:00:00Z",
                    "total": "30.00",
                    "expires_at": "2030-01-02T06:15:00Z",
                },
            ),
        }
        if (request.method, path) in routes:
            return routes[(request.method, path)]()
        if request.method == "GET" and path.startswith("/v1/lots/"):
            lot_id = path.rsplit("/", 1)[1]
            for lot in self.lots["lots"]:
                if lot["id"] == lot_id:
                    return httpx.Response(200, json=lot)
            return httpx.Response(404, json={"error": {"code": "NOT_FOUND", "message": "Lot"}})
        return httpx.Response(404, json={"error": {"code": "NOT_FOUND", "message": "no route"}})
