"""DF-066: Forecast uncertainty and abstention.

Defines conditions under which the system should refuse to issue a prediction.
Abstention reasons are explicit — never converted to invented confidence percentages.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime, timedelta


class AbstentionReason(str, enum.Enum):
    INSUFFICIENT_HISTORY = "insufficient_history"
    STALE_OBSERVATION = "stale_observation"
    MISSING_FEATURES = "missing_features"
    PROVIDER_OUTAGE = "provider_outage"
    UNKNOWN_LOT_STATUS = "unknown_lot_status"
    UNVALIDATED_EVENT_EFFECT = "unvalidated_event_effect"
    OUT_OF_DISTRIBUTION = "out_of_distribution"
    MODEL_NOT_APPROVED = "model_not_approved"


@dataclass(frozen=True)
class AbstentionResult:
    should_abstain: bool
    reasons: list[AbstentionReason]

    @property
    def reason_codes(self) -> list[str]:
        return [r.value for r in self.reasons]


MIN_HISTORY_DAYS = 14
MAX_STALENESS = timedelta(hours=2)
MIN_REQUIRED_FEATURES = 3


def check_abstention(
    history_days: int | None,
    last_observation_at: datetime | None,
    target_time: datetime,
    available_feature_count: int,
    provider_healthy: bool = True,
    lot_status_known: bool = True,
    model_approved: bool = True,
) -> AbstentionResult:
    """Evaluate whether a prediction should be withheld."""
    reasons: list[AbstentionReason] = []

    if history_days is not None and history_days < MIN_HISTORY_DAYS:
        reasons.append(AbstentionReason.INSUFFICIENT_HISTORY)

    if last_observation_at is not None:
        staleness = target_time - last_observation_at
        if staleness > MAX_STALENESS:
            reasons.append(AbstentionReason.STALE_OBSERVATION)

    if available_feature_count < MIN_REQUIRED_FEATURES:
        reasons.append(AbstentionReason.MISSING_FEATURES)

    if not provider_healthy:
        reasons.append(AbstentionReason.PROVIDER_OUTAGE)

    if not lot_status_known:
        reasons.append(AbstentionReason.UNKNOWN_LOT_STATUS)

    if not model_approved:
        reasons.append(AbstentionReason.MODEL_NOT_APPROVED)

    return AbstentionResult(should_abstain=len(reasons) > 0, reasons=reasons)
