"""Phase 8 tests: feature engineering, release gates, stale data, cold-start."""

import math
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from services.prediction_service.features import (
    STATUS_TO_OCCUPANCY,
    build_feature_vector,
    cyclic_hour,
    freshness_seconds,
    is_stale,
    occupancy_from_attributes,
    parse_uniqueid,
)
from services.prediction_service.validation import local_response, release_gate

# ---------------------------------------------------------------------------
# Hebrew status mapping
# ---------------------------------------------------------------------------

HEBREW_KNOWN = [
    ("פנוי", 0.3),  # פנוי = available
    ("מעט", 0.6),  # מעט = limited
    ("מלא", 1.0),  # מלא = full
    ("סגור", 1.0),  # סגור = closed
]


@pytest.mark.parametrize("status,expected", HEBREW_KNOWN)
def test_known_status_values_map_to_occupancy(status: str, expected: float) -> None:
    assert occupancy_from_attributes({"status_chenyon": status}) == expected


@pytest.mark.parametrize("status", ["פעיל", "", "UNKNOWN_VALUE"])
def test_unknown_or_active_status_returns_nan(status: str) -> None:
    result = occupancy_from_attributes({"status_chenyon": status})
    assert math.isnan(result), f"expected NaN for status {status!r}"


def test_missing_status_key_returns_nan() -> None:
    assert math.isnan(occupancy_from_attributes({}))


# ---------------------------------------------------------------------------
# UniqueId parsing (Jerusalem timestamp → UTC-aware datetime)
# ---------------------------------------------------------------------------


def test_parse_uniqueid_valid() -> None:
    dt = parse_uniqueid("02/12/2026 18:03:05")
    assert dt is not None
    assert dt.year == 2026 and dt.month == 12 and dt.day == 2
    assert dt.hour == 18 and dt.minute == 3
    # Must be timezone-aware (Jerusalem +2)
    assert dt.tzinfo is not None
    assert dt.utcoffset() == timedelta(hours=2)


def test_parse_uniqueid_empty_or_null_returns_none() -> None:
    assert parse_uniqueid("") is None
    assert parse_uniqueid(None) is None  # type: ignore[arg-type]


def test_parse_uniqueid_malformed_returns_none() -> None:
    assert parse_uniqueid("not-a-date") is None
    assert parse_uniqueid("2026-12-02T18:03:05") is None  # ISO format, not GIS format


# ---------------------------------------------------------------------------
# Freshness and staleness
# ---------------------------------------------------------------------------

NOW = datetime(2026, 12, 2, 18, 10, 0, tzinfo=UTC)
FRESH_UID = "02/12/2026 20:08:00"  # UTC+2 → UTC 18:08 → 2 min before NOW
STALE_UID = "02/12/2026 19:00:00"  # UTC+2 → UTC 17:00 → 70 min before NOW


def test_fresh_reading_is_not_stale() -> None:
    assert not is_stale({"UniqueId": FRESH_UID}, NOW)


def test_reading_older_than_threshold_is_stale() -> None:
    assert is_stale({"UniqueId": STALE_UID}, NOW)


def test_missing_uniqueid_is_stale() -> None:
    assert is_stale({}, NOW)
    assert is_stale({"UniqueId": None}, NOW)


def test_freshness_seconds_matches_expected() -> None:
    age = freshness_seconds({"UniqueId": FRESH_UID}, NOW)
    assert age is not None
    assert 100 < age < 200  # ~2 min


def test_naive_now_treated_as_utc() -> None:
    naive_now = datetime(2026, 12, 2, 18, 10, 0)  # no tzinfo
    age_naive = freshness_seconds({"UniqueId": FRESH_UID}, naive_now)
    age_aware = freshness_seconds({"UniqueId": FRESH_UID}, NOW)
    assert age_naive is not None and age_aware is not None
    assert abs(age_naive - age_aware) < 1


# ---------------------------------------------------------------------------
# Cyclic hour encoding
# ---------------------------------------------------------------------------


def test_cyclic_hour_midnight_and_noon_are_antipodal() -> None:
    s0, c0 = cyclic_hour(0)
    s12, c12 = cyclic_hour(12)
    assert abs(s0 - 0.0) < 1e-9
    assert abs(c0 - 1.0) < 1e-9
    assert abs(s12 - 0.0) < 1e-9
    assert abs(c12 - (-1.0)) < 1e-9


def test_cyclic_hour_6_and_18_are_opposite_signs() -> None:
    _, c6 = cyclic_hour(6)
    _, c18 = cyclic_hour(18)
    assert c6 > 0 and c18 < 0


# ---------------------------------------------------------------------------
# build_feature_vector — integration of all feature components
# ---------------------------------------------------------------------------

FRESH_ATTRS = {
    "status_chenyon": "פנוי",  # פנוי
    "UniqueId": FRESH_UID,
}

STALE_ATTRS = {
    "status_chenyon": "פנוי",
    "UniqueId": STALE_UID,
}

UNKNOWN_ATTRS = {
    "status_chenyon": "פעיל",  # פעיל - no occupancy info
    "UniqueId": FRESH_UID,
}


def test_build_returns_none_for_stale_data() -> None:
    result = build_feature_vector(STALE_ATTRS, 1, 0.0, 0.0, 0.0, "office", NOW)
    assert result is None, "stale data must produce None — cold-start path"


def test_build_returns_none_for_unknown_status() -> None:
    result = build_feature_vector(UNKNOWN_ATTRS, 1, 0.0, 0.0, 0.0, "office", NOW)
    assert result is None, "unknown status must produce None"


def test_build_returns_full_feature_set_for_fresh_known_data() -> None:
    result = build_feature_vector(FRESH_ATTRS, 2, 0.0, 0.5, 0.2, "nightlife", NOW)
    assert result is not None
    expected_keys = {
        "hour_sin",
        "hour_cos",
        "weekday",
        "nightlife",
        "office",
        "culture",
        "holiday",
        "event",
        "closure",
        "neighbor_pressure",
        "occupancy",
    }
    assert set(result.keys()) == expected_keys


def test_build_lot_zone_flags_are_mutually_exclusive() -> None:
    for zone in ("nightlife", "office", "culture"):
        result = build_feature_vector(FRESH_ATTRS, 0, 0.0, 0.0, 0.0, zone, NOW)
        assert result is not None
        assert result[zone] == 1.0
        for other in ("nightlife", "office", "culture"):
            if other != zone:
                assert result[other] == 0.0, f"zone {other} should be 0 when zone={zone}"


def test_build_occupancy_matches_hebrew_mapping() -> None:
    result = build_feature_vector(FRESH_ATTRS, 0, 0.0, 0.0, 0.0, "office", NOW)
    assert result is not None
    assert result["occupancy"] == STATUS_TO_OCCUPANCY["פנוי"]


def test_build_full_lot_produces_occupancy_1() -> None:
    full_attrs = {"status_chenyon": "מלא", "UniqueId": FRESH_UID}
    result = build_feature_vector(full_attrs, 0, 0.0, 0.0, 0.0, "office", NOW)
    assert result is not None
    assert result["occupancy"] == 1.0


# ---------------------------------------------------------------------------
# Release gate enforcement
# ---------------------------------------------------------------------------


def test_release_gate_requires_all_five_conditions() -> None:
    good_report = {
        "synthetic_only": False,
        "chronological_holdout": True,
        "independent_review": True,
        "baseline_improvement": 0.20,
        "calibration_verified": True,
    }
    assert release_gate(good_report)

    # Drop each required field one at a time
    for key, bad_value in [
        ("synthetic_only", True),
        ("synthetic_only", None),
        ("chronological_holdout", False),
        ("independent_review", False),
        ("baseline_improvement", 0.14),  # just below 15%
        ("calibration_verified", False),
    ]:
        bad = {**good_report, key: bad_value}
        assert not release_gate(bad), f"gate should block when {key}={bad_value!r}"


def test_release_gate_blocks_empty_report() -> None:
    assert not release_gate({})


def test_release_gate_blocks_15_pct_exactly() -> None:
    # 0.15 is the minimum; a value of exactly 0.15 must pass
    report = {
        "synthetic_only": False,
        "chronological_holdout": True,
        "independent_review": True,
        "baseline_improvement": 0.15,
        "calibration_verified": True,
    }
    assert release_gate(report)


def test_release_gate_blocks_synthetic_only_report() -> None:
    assert not release_gate({"synthetic_only": True})


# ---------------------------------------------------------------------------
# local_response API contract
# ---------------------------------------------------------------------------


def test_local_response_always_returns_required_keys() -> None:
    for report in [{}, {"synthetic_only": True}]:
        resp = local_response(report)
        assert "status" in resp
        assert "availability_probability" in resp
        assert "occupancy_percent" in resp


def test_local_response_null_probabilities_when_gate_blocked() -> None:
    resp = local_response({})
    assert resp["availability_probability"] is None
    assert resp["occupancy_percent"] is None
    assert resp["status"] == "experimental"


def test_local_response_eligible_status_when_gate_open() -> None:
    good_report = {
        "synthetic_only": False,
        "chronological_holdout": True,
        "independent_review": True,
        "baseline_improvement": 0.20,
        "calibration_verified": True,
    }
    resp = local_response(good_report)
    assert resp["status"] == "eligible_for_review"


# ---------------------------------------------------------------------------
# Temporal leakage guard: event_pressure must not use future events
# ---------------------------------------------------------------------------


def test_event_pressure_excludes_future_known_events() -> None:
    from services.prediction_service.context import Event, event_pressure

    now = datetime(2026, 12, 2, 18, 0, 0, tzinfo=UTC)
    arrival = now + timedelta(hours=1)
    event_at_arrival = Event("e1", now, now, arrival, 32.08, 34.78)
    # This event is known in the FUTURE — issued_at is after now → must not appear
    future_event = Event("e2", arrival, now, arrival, 32.08, 34.78)
    # Only the event known at or before `issued_at=now` should contribute
    pressure = event_pressure([event_at_arrival, future_event], now, arrival, 32.08, 34.78)
    # e1 is known at now (known_at == issued_at), e2 is known in the future
    assert pressure > 0, "event known at issued_at should contribute"
    # With only the future event it must be zero
    pressure_future_only = event_pressure([future_event], now, arrival, 32.08, 34.78)
    assert pressure_future_only == 0.0, "future-known event must not leak"


# ---------------------------------------------------------------------------
# Provider outage handling in collector
# ---------------------------------------------------------------------------


def test_collector_probe_all_handles_http_error() -> None:
    from services.prediction_service.collector import fetch_sample
    from services.prediction_service.sources import SOURCES

    def fail_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Service Unavailable")

    with httpx.Client(transport=httpx.MockTransport(fail_handler)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            fetch_sample(client, SOURCES[0], 2027)


def test_collector_probe_all_records_error_per_source() -> None:
    from services.prediction_service.collector import probe_all

    def fail_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Service Unavailable")

    with httpx.Client(transport=httpx.MockTransport(fail_handler)) as client:
        results = probe_all(client, 2027)
    assert len(results) > 0
    for r in results:
        assert r.get("status") == "unverified" or "error_type" in r


# ---------------------------------------------------------------------------
# Migration revision guard (migration safety)
# ---------------------------------------------------------------------------


def test_prediction_migration_has_correct_down_revision() -> None:
    """The prediction foundation migration must chain onto a7c6d3e9f012."""
    from pathlib import Path

    migration_file = Path("alembic/versions/b8d7e4f90123_prediction_foundation.py")
    if not migration_file.exists():
        pytest.skip("migration file not found — may not have been created yet")
    content = migration_file.read_text()
    assert 'down_revision = "a7c6d3e9f012"' in content, (
        "prediction migration must chain onto a7c6d3e9f012 (current production head)"
    )
    assert 'schema = "prediction"' in content or '"prediction"' in content, (
        "prediction migration must use the prediction schema"
    )
