"""Behavioral tests for experimental contextual demand estimation."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from services.public_lots_service.services.context_forecast import (
    Area,
    CalendarKind,
    Context,
    Observation,
    estimate_demand,
)

ISSUED = datetime(2026, 12, 1, 8, tzinfo=UTC)
FRIDAY = datetime(2026, 12, 4, 8, tzinfo=UTC)
BEACH = Context("lot-a", FRIDAY, Area.BEACH, CalendarKind.REGULAR, rain_mm=0)


def _observation(weeks: int, status: str = "AVAILABLE") -> Observation:
    at = FRIDAY - timedelta(weeks=weeks)
    return Observation(replace(BEACH, at=at), at + timedelta(minutes=1), status, "live")


def test_cold_start_weekend_rain_and_area_are_distinct() -> None:
    dry = estimate_demand(BEACH, ISSUED)
    wet = estimate_demand(replace(BEACH, rain_mm=2), ISSUED)
    weekday = estimate_demand(replace(BEACH, at=ISSUED + timedelta(days=1)), ISSUED)
    assert dry.source == "heuristic"
    assert dry.evidence_days == 0
    assert dry.demand_index == 0.75
    assert wet.demand_index == pytest.approx(0.60)
    assert weekday.demand_index == 0.45
    office = estimate_demand(replace(BEACH, area=Area.OFFICE), ISSUED)
    assert office.demand_index == 0.25


def test_explicit_holiday_overrides_weekday_and_eve_is_separate() -> None:
    ordinary = replace(BEACH, at=ISSUED + timedelta(days=1), area=Area.OFFICE)
    holiday = replace(ordinary, calendar=CalendarKind.HOLIDAY, holiday_code="example")
    assert estimate_demand(ordinary, ISSUED).demand_index == 0.75
    assert estimate_demand(holiday, ISSUED).demand_index == 0.25
    retail = replace(ordinary, area=Area.RETAIL)
    eve = replace(retail, calendar=CalendarKind.HOLIDAY_EVE, holiday_code="example")
    assert estimate_demand(eve, ISSUED).demand_index == 0.75
    assert estimate_demand(retail, ISSUED).demand_index == 0.5


@pytest.mark.parametrize("calendar", [CalendarKind.UNKNOWN, CalendarKind.YOM_KIPPUR])
def test_no_generic_prior_for_unknown_calendar_or_special_day(calendar: CalendarKind) -> None:
    result = estimate_demand(replace(BEACH, calendar=calendar), ISSUED)
    assert result.source == "unavailable"
    assert result.demand_index is None


def test_unknown_area_and_missing_weather_are_explicit() -> None:
    assert estimate_demand(replace(BEACH, area=Area.UNKNOWN), ISSUED).demand_index is None
    result = estimate_demand(replace(BEACH, rain_mm=None), ISSUED)
    assert "weather_missing" in result.reasons
    assert result.source == "heuristic"


def test_independent_days_drive_shrinkage_not_poll_count() -> None:
    observations = [_observation(i) for i in (1, 2, 3)]
    one_day_repeated = [observations[0]] * 100
    cold = estimate_demand(BEACH, ISSUED, one_day_repeated)
    assert cold.source == "heuristic"
    assert cold.evidence_days == 1
    result = estimate_demand(BEACH, ISSUED, observations + one_day_repeated)
    assert result.source == "hybrid"
    assert result.evidence_days == 3
    assert result.demand_index == pytest.approx((5 * 0.75 + 3 * 0.25) / 8)


def test_latest_unknown_correction_supersedes_previous_valid_observation() -> None:
    observations = [_observation(i) for i in (1, 2, 3)]
    correction = replace(
        observations[0], fetched_at=observations[0].fetched_at + timedelta(minutes=1),
        status="UNKNOWN",
    )
    result = estimate_demand(BEACH, ISSUED, [*observations, correction])
    assert result.source == "heuristic"
    assert result.evidence_days == 2


def test_excludes_sample_other_lot_future_fetch_and_different_weather() -> None:
    original = _observation(1)
    observations = [
        replace(original, source="sample"),
        replace(original, context=replace(original.context, lot_id="lot-b")),
        replace(original, fetched_at=ISSUED + timedelta(minutes=1)),
        replace(original, context=replace(original.context, rain_mm=2)),
        replace(original, status="CLOSED"),
    ]
    result = estimate_demand(BEACH, ISSUED, observations)
    assert result.evidence_days == 0
    assert result.source == "heuristic"


def test_calendar_matching_does_not_pool_different_holidays() -> None:
    target = replace(BEACH, calendar=CalendarKind.HOLIDAY, holiday_code="holiday-a")
    previous = _observation(1)
    other_holiday = replace(
        previous,
        context=replace(previous.context, calendar=CalendarKind.HOLIDAY, holiday_code="holiday-b"),
    )
    assert estimate_demand(target, ISSUED, [other_holiday]).evidence_days == 0


def test_invalid_inputs_are_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        replace(BEACH, at=FRIDAY.replace(tzinfo=None))
    with pytest.raises(ValueError, match="nonnegative"):
        replace(BEACH, rain_mm=float("nan"))
    with pytest.raises(ValueError, match="holiday code"):
        replace(BEACH, calendar=CalendarKind.HOLIDAY)
    with pytest.raises(ValueError, match="next seven days"):
        estimate_demand(replace(BEACH, at=ISSUED), ISSUED)
    with pytest.raises(ValueError, match="next seven days"):
        estimate_demand(replace(BEACH, at=ISSUED + timedelta(days=8)), ISSUED)
