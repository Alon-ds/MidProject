"""DS-011 / DS-012: Israeli calendar feature tests."""

import json
from datetime import datetime

from services.prediction_service.calendar import (
    calendar_features,
    features_to_dict,
    parse_hebcal_json,
)


def _dt(iso: str) -> datetime:
    return datetime.fromisoformat(iso)


class TestCalendarFeatures:
    def test_saturday_shabbat_flags(self) -> None:
        # Saturday noon in Jerusalem
        dt = _dt("2026-12-05T10:00:00+00:00")  # 2026-12-05 is a Saturday; 10 UTC = 12 Jerusalem
        cf = calendar_features(dt)
        assert cf.is_saturday
        assert not cf.is_friday

    def test_friday_shabbat_approach(self) -> None:
        # Friday 13:00 Jerusalem (11:00 UTC in winter, UTC+2)
        dt = _dt("2026-12-04T11:00:00+00:00")  # Friday
        cf = calendar_features(dt)
        assert cf.is_friday
        assert cf.is_shabbat_approach  # hour >= 12 in Jerusalem

    def test_friday_morning_not_shabbat_approach(self) -> None:
        dt = _dt("2026-12-04T07:00:00+00:00")  # Friday 09:00 Jerusalem (before 12)
        cf = calendar_features(dt)
        assert cf.is_friday
        assert not cf.is_shabbat_approach

    def test_saturday_post_shabbat(self) -> None:
        # Saturday 20:00 Jerusalem (18:00 UTC in winter)
        dt = _dt("2026-12-05T18:00:00+00:00")
        cf = calendar_features(dt)
        assert cf.is_saturday
        assert cf.is_post_shabbat

    def test_holiday_flag(self) -> None:
        from datetime import date

        dt = _dt("2026-12-07T10:00:00+00:00")
        holidays = frozenset([date(2026, 12, 7)])
        cf = calendar_features(dt, holidays=holidays)
        assert cf.is_holiday

    def test_holiday_eve_flag(self) -> None:
        from datetime import date

        dt = _dt("2026-12-06T10:00:00+00:00")
        holiday_eves = frozenset([date(2026, 12, 6)])
        cf = calendar_features(dt, holiday_eves=holiday_eves)
        assert cf.is_holiday_eve

    def test_weekday_zero_is_monday(self) -> None:
        # 2026-11-30 is a Monday
        dt = _dt("2026-11-30T10:00:00+00:00")
        cf = calendar_features(dt)
        assert cf.weekday == 0  # Monday

    def test_hour_cyclic_sin_cos_range(self) -> None:
        dt = _dt("2026-12-02T10:00:00+00:00")
        cf = calendar_features(dt)
        assert -1.0 <= cf.hour_sin <= 1.0
        assert -1.0 <= cf.hour_cos <= 1.0

    def test_features_to_dict_all_floats(self) -> None:
        dt = _dt("2026-12-02T10:00:00+00:00")
        cf = calendar_features(dt)
        d = features_to_dict(cf)
        assert all(isinstance(v, float) for v in d.values())


class TestParseHebcalJson:
    def _make_payload(self, items: list[dict]) -> str:
        return json.dumps({"title": "test", "items": items})

    def test_parses_holiday_dates(self) -> None:
        payload = self._make_payload(
            [
                {"category": "holiday", "date": "2026-12-02", "title": "Some Holiday"},
                {"category": "minor", "date": "2026-12-03", "title": "Minor"},
            ]
        )
        holidays, eves = parse_hebcal_json(payload)
        from datetime import date

        assert date(2026, 12, 2) in holidays
        assert date(2026, 12, 3) not in holidays

    def test_holiday_eve_is_day_before(self) -> None:
        from datetime import date

        payload = self._make_payload(
            [
                {"category": "holiday", "date": "2026-12-02", "title": "Some Holiday"},
            ]
        )
        holidays, eves = parse_hebcal_json(payload)
        assert date(2026, 12, 1) in eves  # eve = day before the holiday

    def test_empty_items(self) -> None:
        holidays, eves = parse_hebcal_json(json.dumps({"items": []}))
        assert len(holidays) == 0
        assert len(eves) == 0

    def test_malformed_date_skipped(self) -> None:
        payload = self._make_payload(
            [
                {"category": "holiday", "date": "not-a-date", "title": "Bad"},
            ]
        )
        holidays, eves = parse_hebcal_json(payload)
        assert len(holidays) == 0
