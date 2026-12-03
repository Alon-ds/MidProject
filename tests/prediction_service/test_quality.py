"""CX-R29: data-quality analysis of observation exports."""

from datetime import UTC, datetime, timedelta

import pandas as pd

from services.prediction_service.quality import analyze

START = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)  # Tuesday 10:00 in Jerusalem


def row(lot: str, polled: int, observed: int, status: str) -> dict[str, object]:
    return {
        "lot_id": lot,
        "observed_at": (START + timedelta(minutes=observed)).isoformat(),
        "fetched_at": (START + timedelta(minutes=polled)).isoformat(),
        "status": status,
    }


def sample() -> pd.DataFrame:
    return pd.DataFrame(
        [
            row("a", 0, 0, "AVAILABLE"),
            row("a", 5, 0, "AVAILABLE"),  # provider timestamp did not advance
            row("a", 10, 10, "FULL"),
            row("a", 60, 60, "AVAILABLE"),  # 50 minute hole: not a transition
            row("b", 0, 0, "UNKNOWN"),
            row("b", 5, 3, "UNKNOWN"),
        ]
    )


def test_duplicates_and_missing_polls() -> None:
    report = analyze(sample(), poll_seconds=300, max_transition_minutes=15)
    assert report["rows"] == 6
    assert report["duplicate_rows"] == 1
    assert report["conflicting_keys"] == 0
    assert report["unique_observations"] == 5
    # Polls happened at 0, 5, 10 and 60 minutes; 13 slots fit in that span.
    assert report["polls"] == {"observed": 4, "expected": 13, "missing": 9, "max_gap_minutes": 50.0}


def test_conflicting_statuses_for_one_timestamp_are_counted() -> None:
    df = pd.concat([sample(), pd.DataFrame([row("a", 15, 10, "AVAILABLE")])], ignore_index=True)
    assert analyze(df, poll_seconds=300)["conflicting_keys"] == 1


def test_coverage_eligibility_and_transitions() -> None:
    report = analyze(sample(), poll_seconds=300, max_transition_minutes=15, min_known=2)
    assert report["lots"] == 2
    assert report["lots_without_known_status"] == 1
    assert report["eligible_lots"] == 1
    assert report["transitions"] == {"AVAILABLE>FULL": 1}
    assert report["known_by_local_hour"] == {"10": 2, "11": 1}
    assert report["observations_by_weekday"] == {"Tuesday": 5}
    assert report["weekdays_missing"] == [
        "Monday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]


def test_freshness_and_leakage_indicators() -> None:
    late = row("a", 5, 8, "FULL")  # observed after it was fetched
    report = analyze(pd.concat([sample(), pd.DataFrame([late])]), poll_seconds=300)
    assert report["observed_after_fetched"] == 1
    assert report["age_at_fetch_seconds"]["max"] == 300.0
    assert set(report["age_at_fetch_seconds"]) == {"median", "p90", "max"}


def test_persistence_agreement_is_measured_per_horizon() -> None:
    df = pd.DataFrame([row("a", m, m, "AVAILABLE" if m < 30 else "FULL") for m in range(0, 65, 5)])
    agreement = analyze(df, poll_seconds=300)["state_unchanged_after"]
    assert agreement["15"]["pairs"] == 10
    assert agreement["15"]["share"] == 0.7


def test_a_horizon_without_pairs_stays_json_safe() -> None:
    assert analyze(sample().head(1), poll_seconds=300)["state_unchanged_after"]["120"] == {
        "pairs": 0,
        "share": None,
    }
