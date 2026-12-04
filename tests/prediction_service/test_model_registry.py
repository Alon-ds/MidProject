"""Tests for DF-068: Model registry."""

from datetime import UTC, datetime

import pytest

from services.prediction_service.registry import (
    ApprovalStatus,
    ModelMetrics,
    ModelRecord,
    ModelRegistry,
)


def _record(
    model_id: str = "m1",
    status: ApprovalStatus = ApprovalStatus.DRAFT,
    is_synthetic: bool = False,
) -> ModelRecord:
    return ModelRecord(
        model_id=model_id,
        version="0.1.0",
        dataset_hash="abc123",
        feature_schema=("hour_of_day", "day_of_week"),
        training_period_start=datetime(2026, 1, 1, tzinfo=UTC),
        training_period_end=datetime(2026, 6, 1, tzinfo=UTC),
        validation_period_start=datetime(2026, 6, 1, tzinfo=UTC),
        validation_period_end=datetime(2026, 9, 1, tzinfo=UTC),
        metrics=ModelMetrics(brier_score=0.15),
        approval_status=status,
        is_synthetic_data=is_synthetic,
    )


class TestModelRegistry:
    def test_register_and_get(self):
        reg = ModelRegistry()
        reg.register(_record("m1"))
        assert reg.get("m1") is not None

    def test_get_nonexistent(self):
        reg = ModelRegistry()
        assert reg.get("missing") is None

    def test_list_models(self):
        reg = ModelRegistry()
        reg.register(_record("m1"))
        reg.register(_record("m2"))
        assert len(reg.list_models()) == 2

    def test_list_by_status(self):
        reg = ModelRegistry()
        reg.register(_record("m1", ApprovalStatus.DRAFT))
        reg.register(_record("m2", ApprovalStatus.VALIDATED))
        drafts = reg.list_models(status=ApprovalStatus.DRAFT)
        assert len(drafts) == 1

    def test_production_eligible(self):
        reg = ModelRegistry()
        reg.register(_record("m1", ApprovalStatus.APPROVED))
        reg.register(_record("m2", ApprovalStatus.DRAFT))
        prod = reg.production_models()
        assert len(prod) == 1
        assert prod[0].model_id == "m1"

    def test_synthetic_cannot_be_approved_on_register(self):
        reg = ModelRegistry()
        with pytest.raises(ValueError, match="Synthetic"):
            reg.register(_record("m1", ApprovalStatus.APPROVED, is_synthetic=True))

    def test_synthetic_not_production_eligible(self):
        reg = ModelRegistry()
        reg.register(_record("m1", ApprovalStatus.DRAFT, is_synthetic=True))
        m = reg.get("m1")
        assert m is not None
        assert not m.production_eligible

    def test_approve_validated(self):
        reg = ModelRegistry()
        reg.register(_record("m1", ApprovalStatus.VALIDATED))
        updated = reg.approve("m1")
        assert updated.approval_status == ApprovalStatus.APPROVED

    def test_approve_synthetic_raises(self):
        reg = ModelRegistry()
        reg.register(_record("m1", ApprovalStatus.VALIDATED, is_synthetic=True))
        with pytest.raises(ValueError, match="Synthetic"):
            reg.approve("m1")

    def test_reject(self):
        reg = ModelRegistry()
        reg.register(_record("m1", ApprovalStatus.VALIDATED))
        updated = reg.reject("m1")
        assert updated.approval_status == ApprovalStatus.REJECTED

    def test_approve_draft_raises(self):
        reg = ModelRegistry()
        reg.register(_record("m1", ApprovalStatus.DRAFT))
        with pytest.raises(ValueError, match="validated"):
            reg.approve("m1")

    def test_registry_hash_deterministic(self):
        reg = ModelRegistry()
        reg.register(_record("m1"))
        h1 = reg.registry_hash()
        h2 = reg.registry_hash()
        assert h1 == h2
