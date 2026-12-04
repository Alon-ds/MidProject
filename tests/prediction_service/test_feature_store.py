"""Tests for DF-062: Point-in-time feature store."""

from datetime import UTC, datetime

from services.prediction_service.features.store import FeatureStore, FeatureValue


def _ts(hour: int) -> datetime:
    return datetime(2026, 11, 1, hour, 0, tzinfo=UTC)


class TestFeatureStore:
    def test_add_and_retrieve(self):
        store = FeatureStore()
        store.add("lot1", FeatureValue("occ", 75.0, _ts(10)))
        row = store.get_features_at("lot1", _ts(11))
        assert row.value("occ") == 75.0

    def test_point_in_time_correctness(self):
        store = FeatureStore()
        store.add("lot1", FeatureValue("occ", 50.0, _ts(8)))
        store.add("lot1", FeatureValue("occ", 90.0, _ts(12)))
        row = store.get_features_at("lot1", _ts(10))
        assert row.value("occ") == 50.0

    def test_future_data_excluded(self):
        store = FeatureStore()
        store.add("lot1", FeatureValue("occ", 90.0, _ts(15)))
        row = store.get_features_at("lot1", _ts(10))
        assert row.value("occ") is None

    def test_latest_before_target(self):
        store = FeatureStore()
        store.add("lot1", FeatureValue("occ", 50.0, _ts(8)))
        store.add("lot1", FeatureValue("occ", 70.0, _ts(9)))
        row = store.get_features_at("lot1", _ts(10))
        assert row.value("occ") == 70.0

    def test_multiple_features(self):
        store = FeatureStore()
        store.add("lot1", FeatureValue("occ", 75.0, _ts(10)))
        store.add("lot1", FeatureValue("cap", 200, _ts(10)))
        row = store.get_features_at("lot1", _ts(11))
        assert row.value("occ") == 75.0
        assert row.value("cap") == 200

    def test_filter_feature_names(self):
        store = FeatureStore()
        store.add("lot1", FeatureValue("occ", 75.0, _ts(10)))
        store.add("lot1", FeatureValue("cap", 200, _ts(10)))
        row = store.get_features_at("lot1", _ts(11), feature_names=["occ"])
        assert row.value("occ") == 75.0
        assert row.value("cap") is None

    def test_cross_lot_isolation(self):
        store = FeatureStore()
        store.add("lot1", FeatureValue("occ", 75.0, _ts(10)))
        store.add("lot2", FeatureValue("occ", 30.0, _ts(10)))
        row = store.get_features_at("lot1", _ts(11))
        assert row.value("occ") == 75.0

    def test_build_dataset(self):
        store = FeatureStore()
        store.add("lot1", FeatureValue("occ", 50.0, _ts(8)))
        store.add("lot1", FeatureValue("occ", 70.0, _ts(10)))
        rows = store.build_dataset(["lot1"], [_ts(9), _ts(11)])
        assert len(rows) == 2
        assert rows[0].value("occ") == 50.0
        assert rows[1].value("occ") == 70.0

    def test_dataset_hash_deterministic(self):
        store = FeatureStore()
        store.add("lot1", FeatureValue("occ", 50.0, _ts(8)))
        h1 = store.dataset_hash()
        h2 = store.dataset_hash()
        assert h1 == h2

    def test_dataset_hash_changes_with_data(self):
        store = FeatureStore()
        store.add("lot1", FeatureValue("occ", 50.0, _ts(8)))
        h1 = store.dataset_hash()
        store.add("lot1", FeatureValue("occ", 60.0, _ts(9)))
        h2 = store.dataset_hash()
        assert h1 != h2

    def test_empty_store(self):
        store = FeatureStore()
        row = store.get_features_at("lot1", _ts(10))
        assert row.features == {}
        assert store.size == 0
