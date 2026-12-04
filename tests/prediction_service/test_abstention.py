"""Tests for DF-066: Forecast abstention."""

from datetime import UTC, datetime

from services.prediction_service.abstention import (
    AbstentionReason,
    check_abstention,
)


def _now() -> datetime:
    return datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


class TestAbstention:
    def test_no_abstention_when_healthy(self):
        result = check_abstention(
            history_days=30,
            last_observation_at=datetime(2026, 12, 1, 11, 50, tzinfo=UTC),
            target_time=_now(),
            available_feature_count=5,
        )
        assert not result.should_abstain

    def test_insufficient_history(self):
        result = check_abstention(
            history_days=3,
            last_observation_at=datetime(2026, 12, 1, 11, 50, tzinfo=UTC),
            target_time=_now(),
            available_feature_count=5,
        )
        assert result.should_abstain
        assert AbstentionReason.INSUFFICIENT_HISTORY in result.reasons

    def test_stale_observation(self):
        result = check_abstention(
            history_days=30,
            last_observation_at=datetime(2026, 12, 1, 8, 0, tzinfo=UTC),
            target_time=_now(),
            available_feature_count=5,
        )
        assert result.should_abstain
        assert AbstentionReason.STALE_OBSERVATION in result.reasons

    def test_missing_features(self):
        result = check_abstention(
            history_days=30,
            last_observation_at=datetime(2026, 12, 1, 11, 50, tzinfo=UTC),
            target_time=_now(),
            available_feature_count=1,
        )
        assert result.should_abstain
        assert AbstentionReason.MISSING_FEATURES in result.reasons

    def test_provider_outage(self):
        result = check_abstention(
            history_days=30,
            last_observation_at=datetime(2026, 12, 1, 11, 50, tzinfo=UTC),
            target_time=_now(),
            available_feature_count=5,
            provider_healthy=False,
        )
        assert result.should_abstain
        assert AbstentionReason.PROVIDER_OUTAGE in result.reasons

    def test_model_not_approved(self):
        result = check_abstention(
            history_days=30,
            last_observation_at=datetime(2026, 12, 1, 11, 50, tzinfo=UTC),
            target_time=_now(),
            available_feature_count=5,
            model_approved=False,
        )
        assert result.should_abstain
        assert AbstentionReason.MODEL_NOT_APPROVED in result.reasons

    def test_multiple_reasons(self):
        result = check_abstention(
            history_days=3,
            last_observation_at=datetime(2026, 12, 1, 8, 0, tzinfo=UTC),
            target_time=_now(),
            available_feature_count=1,
            provider_healthy=False,
        )
        assert len(result.reasons) >= 3

    def test_reason_codes(self):
        result = check_abstention(
            history_days=3,
            last_observation_at=datetime(2026, 12, 1, 11, 50, tzinfo=UTC),
            target_time=_now(),
            available_feature_count=5,
        )
        assert "insufficient_history" in result.reason_codes
