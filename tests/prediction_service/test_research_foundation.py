from datetime import UTC, datetime, timedelta

from services.prediction_service.context import (
    Event,
    distance_m,
    event_pressure,
    explain_scenario,
)
from services.prediction_service.validation import local_response, release_gate


def test_future_information_and_cancellation() -> None:
    now = datetime.now(UTC)
    arrival = now + timedelta(hours=1)
    event = Event("a", now, now, arrival, 32, 34)
    cancelled = Event("a", arrival, now, arrival, 32, 34, True)
    assert event_pressure([event, cancelled], now, arrival, 32, 34) == 1
    assert event_pressure([event, cancelled], arrival, arrival, 32, 34) == 0


def test_distance() -> None:
    assert distance_m(32, 34, 32, 34) == 0
    assert 110000 < distance_m(0, 0, 1, 0) < 112000


def test_explanation() -> None:
    assert explain_scenario(lambda x: x["a"] + x["b"], {"a": 3, "b": 1}, {"a": 0, "b": 0}) == [
        ("a", 3),
        ("b", 1),
    ]


def test_no_synthetic_release() -> None:
    assert not release_gate({"synthetic_only": True})
    assert local_response({})["availability_probability"] is None
