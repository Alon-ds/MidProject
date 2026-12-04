"""CX-R23/R25/R27: partition use, leakage safety and provenance of the model tournament."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from services.prediction_service import tournament as t
from services.prediction_service.forecast import build_features, run_tournament
from services.prediction_service.synthetic import generate_research_dataset
from services.prediction_service.validation import release_gate

START = datetime(2026, 1, 1, tzinfo=UTC)


def frame(rows: list[tuple[str, int, str]], **extra: object) -> pd.DataFrame:
    """(lot_id, minute, status) observations, available to us 20 s after observation."""
    return pd.DataFrame(
        [
            {
                "lot_id": lot,
                "observed_at": START + timedelta(minutes=minute),
                "fetched_at": START + timedelta(minutes=minute, seconds=20),
                "status": status,
                **extra,
            }
            for lot, minute, status in rows
        ]
    )


def research_frame(days: int = 4, lots: int = 4) -> pd.DataFrame:
    df, _ = generate_research_dataset(seed=7, n_days=days, n_lots=lots, interval_seconds=300)
    return df


def test_targets_are_matched_by_time_and_never_across_gaps() -> None:
    obs = frame([("a", 0, "AVAILABLE"), ("a", 5, "FULL"), ("a", 90, "AVAILABLE")])
    examples = t.build_examples(t.normalize(obs), horizon_minutes=15)
    assert examples.empty  # nothing was observed 15 minutes after any issue time


def test_unknown_and_closed_never_become_labels() -> None:
    obs = frame(
        [("a", 0, "AVAILABLE"), ("a", 15, "UNKNOWN"), ("a", 30, "CLOSED"), ("a", 45, "FULL")]
    )
    assert t.build_examples(t.normalize(obs), horizon_minutes=15).empty


def test_target_label_and_features_use_only_what_was_known() -> None:
    obs = frame([("a", 0, "FULL"), ("a", 5, "FULL"), ("a", 20, "AVAILABLE")])
    (row,) = t.build_examples(t.normalize(obs), horizon_minutes=15).to_dict("records")
    assert (row["cur_available"], row["target"]) == (0, 1)
    assert row["as_of"] < row["target_observed_at"]
    assert row["recent_available_share"] == 0.0  # the future AVAILABLE is not included


def test_late_fetched_observation_is_not_known_at_an_earlier_issue_time() -> None:
    obs = frame([("a", 0, "FULL"), ("a", 5, "AVAILABLE"), ("a", 20, "AVAILABLE")])
    obs.loc[0, "fetched_at"] = START + timedelta(minutes=12)  # arrived after the minute-5 poll
    examples = t.build_examples(t.normalize(obs), horizon_minutes=15)
    first = examples[examples["as_of"] < START + timedelta(minutes=10)]
    assert first["recent_available_share"].tolist() == [1.0]


def test_split_is_by_time_for_every_lot_and_purged() -> None:
    examples = t.build_examples(t.normalize(research_frame()), horizon_minutes=120)
    parts = t.split_by_time(examples)
    names = ["train", "validation", "calibration", "holdout"]
    for earlier, later in zip(names, names[1:], strict=False):
        assert parts[earlier]["target_observed_at"].max() < parts[later]["as_of"].min()
        gap = parts[later]["as_of"].min() - parts[earlier]["as_of"].max()
        assert gap >= timedelta(minutes=120)
    assert all(parts[name]["lot_id"].nunique() == 4 for name in names)


def test_selection_ignores_the_holdout() -> None:
    examples = t.build_examples(t.normalize(research_frame()), horizon_minutes=30)
    parts = t.split_by_time(examples)
    flipped = dict(parts, holdout=parts["holdout"].assign(target=1 - parts["holdout"]["target"]))
    a, b = t.run_partitions(parts, 30), t.run_partitions(flipped, 30)
    assert (a["best_model"], a["best_baseline"]) == (b["best_model"], b["best_baseline"])
    assert a["calibrators"] == b["calibrators"]


def test_calibration_partition_changes_calibrators_only() -> None:
    examples = t.build_examples(t.normalize(research_frame()), horizon_minutes=30)
    parts = t.split_by_time(examples)
    cal = parts["calibration"]
    altered = dict(parts, calibration=cal.assign(target=1 - cal["target"]))
    a, b = t.run_partitions(parts, 30), t.run_partitions(altered, 30)
    assert a["validation_scores"] == b["validation_scores"]
    assert a["calibrators"] != b["calibrators"]


def test_report_is_bound_to_data_features_artifact_and_periods() -> None:
    report = run_tournament(build_features(research_frame()), horizon_minutes=30)
    for key in ("dataset_sha256", "feature_schema_sha256", "artifact_sha256"):
        assert len(report[key]) == 64
    assert set(report["periods"]) == {"train", "validation", "calibration", "holdout"}
    assert report["periods"]["train"]["end"] < report["periods"]["holdout"]["start"]
    other = run_tournament(build_features(research_frame(days=5)), horizon_minutes=30)
    assert other["dataset_sha256"] != report["dataset_sha256"]


def test_every_candidate_reports_the_required_metrics() -> None:
    report = run_tournament(build_features(research_frame()), horizon_minutes=30)
    assert set(report["results"]) == set(t.CANDIDATES)
    for metrics in report["results"].values():
        assert {
            "brier_score",
            "log_loss",
            "pr_auc",
            "pr_auc_full",
            "calibration_error",
            "false_availability_rate",
            "inference_ms_per_1000",
            "baseline_improvement",
        } <= set(metrics)
    best = report["results"][report["best_baseline"]]
    assert best["baseline_improvement"] == pytest.approx(0.0)
    assert 0 < report["coverage"] <= 1


def test_callers_cannot_declare_data_real() -> None:
    with pytest.raises(TypeError):
        run_tournament(research_frame(), synthetic_only=False)  # type: ignore[call-arg]


@pytest.mark.parametrize(
    "relabel",
    [{}, {"source_type": "real_gis"}, {"source_type": "synthetic"}],
    ids=["unlabelled", "synthetic-lot-ids-relabelled-real", "synthetic"],
)
def test_synthetic_or_unproven_data_stays_synthetic(relabel: dict[str, str]) -> None:
    df = research_frame().drop(columns=["source_type"], errors="ignore").assign(**relabel)
    report = run_tournament(df, horizon_minutes=30)
    assert report["synthetic_only"] is True
    assert report["calibration_verified"] is False
    assert release_gate(report) is False


def test_generator_stamps_synthetic_provenance() -> None:
    assert set(research_frame()["source_type"]) == {"synthetic"}


def test_a_two_percent_improvement_does_not_satisfy_the_release_gate() -> None:
    base = {
        "synthetic_only": False,
        "chronological_holdout": True,
        "independent_review": True,
        "calibration_verified": True,
        "training_weekdays_covered": 7,
        "training_days_covered": 30,
        "hourly_coverage_fraction": 0.95,
    }
    probs = np.array([0.9, 0.1] * 20)
    y = np.array([1, 0] * 20)
    from services.prediction_service.forecast import evaluate_model

    slightly_better = evaluate_model("m", y, probs, baseline_brier=0.0102)
    assert release_gate({**base, **slightly_better}) is False


def test_normalize_rejects_future_observations_relative_to_their_fetch() -> None:
    obs = frame([("a", 0, "AVAILABLE"), ("b", 15, "FULL")])
    obs.loc[1, "fetched_at"] = START
    assert t.normalize(obs)["lot_id"].tolist() == ["a"]


def test_normalize_does_not_invent_fetch_times() -> None:
    obs = frame([("a", 0, "AVAILABLE")]).drop(columns="fetched_at")
    assert t.normalize(obs).empty


def test_normalize_rejects_naive_invalid_and_missing_timestamps() -> None:
    obs = frame([("a", 0, "AVAILABLE"), ("b", 15, "FULL"), ("c", 30, "FULL")])
    obs["observed_at"] = [START.isoformat(), "2026-01-01T00:15:00", "broken"]
    obs["fetched_at"] = [(START + timedelta(seconds=20)).isoformat(), None, None]
    assert t.normalize(obs)["lot_id"].tolist() == ["a"]


def test_build_examples_handles_no_valid_observations() -> None:
    obs = frame([("a", 0, "AVAILABLE")]).drop(columns="fetched_at")
    assert t.build_examples(t.normalize(obs), horizon_minutes=30).empty


def test_partition_rejects_late_labels_even_if_the_target_was_observed_earlier() -> None:
    examples = pd.DataFrame(
        {
            "as_of": [START, START + timedelta(hours=1), START + timedelta(hours=10)],
            "target_observed_at": [
                START + timedelta(hours=1),
                START + timedelta(hours=2),
                START + timedelta(hours=11),
            ],
            "target_fetched_at": [
                START + timedelta(hours=6),
                START + timedelta(hours=2),
                START + timedelta(hours=11),
            ],
        }
    )
    train = t.split_by_time(examples, embargo_minutes=0)["train"]
    assert train["as_of"].tolist() == [START + timedelta(hours=1)]


def test_simulated_fetch_delay_has_explicit_provenance() -> None:
    df, manifest = generate_research_dataset(seed=2, n_days=1, n_lots=1)
    observed = pd.to_datetime(df["observed_at"], utc=True)
    fetched = pd.to_datetime(df["fetched_at"], utc=True)
    assert ((fetched - observed).dt.total_seconds() == manifest["fetch_delay_seconds"]).all()
    assert set(df["source_type"]) == {"synthetic"}
