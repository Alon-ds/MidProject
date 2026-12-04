"""DF-068: Lightweight model registry.

Records model provenance, metrics, and approval status.
Prevents synthetic or unapproved models from production activation.
"""

from __future__ import annotations

import enum
import hashlib
from dataclasses import dataclass, field
from datetime import datetime


class ApprovalStatus(str, enum.Enum):
    DRAFT = "draft"
    RESEARCH = "research"
    VALIDATED = "validated"
    APPROVED = "approved"
    REJECTED = "rejected"
    RETIRED = "retired"


PRODUCTION_ELIGIBLE = frozenset({ApprovalStatus.APPROVED})


@dataclass(frozen=True)
class ModelMetrics:
    brier_score: float | None = None
    ece: float | None = None
    log_loss: float | None = None
    accuracy: float | None = None
    holdout_brier: float | None = None


@dataclass(frozen=True)
class ModelRecord:
    model_id: str
    version: str
    dataset_hash: str
    feature_schema: tuple[str, ...]
    training_period_start: datetime
    training_period_end: datetime
    validation_period_start: datetime
    validation_period_end: datetime
    calibration_period_start: datetime | None = None
    calibration_period_end: datetime | None = None
    holdout_period_start: datetime | None = None
    holdout_period_end: datetime | None = None
    hyperparameters: dict[str, str | float | int] = field(default_factory=dict)
    metrics: ModelMetrics = field(default_factory=ModelMetrics)
    artifact_checksum: str = ""
    research_provenance: str = ""
    approval_status: ApprovalStatus = ApprovalStatus.DRAFT
    is_synthetic_data: bool = False
    registered_at: datetime | None = None

    @property
    def production_eligible(self) -> bool:
        if self.is_synthetic_data:
            return False
        return self.approval_status in PRODUCTION_ELIGIBLE


@dataclass
class ModelRegistry:
    _models: dict[str, ModelRecord] = field(default_factory=dict)

    def register(self, record: ModelRecord) -> None:
        if record.is_synthetic_data and record.approval_status == ApprovalStatus.APPROVED:
            raise ValueError("Synthetic-data models cannot be approved for production")
        self._models[record.model_id] = record

    def get(self, model_id: str) -> ModelRecord | None:
        return self._models.get(model_id)

    def list_models(self, status: ApprovalStatus | None = None) -> list[ModelRecord]:
        models = list(self._models.values())
        if status is not None:
            models = [m for m in models if m.approval_status == status]
        return models

    def production_models(self) -> list[ModelRecord]:
        return [m for m in self._models.values() if m.production_eligible]

    def approve(self, model_id: str) -> ModelRecord:
        record = self._models.get(model_id)
        if record is None:
            raise KeyError(f"Model {model_id} not found")
        if record.is_synthetic_data:
            raise ValueError("Synthetic-data models cannot be approved for production")
        if record.approval_status not in (ApprovalStatus.VALIDATED, ApprovalStatus.RESEARCH):
            raise ValueError(
                f"Model must be validated or in research to approve, got {record.approval_status}"
            )
        from dataclasses import replace

        updated = replace(record, approval_status=ApprovalStatus.APPROVED)
        self._models[model_id] = updated
        return updated

    def reject(self, model_id: str) -> ModelRecord:
        record = self._models.get(model_id)
        if record is None:
            raise KeyError(f"Model {model_id} not found")
        from dataclasses import replace

        updated = replace(record, approval_status=ApprovalStatus.REJECTED)
        self._models[model_id] = updated
        return updated

    def registry_hash(self) -> str:
        h = hashlib.sha256()
        for mid in sorted(self._models):
            m = self._models[mid]
            h.update(f"{m.model_id}|{m.version}|{m.dataset_hash}|{m.approval_status}".encode())
        return h.hexdigest()[:16]
