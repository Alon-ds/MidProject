import httpx
import pytest

from scripts.poll_gis import _required, poll_once


async def test_poll_once_calls_protected_ingest_endpoint() -> None:
    seen: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"lots_upserted": 94, "snapshots_created": 94})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        result = await poll_once(client, "https://lots.test/v1/lots/ingest", "secret")
    assert result == {"lots_upserted": 94, "snapshots_created": 94}
    assert seen[0].headers["x-internal-key"] == "secret"


def test_required_rejects_missing_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GIS_INGEST_URL", raising=False)
    with pytest.raises(RuntimeError, match="GIS_INGEST_URL"):
        _required("GIS_INGEST_URL")
