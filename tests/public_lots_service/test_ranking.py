import pytest

from services.public_lots_service.services.ranking import (
    STALE_CONFIDENCE_FACTOR,
    STATUS_AVAILABILITY,
    availability,
    price_norm,
    rank,
    score,
)
from services.shared.models import LotStatus
from services.shared.schemas.search import RankedOption


def test_ranking_formula():
    opt = RankedOption(availability=0.9, price_norm=0.3, distance_norm=0.2, preference_fit=0.5)
    assert score(opt) == pytest.approx(0.35 * 0.9 + 0.25 * 0.7 + 0.25 * 0.8 + 0.15 * 0.5, abs=0.001)


def _opt(lot_id: str, fresh: float, dist: float = 500) -> RankedOption:
    return RankedOption(
        availability=0.5,
        price_norm=0.5,
        distance_norm=0.5,
        preference_fit=0.5,
        freshness_minutes=fresh,
        distance_m=dist,
        lot_id=lot_id,
    )


def test_ranking_tiebreak_by_freshness():
    ranked = rank([_opt("bbb", 5), _opt("aaa", 2)][::-1])
    assert [o.lot_id for o in ranked] == ["aaa", "bbb"]


def test_ranking_tiebreak_by_distance_then_lot_id():
    ranked = rank([_opt("c", 1, 600), _opt("b", 1, 400), _opt("a", 1, 400)])
    assert [o.lot_id for o in ranked] == ["a", "b", "c"]


def test_score_beats_tiebreaks():
    good = _opt("z", 30).model_copy(update={"availability": 0.9})
    assert rank([_opt("a", 1), good])[0].lot_id == "z"


def test_availability_weights_and_confidence():
    assert STATUS_AVAILABILITY[LotStatus.AVAILABLE] == 0.9
    assert STATUS_AVAILABILITY[LotStatus.LIMITED] == 0.5
    assert STATUS_AVAILABILITY[LotStatus.FULL] == 0.05
    assert STATUS_AVAILABILITY[LotStatus.CLOSED] == 0.0
    assert STATUS_AVAILABILITY[LotStatus.UNKNOWN] == 0.3
    assert availability(LotStatus.AVAILABLE, 0.5) == pytest.approx(0.45)
    assert availability(LotStatus.UNKNOWN, 0.0) == 0.0


def test_private_listing_kind_defaults_to_public_lot():
    assert _opt("x", 1).kind == "public_lot"
    assert (
        RankedOption(
            availability=1, price_norm=0, distance_norm=0, preference_fit=0, kind="private_listing"
        ).kind
        == "private_listing"
    )


def test_stale_availability_is_decayed():
    fresh = availability(LotStatus.AVAILABLE, 1.0)
    stale = availability(LotStatus.AVAILABLE, 1.0, is_stale=True)
    assert stale == pytest.approx(fresh * STALE_CONFIDENCE_FACTOR)
    assert stale < fresh


def test_price_norm_neutral_for_missing_tariff_and_excluded_from_max():
    assert price_norm(None, 40.0) == 0.5
    assert price_norm(20.0, 40.0) == 0.5
    assert price_norm(40.0, 40.0) == 1.0
    assert price_norm(None, 0.0) == 0.5
    assert price_norm(0.0, 0.0) == 0.0
