"""DF-056 through DF-060: Multi-objective ranking engine, preference profiles,
explanations, uncertainty handling, and search scenario simulator.

All tests are deterministic, use synthetic fixtures, and need no DB or network.
"""

from services.shared.models import LotStatus
from services.shared.ranking import (
    PreferenceProfile,
    RankingExplanation,
    SearchConstraints,
    UncertaintyFlag,
    apply_constraints,
    availability,
    explain,
    price_norm,
    rank,
    score,
    uncertainty_flags,
)
from services.shared.schemas.search import RankedOption


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _option(
    lot_id: str = "L1",
    avail: float = 0.8,
    price_n: float = 0.3,
    dist_n: float = 0.4,
    pref: float = 0.5,
    freshness: float = 2.0,
    dist_m: float = 400.0,
) -> RankedOption:
    return RankedOption(
        availability=avail,
        price_norm=price_n,
        distance_norm=dist_n,
        preference_fit=pref,
        freshness_minutes=freshness,
        distance_m=dist_m,
        lot_id=lot_id,
    )


# ---------------------------------------------------------------------------
# DF-056  Core ranking
# ---------------------------------------------------------------------------
class TestCoreRanking:
    def test_score_balanced(self):
        o = _option(avail=0.9, price_n=0.0, dist_n=0.0, pref=1.0)
        s = score(o)
        assert 0.0 < s <= 1.0

    def test_score_zero_availability(self):
        o = _option(avail=0.0)
        s = score(o)
        assert s < score(_option(avail=0.9))

    def test_rank_order(self):
        close_cheap = _option("A", avail=0.9, price_n=0.1, dist_n=0.1, dist_m=100)
        far_expensive = _option("B", avail=0.3, price_n=0.9, dist_n=0.9, dist_m=900)
        result = rank([far_expensive, close_cheap])
        assert result[0].lot_id == "A"

    def test_rank_tiebreak_freshness(self):
        a = _option("A", freshness=1.0)
        b = _option("B", freshness=10.0)
        result = rank([b, a])
        assert result[0].lot_id == "A"

    def test_availability_status_mapping(self):
        assert availability(LotStatus.AVAILABLE, 1.0) > availability(LotStatus.FULL, 1.0)
        assert availability(LotStatus.CLOSED, 1.0) == 0.0

    def test_stale_halves_confidence(self):
        fresh = availability(LotStatus.AVAILABLE, 1.0, is_stale=False)
        stale = availability(LotStatus.AVAILABLE, 1.0, is_stale=True)
        assert stale < fresh
        assert abs(stale - fresh * 0.5) < 0.01

    def test_price_norm_none_is_neutral(self):
        assert price_norm(None, 100.0) == 0.5

    def test_price_norm_max_is_one(self):
        assert price_norm(50.0, 50.0) == 1.0

    def test_price_norm_zero_max(self):
        assert price_norm(0.0, 0.0) == 0.0


# ---------------------------------------------------------------------------
# DF-057  Preference profiles
# ---------------------------------------------------------------------------
class TestPreferenceProfiles:
    def _two_options(self):
        cheap_far = _option("CHEAP", avail=0.5, price_n=0.1, dist_n=0.9, dist_m=900)
        close_expensive = _option("CLOSE", avail=0.5, price_n=0.9, dist_n=0.1, dist_m=100)
        return cheap_far, close_expensive

    def test_cheapest_prefers_low_price(self):
        cheap, close = self._two_options()
        assert score(cheap, PreferenceProfile.CHEAPEST) > score(close, PreferenceProfile.CHEAPEST)

    def test_closest_prefers_short_distance(self):
        cheap, close = self._two_options()
        assert score(close, PreferenceProfile.CLOSEST) > score(cheap, PreferenceProfile.CLOSEST)

    def test_most_available_prefers_high_availability(self):
        high_avail = _option("H", avail=0.9, price_n=0.5, dist_n=0.5)
        low_avail = _option("L", avail=0.1, price_n=0.5, dist_n=0.5)
        assert score(high_avail, PreferenceProfile.MOST_AVAILABLE) > score(
            low_avail, PreferenceProfile.MOST_AVAILABLE
        )

    def test_rank_with_profile(self):
        cheap = _option("CHEAP", avail=0.5, price_n=0.1, dist_n=0.9, dist_m=900)
        close = _option("CLOSE", avail=0.5, price_n=0.9, dist_n=0.1, dist_m=100)
        constraints = SearchConstraints(profile=PreferenceProfile.CHEAPEST)
        result = rank([close, cheap], constraints)
        assert result[0].lot_id == "CHEAP"

    def test_all_profiles_sum_to_one(self):
        from services.shared.ranking import PROFILE_WEIGHTS

        for profile, weights in PROFILE_WEIGHTS.items():
            total = sum(weights)
            assert abs(total - 1.0) < 0.01, f"{profile} weights sum to {total}"


# ---------------------------------------------------------------------------
# DF-058  Explanation engine
# ---------------------------------------------------------------------------
class TestExplanations:
    def test_closer_than_average(self):
        close = _option("CLOSE", dist_m=100)
        far = _option("FAR", dist_m=900)
        result = explain(close, [close, far])
        assert "shorter_walking_distance" in result.reasons

    def test_higher_availability(self):
        high = _option("H", avail=0.9)
        low = _option("L", avail=0.1)
        result = explain(high, [high, low])
        assert "higher_availability" in result.reasons

    def test_cheaper_than_alternatives(self):
        o = _option("CHEAP")
        result = explain(o, [o], tariff=5.0, max_tariff=50.0)
        assert "cheaper_than_alternatives" in result.reasons

    def test_recent_data(self):
        o = _option("FRESH", freshness=1.0)
        result = explain(o, [o])
        assert "recent_availability_data" in result.reasons

    def test_empty_options_no_crash(self):
        o = _option("X")
        result = explain(o, [])
        assert isinstance(result, RankingExplanation)
        assert result.reasons == []

    def test_verified_price(self):
        o = _option("V", avail=0.8)
        result = explain(o, [o], tariff=10.0, max_tariff=50.0)
        assert "verified_price" in result.reasons


# ---------------------------------------------------------------------------
# DF-059  Uncertainty handling
# ---------------------------------------------------------------------------
class TestUncertainty:
    def test_missing_price_flagged(self):
        o = _option()
        flags = uncertainty_flags(o, tariff=None)
        assert UncertaintyFlag.MISSING_PRICE in flags

    def test_known_price_not_flagged(self):
        o = _option()
        flags = uncertainty_flags(o, tariff=10.0)
        assert UncertaintyFlag.MISSING_PRICE not in flags

    def test_stale_occupancy_flagged(self):
        o = _option(freshness=60.0)
        flags = uncertainty_flags(o, tariff=10.0)
        assert UncertaintyFlag.STALE_OCCUPANCY in flags

    def test_fresh_occupancy_not_flagged(self):
        o = _option(freshness=2.0)
        flags = uncertainty_flags(o, tariff=10.0)
        assert UncertaintyFlag.STALE_OCCUPANCY not in flags

    def test_unknown_availability_flagged(self):
        o = _option(avail=0.3)
        flags = uncertainty_flags(o, tariff=10.0)
        assert UncertaintyFlag.UNKNOWN_AVAILABILITY in flags


# ---------------------------------------------------------------------------
# Hard constraints
# ---------------------------------------------------------------------------
class TestConstraints:
    def test_budget_excludes_expensive(self):
        cheap = _option("C", dist_m=100)
        expensive = _option("E", dist_m=200)
        tariffs = {"C": 5.0, "E": 50.0}
        constraints = SearchConstraints(max_budget=10.0)
        result = apply_constraints([cheap, expensive], constraints, tariffs)
        assert len(result) == 1
        assert result[0].lot_id == "C"

    def test_budget_allows_missing_tariff(self):
        no_price = _option("N")
        tariffs: dict[str, float | None] = {"N": None}
        constraints = SearchConstraints(max_budget=10.0)
        result = apply_constraints([no_price], constraints, tariffs)
        assert len(result) == 1

    def test_distance_excludes_far(self):
        close = _option("C", dist_m=100)
        far = _option("F", dist_m=5000)
        constraints = SearchConstraints(max_distance_m=1000)
        result = apply_constraints([close, far], constraints)
        assert len(result) == 1
        assert result[0].lot_id == "C"

    def test_no_constraints_keeps_all(self):
        options = [_option("A"), _option("B")]
        result = apply_constraints(options, SearchConstraints())
        assert len(result) == 2


# ---------------------------------------------------------------------------
# DF-060  Search scenario simulator
# ---------------------------------------------------------------------------
class TestSearchScenarios:
    """Deterministic offline scenarios testing ranking behavior."""

    def _make_scenario(self, lots: list[dict]) -> list[RankedOption]:
        return [
            _option(
                lot_id=lot["id"],
                avail=lot.get("avail", 0.5),
                price_n=lot.get("price_n", 0.3),
                dist_n=lot.get("dist_n", 0.4),
                freshness=lot.get("freshness", 5.0),
                dist_m=lot.get("dist_m", 400.0),
            )
            for lot in lots
        ]

    def test_morning_commute(self):
        """High demand: limited availability, premium on closeness."""
        options = self._make_scenario(
            [
                {"id": "CLOSE", "avail": 0.3, "dist_n": 0.1, "dist_m": 100, "price_n": 0.5},
                {"id": "FAR", "avail": 0.3, "dist_n": 0.8, "dist_m": 800, "price_n": 0.2},
            ]
        )
        result = rank(options, SearchConstraints(profile=PreferenceProfile.FASTEST))
        assert result[0].lot_id == "CLOSE"

    def test_evening_commute(self):
        """Moderate availability, balanced preferences."""
        options = self._make_scenario(
            [
                {"id": "A", "avail": 0.7, "dist_n": 0.3, "price_n": 0.4, "dist_m": 300},
                {"id": "B", "avail": 0.6, "dist_n": 0.5, "price_n": 0.2, "dist_m": 500},
            ]
        )
        result = rank(options)
        assert result[0].lot_id == "A"

    def test_full_parking(self):
        """All lots full: ranking still works, full lots scored low."""
        options = self._make_scenario(
            [
                {"id": "X", "avail": 0.05, "dist_n": 0.1, "dist_m": 100, "price_n": 0.3},
                {"id": "Y", "avail": 0.05, "dist_n": 0.9, "dist_m": 900, "price_n": 0.1},
            ]
        )
        result = rank(options)
        assert len(result) == 2

    def test_no_available_parking(self):
        """Zero candidates: empty result."""
        result = rank([])
        assert result == []

    def test_very_low_budget(self):
        """Budget constraint filters aggressively."""
        options = self._make_scenario(
            [
                {"id": "FREE", "price_n": 0.0, "dist_m": 100},
                {"id": "CHEAP", "price_n": 0.2, "dist_m": 200},
                {"id": "EXPENSIVE", "price_n": 0.9, "dist_m": 50},
            ]
        )
        tariffs = {"FREE": 0.0, "CHEAP": 3.0, "EXPENSIVE": 30.0}
        constraints = SearchConstraints(max_budget=5.0)
        result = apply_constraints(options, constraints, tariffs)
        ids = {o.lot_id for o in result}
        assert "EXPENSIVE" not in ids
        assert "FREE" in ids
        assert "CHEAP" in ids

    def test_missing_provider_data(self):
        """Stale data flagged, lot still ranked but with uncertainty."""
        stale = _option("STALE", freshness=120.0, avail=0.3)
        fresh = _option("FRESH", freshness=2.0, avail=0.7)
        result = rank([stale, fresh])
        assert result[0].lot_id == "FRESH"
        flags = uncertainty_flags(stale, tariff=None)
        assert UncertaintyFlag.STALE_OCCUPANCY in flags
        assert UncertaintyFlag.MISSING_PRICE in flags

    def test_weekend_scenario(self):
        """Relaxed demand: more availability, price matters more."""
        options = self._make_scenario(
            [
                {"id": "CHEAP", "avail": 0.9, "price_n": 0.1, "dist_n": 0.5, "dist_m": 500},
                {"id": "PRICEY", "avail": 0.9, "price_n": 0.8, "dist_n": 0.3, "dist_m": 300},
            ]
        )
        result = rank(options, SearchConstraints(profile=PreferenceProfile.CHEAPEST))
        assert result[0].lot_id == "CHEAP"

    def test_friday_afternoon(self):
        """Limited time: fastest profile prefers closest."""
        options = self._make_scenario(
            [
                {"id": "NEAR", "avail": 0.6, "dist_n": 0.1, "dist_m": 100, "price_n": 0.7},
                {"id": "FAR", "avail": 0.8, "dist_n": 0.8, "dist_m": 800, "price_n": 0.2},
            ]
        )
        result = rank(options, SearchConstraints(profile=PreferenceProfile.FASTEST))
        assert result[0].lot_id == "NEAR"

    def test_limited_parking(self):
        """Few spots left: availability confidence matters most."""
        options = self._make_scenario(
            [
                {"id": "LIKELY", "avail": 0.8, "freshness": 1.0, "dist_m": 500, "dist_n": 0.5},
                {"id": "MAYBE", "avail": 0.3, "freshness": 30.0, "dist_m": 200, "dist_n": 0.2},
            ]
        )
        result = rank(options, SearchConstraints(profile=PreferenceProfile.MOST_AVAILABLE))
        assert result[0].lot_id == "LIKELY"

    def test_mixed_public_and_private(self):
        """Both types rank on the same scale."""
        pub = _option("PUB", avail=0.7, dist_m=300, dist_n=0.3)
        priv = RankedOption(
            availability=0.9,
            price_norm=0.4,
            distance_norm=0.5,
            preference_fit=0.5,
            freshness_minutes=0.0,
            distance_m=500,
            lot_id="PRIV",
            kind="private_listing",
        )
        result = rank([pub, priv])
        assert len(result) == 2

    def test_single_candidate(self):
        result = rank([_option("ONLY")])
        assert len(result) == 1
        assert result[0].lot_id == "ONLY"
