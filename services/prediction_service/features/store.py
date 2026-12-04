"""DF-062: Lightweight point-in-time feature store.

Ensures reproducibility, timestamp correctness, and prevents future data
leakage. Pure Python — no DB dependency.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass(frozen=True)
class FeatureValue:
    name: str
    value: float | int | bool | str | None
    observed_at: datetime
    source_version: str = ""


@dataclass(frozen=True)
class FeatureRow:
    """A set of feature values for one lot at one point in time."""

    lot_id: str
    target_time: datetime
    features: dict[str, FeatureValue]
    dataset_version: str = ""

    def get(self, name: str) -> FeatureValue | None:
        return self.features.get(name)

    def value(self, name: str) -> float | int | bool | str | None:
        fv = self.features.get(name)
        return fv.value if fv is not None else None


@dataclass
class FeatureStore:
    """In-memory feature store with point-in-time correctness.

    Features are stored per (lot_id, observed_at). Retrieval at a target time
    returns only features observed strictly before that time, preventing future
    data from leaking into training or inference.
    """

    _rows: list[FeatureValue] = field(default_factory=list)
    _by_lot: dict[str, list[FeatureValue]] = field(default_factory=dict)
    version: str = ""

    def add(self, lot_id: str, fv: FeatureValue) -> None:
        self._rows.append(fv)
        self._by_lot.setdefault(lot_id, []).append(fv)

    def add_batch(self, lot_id: str, features: list[FeatureValue]) -> None:
        for fv in features:
            self.add(lot_id, fv)

    def get_features_at(
        self,
        lot_id: str,
        target_time: datetime,
        feature_names: list[str] | None = None,
    ) -> FeatureRow:
        """Return the latest observed value for each feature strictly before target_time."""
        candidates = self._by_lot.get(lot_id, [])
        latest: dict[str, FeatureValue] = {}
        for fv in candidates:
            if fv.observed_at >= target_time:
                continue
            if feature_names is not None and fv.name not in feature_names:
                continue
            existing = latest.get(fv.name)
            if existing is None or fv.observed_at > existing.observed_at:
                latest[fv.name] = fv
        return FeatureRow(
            lot_id=lot_id,
            target_time=target_time,
            features=latest,
            dataset_version=self.version,
        )

    def build_dataset(
        self,
        lot_ids: list[str],
        target_times: list[datetime],
        feature_names: list[str] | None = None,
    ) -> list[FeatureRow]:
        """Build a reproducible training dataset from stored features."""
        return [
            self.get_features_at(lot_id, t, feature_names)
            for lot_id in lot_ids
            for t in target_times
        ]

    def dataset_hash(self) -> str:
        """Deterministic hash of all stored feature values for provenance."""
        import hashlib

        h = hashlib.sha256()
        for fv in sorted(self._rows, key=lambda x: (x.name, x.observed_at.isoformat())):
            h.update(f"{fv.name}|{fv.value}|{fv.observed_at.isoformat()}".encode())
        return h.hexdigest()[:16]

    @property
    def size(self) -> int:
        return len(self._rows)


def utcnow() -> datetime:
    return datetime.now(UTC)
