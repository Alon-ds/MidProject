"""Tests for DF-067: Drift detection."""

from services.prediction_service.drift import (
    compute_stats,
    mean_shift_test,
    missing_rate_drift,
    run_drift_checks,
    variance_ratio_test,
)


class TestComputeStats:
    def test_basic(self):
        s = compute_stats([1.0, 2.0, 3.0])
        assert abs(s.mean - 2.0) < 0.01
        assert s.count == 3
        assert s.min_val == 1.0
        assert s.max_val == 3.0

    def test_empty(self):
        s = compute_stats([])
        assert s.count == 0
        assert s.mean == 0.0


class TestMeanShift:
    def test_no_drift(self):
        ref = [50.0 + i * 0.1 for i in range(100)]
        cur = [50.5 + i * 0.1 for i in range(100)]
        result = mean_shift_test(ref, cur)
        assert not result.drift_detected

    def test_drift_detected(self):
        ref = [50.0 + i * 0.1 for i in range(100)]
        cur = [80.0 + i * 0.1 for i in range(100)]
        result = mean_shift_test(ref, cur)
        assert result.drift_detected
        assert result.drift_score > 2.0

    def test_zero_variance_no_crash(self):
        result = mean_shift_test([5.0] * 10, [5.0] * 10)
        assert not result.drift_detected


class TestVarianceRatio:
    def test_similar_variance(self):
        ref = [50.0 + i for i in range(50)]
        cur = [50.0 + i * 1.1 for i in range(50)]
        result = variance_ratio_test(ref, cur)
        assert not result.drift_detected

    def test_increased_variance(self):
        ref = [50.0] * 50
        cur = [50.0 + i * 10 for i in range(50)]
        result = variance_ratio_test(ref, cur)
        assert result.drift_detected


class TestMissingRate:
    def test_no_change(self):
        result = missing_rate_drift(5.0, 5.0)
        assert not result.drift_detected

    def test_large_change(self):
        result = missing_rate_drift(2.0, 25.0)
        assert result.drift_detected


class TestRunAllChecks:
    def test_returns_three_results(self):
        results = run_drift_checks([50.0] * 50, [50.0] * 50)
        assert len(results) == 3
