import httpx
import pytest

from services.prediction_service.collector import fetch_sample
from services.prediction_service.sources import SOURCES


def test_arcgis_sample() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["resultRecordCount"] == "2"
        return httpx.Response(200, json={"features": [{"attributes": {"id": 1}}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = fetch_sample(client, SOURCES[0], 2027)
    assert result["fields"] == ["id"]
    assert result["sample_count"] == 1


def test_arcgis_error_envelope() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"error": {"code": 400}})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(ValueError):
            fetch_sample(client, SOURCES[0], 2027)


def test_discovery_rejected() -> None:
    with httpx.Client() as client:
        with pytest.raises(ValueError):
            fetch_sample(client, SOURCES[-1], 2027)
