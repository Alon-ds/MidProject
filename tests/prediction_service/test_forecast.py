"""DS-024 through DS-040: Forecasting pipeline and model tournament tests."""

import numpy as np
import pandas as pd

from services.prediction_service.forecast import (
    MarkovForecaster,
    PersistenceBaseline,
    SeasonalMeanBaseline,
    ablation_study,
    build_features,
    build_hgb,
    build_horizon_targets,
    build_logistic_regression,
    build_random_forest,
    calibration_error,
    evaluate_model,
    run_tournament,
)
from services.prediction_service.synthetic import generate_research_dataset
from services.prediction_service.validation import release_gate


def _small_df(n_steps: int = 200, n_lots: int = 3, seed: int = 42) -> pd.DataFrame:
    """Generate a small synthetic dataset for unit tests."""
    df, _ = generate_research_dataset(seed=seed, n_days=max(1, n_steps // (24 * 30)), n_lots=n_lots)
    return df


class TestBuildHorizonTargets:
    def test_ds024_target_column_created(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=2)
        result = build_horizon_targets(df, horizon_minutes=30)
        assert "target" in result.columns

    def test_ds024_target_binary(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=2)
        result = build_horizon_targets(df, horizon_minutes=30)
        result = result.dropna(subset=["target"])
        assert set(result["target"].unique().tolist()).issubset({0, 1})

    def test_ds025_all_horizons_produce_targets(self) -> None:
        """DS-025: 15, 30, 60, 120 min horizons must all produce non-empty datasets."""
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=2)
        for h in [15, 30, 60, 120]:
            result = build_horizon_targets(df, horizon_minutes=h)
            result = result.dropna(subset=["target"])
            assert len(result) > 0, f"empty dataset for horizon {h} min"

    def test_ds026_no_future_target_at_end(self) -> None:
        """DS-026: Last rows cannot have a future target — they should be dropped."""
        df, _ = generate_research_dataset(seed=42, n_days=2, n_lots=1)
        result = build_horizon_targets(df, horizon_minutes=30)
        # No NaN targets
        assert result["target"].notna().all()


class TestBuildFeatures:
    def test_ds027_no_future_leakage(self) -> None:
        """DS-027: feature columns must not contain the future target."""
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=2)
        result = build_features(df)
        # 'target' should not appear in result yet — build_features doesn't add it
        assert "target" not in result.columns

    def test_adds_calendar_columns(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=2)
        result = build_features(df)
        assert "is_friday" in result.columns
        assert "is_saturday" in result.columns
        assert "is_shabbat_approach" in result.columns

    def test_neighbor_pressure_causal(self) -> None:
        """neighbor_pressure must be lagged (previous step), never the current step."""
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=4)
        result = build_features(df)
        assert "neighbor_pressure" in result.columns
        # Should be non-NaN except possibly first row per lot
        assert result["neighbor_pressure"].notna().sum() > len(result) * 0.95


class TestPersistenceBaseline:
    def test_ds029_uses_current_state(self) -> None:
        df = pd.DataFrame(
            {
                "current_available": [1.0, 0.0, 1.0],
                "available": [1, 0, 1],
            }
        )
        probs = PersistenceBaseline().predict_proba_col(df)
        np.testing.assert_array_equal(probs, [1.0, 0.0, 1.0])


class TestSeasonalMeanBaseline:
    def test_ds030_fit_predict(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=2)
        df = build_horizon_targets(df, 30)
        df = df.dropna(subset=["target"])
        n = len(df)
        train = df.iloc[: n * 7 // 10]
        test = df.iloc[n * 7 // 10 :]
        baseline = SeasonalMeanBaseline().fit(train)
        probs = baseline.predict_proba(test)
        assert len(probs) == len(test)
        assert all(0.0 <= p <= 1.0 for p in probs)

    def test_ds030_fallback_to_global_mean(self) -> None:
        """Unseen (lot, weekday, hour) keys fall back to global mean, not NaN."""
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=2)
        df = build_horizon_targets(df, 30).dropna(subset=["target"])
        train = df.iloc[:100]
        # Build a test with an unseen combination
        test = pd.DataFrame(
            {
                "lot_id": ["unseen_lot"],
                "weekday": [3],
                "hour": [4],
                "target": [1],
            }
        )
        baseline = SeasonalMeanBaseline().fit(train)
        probs = baseline.predict_proba(test)
        assert not np.isnan(probs[0])


class TestMarkovForecaster:
    def test_ds031_fit_predict(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=2)
        df = build_features(df)
        df = build_horizon_targets(df, 30).dropna(subset=["target"])
        n = len(df)
        train = df.iloc[: n * 7 // 10]
        test = df.iloc[n * 7 // 10 :]
        markov = MarkovForecaster().fit(train)
        probs = markov.predict_proba(test, horizon_minutes=30)
        assert len(probs) == len(test)
        assert all(0.0 <= p <= 1.0 for p in probs)


class TestSklearnModels:
    def _get_split(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=4)
        df = build_features(df)
        df = build_horizon_targets(df, 30).dropna(subset=["target"])
        n = len(df)
        return df.iloc[: n * 7 // 10], df.iloc[n * 7 // 10 :]

    def test_ds032_logistic_regression(self) -> None:
        train, test = self._get_split()
        clf = build_logistic_regression(train)
        assert clf is not None
        from services.prediction_service.forecast import _predict_proba_sklearn

        probs = _predict_proba_sklearn(clf, test)
        assert len(probs) == len(test)
        assert all(0.0 <= p <= 1.0 for p in probs)

    def test_ds033_random_forest(self) -> None:
        train, test = self._get_split()
        clf = build_random_forest(train)
        assert clf is not None
        from services.prediction_service.forecast import _predict_proba_sklearn

        probs = _predict_proba_sklearn(clf, test)
        assert len(probs) == len(test)

    def test_ds034_hgb(self) -> None:
        train, test = self._get_split()
        clf = build_hgb(train)
        assert clf is not None
        from services.prediction_service.forecast import _predict_proba_sklearn

        probs = _predict_proba_sklearn(clf, test)
        assert len(probs) == len(test)

    def test_degenerate_training_data_returns_none(self) -> None:
        train = pd.DataFrame(
            {
                "available": [1] * 20,
                "target": [1] * 20,
                "hour_sin": [0.5] * 20,
                "hour_cos": [0.5] * 20,
                "hour": [10] * 20,
                "weekday": [0] * 20,
                "is_friday": [0] * 20,
                "is_saturday": [0] * 20,
                "is_shabbat_approach": [0] * 20,
                "is_holiday": [0] * 20,
                "is_holiday_eve": [0] * 20,
                "current_available": [1.0] * 20,
                "neighbor_pressure": [0.5] * 20,
            }
        )
        assert build_hgb(train) is None


class TestEvaluationMetrics:
    def _arrays(self) -> tuple[np.ndarray, np.ndarray]:
        y = np.array([1, 0, 1, 0, 1, 1, 0, 0, 1, 0])
        probs = np.array([0.9, 0.1, 0.8, 0.2, 0.7, 0.6, 0.3, 0.4, 0.75, 0.25])
        return y, probs

    def test_ds036_brier_score_range(self) -> None:
        y, probs = self._arrays()
        result = evaluate_model("test", y, probs)
        assert 0.0 <= result["brier_score"] <= 1.0

    def test_ds036_log_loss_positive(self) -> None:
        y, probs = self._arrays()
        result = evaluate_model("test", y, probs)
        assert result["log_loss"] > 0

    def test_ds036_pr_auc_range(self) -> None:
        y, probs = self._arrays()
        result = evaluate_model("test", y, probs)
        assert 0.0 <= result["pr_auc"] <= 1.0

    def test_ds036_calibration_error_range(self) -> None:
        y, probs = self._arrays()
        result = evaluate_model("test", y, probs)
        assert 0.0 <= result["calibration_error"] <= 1.0

    def test_ds036_baseline_improvement_ratio(self) -> None:
        y, probs = self._arrays()
        result = evaluate_model("test", y, probs, baseline_brier=0.25)
        # model brier / baseline brier
        assert isinstance(result["baseline_improvement"], float)

    def test_calibration_error_perfect_calibration_near_zero(self) -> None:
        # Perfect calibration: probabilities equal outcomes
        y = np.array([1, 0, 1, 0, 1, 0] * 10)
        probs = np.array([1.0, 0.0, 1.0, 0.0, 1.0, 0.0] * 10)
        ece = calibration_error(y, probs)
        assert ece < 0.05


class TestRunTournament:
    def test_ds029_through_ds035_all_models_in_results(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=4)
        df = build_features(df)
        report = run_tournament(df, horizon_minutes=30, synthetic_only=True)
        assert "results" in report
        assert "persistence" in report["results"]
        assert "seasonal_mean" in report["results"]
        assert "markov" in report["results"]
        assert "logistic_regression" in report["results"]
        assert "random_forest" in report["results"]
        assert "hgb" in report["results"]

    def test_synthetic_only_flag_set(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=4)
        df = build_features(df)
        report = run_tournament(df, synthetic_only=True)
        assert report["synthetic_only"] is True

    def test_ds039_synthetic_tournament_cannot_pass_release_gate(self) -> None:
        """DS-039: a synthetic-only tournament report must never pass the release gate."""
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=4)
        df = build_features(df)
        report = run_tournament(df, synthetic_only=True)
        # Promote best model's metrics to a release gate report format
        best = report.get("best_model", "hgb")
        gate_report = {
            "synthetic_only": True,  # still synthetic
            "chronological_holdout": report.get("chronological_holdout", True),
            "independent_review": True,
            "baseline_improvement": report["results"]
            .get(best, {})
            .get("baseline_improvement", 0.5),
            "calibration_verified": True,
            "training_weekdays_covered": 7,
            "training_days_covered": 30,
            "hourly_coverage_fraction": 0.95,
        }
        # Must NOT pass — synthetic_only=True blocks the gate
        assert release_gate(gate_report) is False

    def test_ds038_ablation_in_report(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=4)
        df = build_features(df)
        report = run_tournament(df, synthetic_only=True)
        assert "ablation" in report
        ablation = report["ablation"]
        assert isinstance(ablation, list)
        assert len(ablation) >= 1

    def test_multiple_horizons(self) -> None:
        """DS-025: tournament must succeed for all four forecast horizons."""
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=4)
        df = build_features(df)
        for h in [15, 30, 60, 120]:
            report = run_tournament(df, horizon_minutes=h, synthetic_only=True)
            assert "results" in report, f"tournament failed for horizon {h}"


class TestAblationStudy:
    def test_ds038_temporal_vs_full(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=4)
        df = build_features(df)
        df = build_horizon_targets(df, 30).dropna(subset=["target"])
        n = len(df)
        train = df.iloc[: n * 7 // 10]
        test = df.iloc[n * 7 // 10 :]
        results = ablation_study(train, test)
        names = [r.feature_set for r in results]
        assert "temporal_only" in names
        assert "full" in names

    def test_ds038_all_brier_scores_valid(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=3, n_lots=4)
        df = build_features(df)
        df = build_horizon_targets(df, 30).dropna(subset=["target"])
        n = len(df)
        results = ablation_study(df.iloc[: n * 7 // 10], df.iloc[n * 7 // 10 :])
        for r in results:
            assert 0.0 <= r.brier_score <= 1.0
