from services.public_lots_service.services.pricing import (
    Tariff,
    calculate_price,
)

VERIFIED = dict(
    verified=True,
    source="test-source",
    currency="ILS",
    billing_unit="hour",
    billing_increment_minutes=60,
)


def test_missing_hourly_tariff_is_unavailable_not_free() -> None:
    quote = calculate_price(duration_minutes=60, tariff=Tariff(hourly_agorot=None))

    assert quote.status == "unavailable"
    assert quote.total_agorot is None
    assert quote.reason == "hourly tariff is unavailable"


def test_duration_rounds_up_to_a_billed_hour() -> None:
    quote = calculate_price(duration_minutes=61, tariff=Tariff(hourly_agorot=600, **VERIFIED))

    assert quote.status == "exact"
    assert quote.total_agorot == 1200
    assert quote.billed_hours == 2


def test_daily_maximum_caps_the_verified_hourly_total() -> None:
    quote = calculate_price(
        duration_minutes=8 * 60,
        tariff=Tariff(hourly_agorot=700, daily_max_agorot=3000, **VERIFIED),
    )

    assert quote.total_agorot == 3000
    assert quote.capped_by_daily_maximum is True


def test_unverified_tariff_cannot_produce_exact_price() -> None:
    quote = calculate_price(
        duration_minutes=60,
        tariff=Tariff(hourly_agorot=600, verified=False),
    )

    assert quote.status == "unavailable"
    assert quote.total_agorot is None
    assert quote.reason == "tariff provenance is not verified"


def test_non_positive_duration_is_rejected() -> None:
    quote = calculate_price(duration_minutes=0, tariff=Tariff(hourly_agorot=600))

    assert quote.status == "unavailable"
    assert quote.reason == "duration must be positive"
