"""DS-016 through DS-023: Synthetic dataset lab tests."""

import numpy as np

from services.prediction_service.synthetic import (
    DEFAULT_PROFILE,
    block_bootstrap,
    evaluate_synthetic_quality,
    generate_research_dataset,
    generate_scenario,
    markov_lot,
    semi_markov_lot,
    synthetic_tournament_30d,
    synthetic_tournament_90d,
)


class TestMarkovLot:
    def test_returns_binary_array(self) -> None:
        rng = np.random.default_rng(42)
        n = 100
        states = markov_lot(rng, n, DEFAULT_PROFILE, [0] * n, [10] * n)
        assert states.shape == (n,)
        assert set(states.tolist()).issubset({0, 1})

    def test_initial_state_respected(self) -> None:
        rng = np.random.default_rng(42)
        states = markov_lot(rng, 10, DEFAULT_PROFILE, [0] * 10, [10] * 10, initial_state=1)
        assert states[0] == 1

    def test_non_trivial_variation(self) -> None:
        rng = np.random.default_rng(42)
        states = markov_lot(rng, 500, DEFAULT_PROFILE, [0] * 500, [12] * 500)
        # Should have both 0 and 1 in 500 steps
        assert 0 in states and 1 in states


class TestSemiMarkovLot:
    def test_returns_binary_array(self) -> None:
        rng = np.random.default_rng(42)
        states = semi_markov_lot(rng, 100, DEFAULT_PROFILE)
        assert states.shape == (100,)
        assert set(states.tolist()).issubset({0, 1})

    def test_produces_runs_of_same_state(self) -> None:
        """Semi-Markov states should have runs longer than 1 on average."""
        rng = np.random.default_rng(42)
        states = semi_markov_lot(rng, 500, DEFAULT_PROFILE, interval_seconds=120)
        # Count transitions
        transitions = int(np.sum(np.diff(states) != 0))
        # With mean sojourn of 25 min = ~12 intervals, expect << 500 transitions
        assert transitions < 400


class TestBlockBootstrap:
    def test_returns_requested_length(self) -> None:
        rng = np.random.default_rng(42)
        source = np.array([0, 1, 1, 0, 1, 0], dtype=np.int8)
        result = block_bootstrap(rng, source, block_size=2, n_samples=10)
        assert len(result) == 10

    def test_values_from_source(self) -> None:
        rng = np.random.default_rng(42)
        source = np.array([0, 1, 1, 0], dtype=np.int8)
        result = block_bootstrap(rng, source, block_size=2, n_samples=20)
        assert set(result.tolist()).issubset({0, 1})

    def test_empty_source(self) -> None:
        rng = np.random.default_rng(42)
        result = block_bootstrap(rng, np.array([], dtype=np.int8), block_size=2, n_samples=5)
        assert len(result) == 0


class TestGenerateScenario:
    def test_returns_dataframe_with_required_columns(self) -> None:
        rng = np.random.default_rng(42)
        df = generate_scenario(rng, n_lots=3, n_steps=20, scenario="baseline")
        assert set(["lot", "zone", "weekday", "hour", "available"]).issubset(set(df.columns))

    def test_binary_available(self) -> None:
        rng = np.random.default_rng(42)
        df = generate_scenario(rng, n_lots=3, n_steps=50, scenario="peak_event")
        assert set(df["available"].unique().tolist()).issubset({0, 1})

    def test_shabbat_scenario(self) -> None:
        rng = np.random.default_rng(42)
        df = generate_scenario(rng, n_lots=3, n_steps=20, scenario="shabbat")
        assert len(df) > 0


class TestGenerateResearchDataset:
    def test_30d_manifest(self) -> None:
        df, manifest = synthetic_tournament_30d(seed=42)
        assert manifest["n_days"] == 30
        assert manifest["synthetic_only"] is True
        assert manifest["row_count"] == len(df)
        assert "sha256" in manifest

    def test_90d_dataset_larger(self) -> None:
        df30, _ = synthetic_tournament_30d(seed=42)
        df90, _ = synthetic_tournament_90d(seed=42)
        assert len(df90) > len(df30)

    def test_reproducible_with_same_seed(self) -> None:
        df1, m1 = generate_research_dataset(seed=99, n_days=5)
        df2, m2 = generate_research_dataset(seed=99, n_days=5)
        assert m1["sha256"] == m2["sha256"]

    def test_different_seeds_different_hash(self) -> None:
        _, m1 = generate_research_dataset(seed=1, n_days=5)
        _, m2 = generate_research_dataset(seed=2, n_days=5)
        assert m1["sha256"] != m2["sha256"]

    def test_semi_markov_method(self) -> None:
        df, manifest = generate_research_dataset(seed=42, n_days=5, simulation_method="semi_markov")
        assert manifest["generation_method"] == "semi_markov"
        assert len(df) > 0

    def test_required_columns_present(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=3)
        required = {
            "observed_at",
            "lot_id",
            "zone",
            "weekday",
            "hour",
            "hour_sin",
            "hour_cos",
            "available",
        }
        assert required.issubset(set(df.columns))


class TestEvaluateSyntheticQuality:
    def test_good_dataset_passes(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=10)
        result = evaluate_synthetic_quality(df)
        assert result["overall_pass"] is True

    def test_no_nulls_flag(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=5)
        result = evaluate_synthetic_quality(df)
        assert result["no_nulls"] is True

    def test_binary_available_flag(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=5)
        result = evaluate_synthetic_quality(df)
        assert result["binary_available"] is True

    def test_degenerate_lot_detected(self) -> None:
        df, _ = generate_research_dataset(seed=42, n_days=5)
        # Force one lot to be all-available
        df.loc[df["lot_id"] == df["lot_id"].iloc[0], "available"] = 1
        result = evaluate_synthetic_quality(df)
        assert not result["no_degenerate_lots"]
        assert result["n_degenerate_lots"] >= 1

    def test_positive_autocorrelation(self) -> None:
        """Synthetic Markov lots should have positive AR(1)."""
        df, _ = generate_research_dataset(seed=42, n_days=30)
        result = evaluate_synthetic_quality(df)
        assert result["positive_autocorrelation"] is True
