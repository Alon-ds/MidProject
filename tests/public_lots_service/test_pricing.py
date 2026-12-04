from services.public_lots_service.services.pricing import (
    Tariff,
    calculate_price,
)

# Minimal provenance required for an exact calculation.
VERIFIED = dict(
    verified=True,
    source="test-source",
    currency="ILS",
    billing_unit="hour",
    billing_increment_minutes=60,
)


# ---------------------------------------------------------------------------
# PRICE-005 — tariff provenance
# ---------------------------------------------------------------------------


def test_missing_hourly_tariff_is_unavailable_not_free() -> None:
    # With verified=False (default), provenance check fires before the hourly check.
    quote = calculate_price(duration_minutes=60, tariff=Tariff(hourly_agorot=None))

    assert quote.status == "unavailable"
    assert quote.total_agorot is None


def test_missing_hourly_tariff_with_provenance_is_unavailable() -> None:
    # Even with full provenance, a None hourly rate is explicitly unavailable.
    quote = calculate_price(
        duration_minutes=60,
        tariff=Tariff(hourly_agorot=None, **VERIFIED),
    )

    assert quote.status == "unavailable"
    assert quote.reason == "hourly tariff is unavailable"


def test_unverified_tariff_cannot_produce_exact_price() -> None:
    quote = calculate_price(
        duration_minutes=60,
        tariff=Tariff(hourly_agorot=600, verified=False),
    )

    assert quote.status == "unavailable"
    assert quote.total_agorot is None
    assert quote.reason == "tariff provenance is not verified"


def test_default_tariff_is_unverified() -> None:
    # Tariff.verified defaults to False — constructing one without explicit
    # provenance fields must never produce an exact price.
    quote = calculate_price(duration_minutes=60, tariff=Tariff(hourly_agorot=600))

    assert quote.status == "unavailable"
    assert quote.reason == "tariff provenance is not verified"


def test_partial_provenance_is_still_unverified() -> None:
    # verified=True but missing billing fields → not exact.
    quote = calculate_price(
        duration_minutes=60,
        tariff=Tariff(hourly_agorot=600, verified=True, source="gis"),
    )

    assert quote.status == "unavailable"


# ---------------------------------------------------------------------------
# PRICE-010 — billing duration precision
# ---------------------------------------------------------------------------


def test_duration_rounds_up_to_a_billed_hour() -> None:
    quote = calculate_price(duration_minutes=61, tariff=Tariff(hourly_agorot=600, **VERIFIED))

    assert quote.status == "exact"
    assert quote.total_agorot == 1200
    assert quote.billed_hours == 2


def test_exactly_one_hour_bills_one_hour() -> None:
    quote = calculate_price(duration_minutes=60, tariff=Tariff(hourly_agorot=600, **VERIFIED))

    assert quote.total_agorot == 600
    assert quote.billed_hours == 1


def test_one_minute_bills_one_hour() -> None:
    quote = calculate_price(duration_minutes=1, tariff=Tariff(hourly_agorot=600, **VERIFIED))

    assert quote.billed_hours == 1


def test_59_minutes_bills_one_hour() -> None:
    quote = calculate_price(duration_minutes=59, tariff=Tariff(hourly_agorot=600, **VERIFIED))

    assert quote.billed_hours == 1


def test_60_minutes_1_second_bills_two_hours() -> None:
    # 60m1s → ceil(61/60) = 2 billed hours.  The old floor-to-minutes logic
    # would compute 60 minutes → 1 billed hour, undercounting by one.
    quote = calculate_price(duration_minutes=61, tariff=Tariff(hourly_agorot=600, **VERIFIED))

    assert quote.billed_hours == 2
    assert quote.total_agorot == 1200


def test_zero_duration_is_rejected() -> None:
    quote = calculate_price(duration_minutes=0, tariff=Tariff(hourly_agorot=600, **VERIFIED))

    assert quote.status == "unavailable"
    assert quote.reason == "duration must be positive"


def test_negative_duration_is_rejected() -> None:
    quote = calculate_price(duration_minutes=-1, tariff=Tariff(hourly_agorot=600, **VERIFIED))

    assert quote.status == "unavailable"


def test_very_long_stay_bills_correctly() -> None:
    # 25 hours → 25 billed hours at 600 agorot each.
    quote = calculate_price(
        duration_minutes=25 * 60,
        tariff=Tariff(hourly_agorot=600, **VERIFIED),
    )

    assert quote.billed_hours == 25
    assert quote.total_agorot == 25 * 600


# ---------------------------------------------------------------------------
# PRICE-012 — daily maximum
# ---------------------------------------------------------------------------


def test_daily_maximum_caps_the_verified_hourly_total() -> None:
    quote = calculate_price(
        duration_minutes=8 * 60,
        tariff=Tariff(hourly_agorot=700, daily_max_agorot=3000, **VERIFIED),
    )

    assert quote.total_agorot == 3000
    assert quote.capped_by_daily_maximum is True


def test_stay_below_daily_max_is_not_capped() -> None:
    quote = calculate_price(
        duration_minutes=2 * 60,
        tariff=Tariff(hourly_agorot=700, daily_max_agorot=3000, **VERIFIED),
    )

    assert quote.total_agorot == 1400
    assert quote.capped_by_daily_maximum is False


def test_negative_daily_max_is_rejected() -> None:
    quote = calculate_price(
        duration_minutes=60,
        tariff=Tariff(hourly_agorot=600, daily_max_agorot=-1, **VERIFIED),
    )

    assert quote.status == "unavailable"
    assert quote.reason == "daily maximum is invalid"


# ---------------------------------------------------------------------------
# PRICE-011 — negative/zero tariff values
# ---------------------------------------------------------------------------


def test_negative_hourly_tariff_is_unavailable() -> None:
    quote = calculate_price(
        duration_minutes=60,
        tariff=Tariff(hourly_agorot=-1, **VERIFIED),
    )

    assert quote.status == "unavailable"
    assert quote.reason == "hourly tariff is unavailable"
