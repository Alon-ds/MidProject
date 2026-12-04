"""Tests for DF-065: Calibration pipeline."""

from services.prediction_service.calibration import (
    brier_score,
    expected_calibration_error,
    log_loss,
    reliability_diagram,
)


class TestBrierScore:
    def test_perfect_predictions(self):
        assert brier_score([1.0, 0.0, 1.0], [True, False, True]) == 0.0

    def test_worst_predictions(self):
        assert brier_score([0.0, 1.0], [True, False]) == 1.0

    def test_mid_predictions(self):
        s = brier_score([0.5, 0.5], [True, False])
        assert 0.0 < s < 1.0

    def test_empty(self):
        assert brier_score([], []) == 0.0


class TestReliabilityDiagram:
    def test_bin_count(self):
        bins = reliability_diagram([0.1, 0.5, 0.9], [False, True, True], n_bins=5)
        assert len(bins) == 5

    def test_well_calibrated(self):
        pred = [0.1] * 10 + [0.9] * 10
        obs = [False] * 9 + [True] * 1 + [True] * 9 + [False] * 1
        bins = reliability_diagram(pred, obs, n_bins=10)
        populated = [b for b in bins if b.count > 0]
        assert len(populated) >= 2


class TestECE:
    def test_perfect_calibration(self):
        ece = expected_calibration_error([1.0, 0.0], [True, False])
        assert ece == 0.0

    def test_poor_calibration(self):
        ece = expected_calibration_error([0.9, 0.9, 0.9], [False, False, False])
        assert ece > 0.5

    def test_empty(self):
        assert expected_calibration_error([], []) == 0.0


class TestLogLoss:
    def test_perfect(self):
        ll = log_loss([0.999, 0.001], [True, False])
        assert ll < 0.01

    def test_bad(self):
        ll = log_loss([0.01, 0.99], [True, False])
        assert ll > 2.0

    def test_empty(self):
        assert log_loss([], []) == 0.0
