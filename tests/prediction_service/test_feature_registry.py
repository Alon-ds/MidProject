"""Tests for DF-061: Feature registry."""

from services.prediction_service.features.registry import (
    FEATURE_REGISTRY,
    DataType,
    FeatureDefinition,
    MissingPolicy,
    ResearchStatus,
    get_feature,
    list_features,
    register,
)


class TestFeatureRegistry:
    def test_registry_not_empty(self):
        assert len(FEATURE_REGISTRY) >= 10

    def test_all_features_have_required_fields(self):
        for name, f in FEATURE_REGISTRY.items():
            assert f.name == name
            assert f.description
            assert f.source
            assert isinstance(f.data_type, DataType)
            assert f.unit
            assert isinstance(f.missing_value_policy, MissingPolicy)
            assert isinstance(f.research_status, ResearchStatus)

    def test_baseline_temporal_features_available(self):
        for name in ("hour_of_day", "day_of_week", "is_friday_or_saturday"):
            f = get_feature(name)
            assert f is not None
            assert f.research_status == ResearchStatus.AVAILABLE

    def test_occupancy_features_available(self):
        f = get_feature("current_occupancy_pct")
        assert f is not None
        assert f.research_status == ResearchStatus.AVAILABLE
        assert "leakage" in f.leakage_risk.lower() or "before" in f.leakage_risk.lower()

    def test_external_features_not_feasible(self):
        for name in ("event_proximity", "road_closure_proximity", "traffic_congestion"):
            f = get_feature(name)
            assert f is not None
            assert f.research_status == ResearchStatus.NOT_FEASIBLE

    def test_list_by_status(self):
        available = list_features(status=ResearchStatus.AVAILABLE)
        assert len(available) >= 4
        assert all(f.research_status == ResearchStatus.AVAILABLE for f in available)

    def test_list_by_tag(self):
        temporal = list_features(tag="temporal")
        assert len(temporal) >= 3
        assert all("temporal" in f.tags for f in temporal)

    def test_get_nonexistent(self):
        assert get_feature("nonexistent_feature") is None

    def test_register_new(self):
        f = FeatureDefinition(
            name="_test_feature_temp",
            description="Test",
            source="test",
            data_type=DataType.FLOAT,
            unit="test",
            update_cadence=None,
            missing_value_policy=MissingPolicy.DROP,
            leakage_risk="none",
            expected_operational_cost="none",
            research_status=ResearchStatus.EXPERIMENTAL,
        )
        register(f)
        assert get_feature("_test_feature_temp") is f
        del FEATURE_REGISTRY["_test_feature_temp"]
