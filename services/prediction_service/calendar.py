"""Israeli calendar and holiday features for parking demand prediction.

DS-011: Local calendar features (Asia/Jerusalem, hour/DOW/Friday/Saturday/holidays).
DS-012: Israeli holidays via HebCal JSON API (read-only probe, no writes).

All times are converted to Asia/Jerusalem local time before feature extraction.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

JERUSALEM = ZoneInfo("Asia/Jerusalem")

# Tel Aviv commercial hours: Sunday–Thursday 08:00–21:00, Friday 08:00–14:00.
# Saturday is Shabbat — most commercial lots are closed or reduced.
BUSINESS_HOUR_RANGES: dict[int, tuple[int, int] | None] = {
    # weekday (Python Mon=0): (open_hour, close_hour) or None for closed
    0: (8, 21),  # Monday
    1: (8, 21),  # Tuesday
    2: (8, 21),  # Wednesday
    3: (8, 21),  # Thursday
    4: (8, 21),  # Friday (special: closes ~14:00 for Shabbat)
    5: None,  # Saturday — Shabbat
    6: (8, 21),  # Sunday — in Israel, the work week starts Sunday
}

# Approximate Shabbat window: Friday afternoon through Saturday night.
# Friday exit starts ~hour 13, Shabbat ends when 3 stars appear (~hour 20 Sat).
SHABBAT_APPROACH_HOUR = 12  # Friday hour at which Shabbat approach begins
SHABBAT_END_HOUR = 20  # Saturday hour at which Shabbat ends


@dataclass(frozen=True)
class CalendarFeatures:
    """Named calendar features for a single observation time in Jerusalem local time."""

    hour: int  # 0–23
    hour_sin: float  # cyclic
    hour_cos: float  # cyclic
    weekday: int  # Python weekday: Mon=0 … Sun=6
    is_friday: bool
    is_saturday: bool  # Shabbat
    is_shabbat_approach: bool  # Friday 12:00–end
    is_post_shabbat: bool  # Saturday 20:00–end
    is_holiday: bool
    is_holiday_eve: bool  # day before a holiday (similar demand pattern to Friday)
    is_business_hours: bool
    week_of_year: int


def _cyclic(hour: int) -> tuple[float, float]:
    from math import cos, pi, sin

    rad = hour * pi / 12
    return sin(rad), cos(rad)


def _is_business_hours(weekday: int, hour: int) -> bool:
    rng = BUSINESS_HOUR_RANGES.get(weekday)
    if rng is None:
        return False
    return rng[0] <= hour < rng[1]


def calendar_features(
    dt: datetime,
    holidays: frozenset[date] = frozenset(),
    holiday_eves: frozenset[date] = frozenset(),
) -> CalendarFeatures:
    """Extract calendar features from a UTC-aware datetime.

    Converts to Asia/Jerusalem for all feature extraction. The holidays set
    should be pre-computed from a HebCal JSON response (read_hebcal_json).
    """
    if dt.tzinfo is None:
        from datetime import UTC

        dt = dt.replace(tzinfo=UTC)
    local = dt.astimezone(JERUSALEM)
    h = local.hour
    wd = local.weekday()  # Mon=0 … Sun=6
    today = local.date()
    hour_sin, hour_cos = _cyclic(h)
    is_friday = wd == 4
    is_saturday = wd == 5
    is_shabbat_approach = is_friday and h >= SHABBAT_APPROACH_HOUR
    is_post_shabbat = is_saturday and h >= SHABBAT_END_HOUR
    return CalendarFeatures(
        hour=h,
        hour_sin=hour_sin,
        hour_cos=hour_cos,
        weekday=wd,
        is_friday=is_friday,
        is_saturday=is_saturday,
        is_shabbat_approach=is_shabbat_approach,
        is_post_shabbat=is_post_shabbat,
        is_holiday=today in holidays,
        is_holiday_eve=today in holiday_eves,
        is_business_hours=_is_business_hours(wd, h),
        week_of_year=local.isocalendar().week,
    )


def parse_hebcal_json(payload: str | bytes) -> tuple[frozenset[date], frozenset[date]]:
    """Parse a HebCal JSON response (v2 format) into (holiday_dates, holiday_eve_dates).

    Returns frozen sets of calendar dates in Asia/Jerusalem local time.
    Only includes items with category 'holiday' (major and Rosh Chodesh excluded
    unless major).
    """
    data: dict = json.loads(payload)
    items = data.get("items", [])
    holiday_dates: set[date] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        category = item.get("category", "")
        if category != "holiday":
            continue
        date_str = item.get("date", "")
        if not date_str:
            continue
        try:
            d = date.fromisoformat(date_str[:10])
        except ValueError:
            continue
        holiday_dates.add(d)

    # Eve dates = day before each holiday (Friday-like demand pattern)
    from datetime import timedelta

    eves: set[date] = {d - timedelta(days=1) for d in holiday_dates}
    return frozenset(holiday_dates), frozenset(eves)


def hebcal_url(year: int) -> str:
    """Return the HebCal API URL for major Israeli holidays in a given year."""
    return (
        f"https://www.hebcal.com/hebcal?v=1&cfg=json&year={year}"
        f"&maj=on&min=off&mod=on&i=on&geo=none"
    )


def features_to_dict(cf: CalendarFeatures) -> dict[str, float]:
    """Convert CalendarFeatures to a flat float dict for scikit-learn."""
    return {
        "hour": float(cf.hour),
        "hour_sin": cf.hour_sin,
        "hour_cos": cf.hour_cos,
        "weekday": float(cf.weekday),
        "is_friday": float(cf.is_friday),
        "is_saturday": float(cf.is_saturday),
        "is_shabbat_approach": float(cf.is_shabbat_approach),
        "is_post_shabbat": float(cf.is_post_shabbat),
        "is_holiday": float(cf.is_holiday),
        "is_holiday_eve": float(cf.is_holiday_eve),
        "is_business_hours": float(cf.is_business_hours),
    }
