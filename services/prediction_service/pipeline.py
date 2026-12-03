"""Data preparation pipeline: raw observations → validated → deduplicated → eligible lots.

All operations are read-only against the source data; deduplication is done
in memory and never deletes database records (I1).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from services.prediction_service.validation import validate_observation

JERUSALEM = ZoneInfo("Asia/Jerusalem")

# Expected collection interval — GIS layer 970 refreshes every ~2 minutes.
# A gap larger than this multiple of the interval signals a provider outage.
COLLECTION_INTERVAL_SECONDS = 120
OUTAGE_MULTIPLE = 3  # gaps > 6 min = outage, not just a missed poll


@dataclass
class RawObservation:
    lot_id: str
    observed_at: datetime
    status: str
    fetched_at: datetime | None = None
    source: str = ""
    gis_timestamp: str = ""  # UniqueId field from GIS layer 970
    confidence: float = 1.0

    def __post_init__(self) -> None:
        if self.fetched_at is None:
            self.fetched_at = self.observed_at


@dataclass
class AuditReport:
    """Read-only DB audit result (recalculated fresh each call)."""

    total_snapshots: int = 0
    unique_observations: int = 0
    exact_duplicate_observations: int = 0  # same key, same status
    conflicting_observations: int = 0  # same key, different statuses — quarantined
    quarantined_observations: int = 0
    rejected_future: int = 0
    rejected_invalid: int = 0
    valid_availability_observations: int = 0
    eligible_lots: int = 0
    permanently_unknown_lots: int = 0
    # Temporal coverage — denominator is expected slots, not received observations.
    days_covered: int = 0
    weekday_types_covered: int = 0
    # (lot, date, hour) slots present in the export vs. expected from the schedule.
    lot_hour_slots_observed: int = 0
    lot_hour_slots_with_data: int = 0
    # Expected slots from the actual observation window (DS-007 correction).
    expected_collection_slots: int = 0
    schedule_coverage_fraction: float = 0.0
    # Outage analysis (DS-008).
    outage_gaps: int = 0  # gaps > OUTAGE_MULTIPLE * COLLECTION_INTERVAL per lot
    max_gap_seconds: float = 0.0
    gaps_over_60min: int = 0
    # Status distribution
    status_counts: dict[str, int] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


def deduplicate(
    observations: Sequence[RawObservation],
) -> tuple[list[RawObservation], list[RawObservation]]:
    """Deterministic deduplication returning (kept, quarantined).

    Policy (DS-006):
    - Exact duplicate (same lot, observed_at, source, gis_timestamp, status): keep one.
    - Conflicting statuses for the same provider snapshot: quarantine all conflicting rows.
      No order-dependent winner selection. The caller must decide how to handle quarantined
      observations (e.g., exclude from training, flag for investigation).
    - Original records are never deleted; this only filters the in-memory list.
    """
    # Group by provider snapshot key
    groups: dict[tuple[str, datetime, str, str], set[str]] = {}
    for obs in observations:
        key = (obs.lot_id, obs.observed_at, obs.source, obs.gis_timestamp)
        groups.setdefault(key, set()).add(obs.status)

    # Classify each key: unique, duplicate, or conflict
    seen: set[tuple[str, datetime, str, str, str]] = set()  # key + status
    kept: list[RawObservation] = []
    quarantined: list[RawObservation] = []

    for obs in observations:
        key = (obs.lot_id, obs.observed_at, obs.source, obs.gis_timestamp)
        if len(groups[key]) > 1:
            # Conflicting statuses for the same snapshot — quarantine all.
            quarantined.append(obs)
        else:
            # No conflict: keep one copy, discard exact duplicates.
            full_key = (*key, obs.status)
            if full_key not in seen:
                seen.add(full_key)
                kept.append(obs)

    return kept, quarantined


def validate_all(
    observations: Sequence[RawObservation],
    now: datetime | None = None,
) -> tuple[list[RawObservation], int, int]:
    """Validate every observation, return (valid_list, rejected_future, rejected_invalid).

    Reports counts, not individual messages, to stay tractable at scale (DS-004).
    """
    if now is None:
        now = datetime.now(UTC)
    valid: list[RawObservation] = []
    rejected_future = 0
    rejected_invalid = 0
    for obs in observations:
        obs_errors = validate_observation(obs.lot_id, obs.observed_at, obs.status, now=now)
        if not obs_errors:
            valid.append(obs)
        elif any("in the future" in e for e in obs_errors):
            rejected_future += 1
        else:
            rejected_invalid += 1
    return valid, rejected_future, rejected_invalid


_EXCLUDABLE_STATUSES = {
    "פעיל",  # פעיל = active/unknown
    "",
}


def eligible_lot_ids(observations: Sequence[RawObservation]) -> set[str]:
    """Return lot IDs that have at least one non-UNKNOWN, non-excluded status.

    B1: computed dynamically from the observation set, never hardcoded.
    Does not remove consistently-available or consistently-full lots (DS-009).
    """
    has_valid: set[str] = set()
    for obs in observations:
        if obs.status not in ("UNKNOWN", *_EXCLUDABLE_STATUSES):
            has_valid.add(obs.lot_id)
    return has_valid


def _expected_slots(
    start: datetime,
    end: datetime,
    interval_seconds: int = COLLECTION_INTERVAL_SECONDS,
) -> int:
    """Count expected (lot-agnostic) collection slots in [start, end).

    DS-007: denominator for schedule coverage is expected slots from the
    collection schedule, not the count of received observations.
    """
    if end <= start:
        return 0
    span = (end - start).total_seconds()
    return max(1, int(span // interval_seconds))


def audit(
    observations: Sequence[RawObservation],
    now: datetime | None = None,
) -> AuditReport:
    """Produce a fresh AuditReport from a snapshot of observations (read-only).

    DS-007 fix: temporal coverage denominator uses expected schedule slots, not
    received observations.
    DS-008: outage gap analysis distinguishes outage, stale, and UNKNOWN.
    """
    if now is None:
        now = datetime.now(UTC)

    report = AuditReport(total_snapshots=len(observations))
    if not observations:
        report.errors.append("no observations provided")
        return report

    # Validation pass
    valid, report.rejected_future, report.rejected_invalid = validate_all(observations, now)

    # Count status distribution before deduplication
    for obs in valid:
        report.status_counts[obs.status] = report.status_counts.get(obs.status, 0) + 1

    # Deduplication — DS-006 deterministic policy
    kept, quarantined = deduplicate(valid)
    report.quarantined_observations = len(quarantined)
    report.unique_observations = len(kept)
    # Exact duplicates = valid rows not kept and not quarantined
    report.exact_duplicate_observations = len(valid) - len(kept) - len(quarantined)
    # Conflicts = quarantined groups (count unique keys, not rows)
    quarantined_keys: set[tuple] = set()
    for obs in quarantined:
        quarantined_keys.add((obs.lot_id, obs.observed_at, obs.source, obs.gis_timestamp))
    report.conflicting_observations = len(quarantined_keys)

    # Valid availability coverage
    valid_avail = [o for o in kept if o.status not in ("UNKNOWN", *_EXCLUDABLE_STATUSES)]
    report.valid_availability_observations = len(valid_avail)

    # Lot eligibility (B1)
    all_lot_ids = {o.lot_id for o in kept}
    eligible = eligible_lot_ids(kept)
    report.eligible_lots = len(eligible)
    report.permanently_unknown_lots = len(all_lot_ids) - len(eligible)

    # Temporal coverage — calendar-based
    dates = {o.observed_at.astimezone(UTC).date() for o in kept}
    report.days_covered = len(dates)
    weekdays = {o.observed_at.astimezone(UTC).weekday() for o in kept}
    report.weekday_types_covered = len(weekdays)

    # (lot, date, hour) slot coverage
    all_slots: set[tuple[str, object, int]] = set()
    filled_slots: set[tuple[str, object, int]] = set()
    for obs in kept:
        local = obs.observed_at.astimezone(JERUSALEM)
        slot = (obs.lot_id, local.date(), local.hour)
        all_slots.add(slot)
        if obs.status not in ("UNKNOWN", *_EXCLUDABLE_STATUSES):
            filled_slots.add(slot)
    report.lot_hour_slots_observed = len(all_slots)
    report.lot_hour_slots_with_data = len(filled_slots)

    # DS-007: expected schedule slots from actual observation window per lot
    if kept:
        all_times = [o.observed_at for o in kept]
        window_start = min(all_times)
        window_end = max(all_times)
        n_lots = len(all_lot_ids)
        slots_per_lot = _expected_slots(window_start, window_end)
        report.expected_collection_slots = n_lots * slots_per_lot
        report.schedule_coverage_fraction = (
            len(all_slots) / report.expected_collection_slots
            if report.expected_collection_slots > 0
            else 0.0
        )

    # DS-008: Outage gap analysis — per-lot consecutive gaps
    eligible_sorted = sorted(
        [o for o in kept if o.lot_id in eligible],
        key=lambda o: (o.lot_id, o.observed_at),
    )
    max_gap = 0.0
    gaps_over_60 = 0
    outage_threshold = COLLECTION_INTERVAL_SECONDS * OUTAGE_MULTIPLE

    from itertools import groupby

    for _, lot_obs_iter in groupby(eligible_sorted, key=lambda o: o.lot_id):
        times = [o.observed_at for o in lot_obs_iter]
        for i in range(1, len(times)):
            gap = (times[i] - times[i - 1]).total_seconds()
            if gap > max_gap:
                max_gap = gap
            if gap > outage_threshold:
                report.outage_gaps += 1
            if gap > 3600:
                gaps_over_60 += 1
    report.max_gap_seconds = max_gap
    report.gaps_over_60min = gaps_over_60

    return report


def build_coverage_matrix(
    observations: Sequence[RawObservation],
    *,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, dict[tuple[int, int], int]]:
    """Return {lot_id: {(weekday_jerusalem, hour_jerusalem): count}} for lot-level coverage.

    DS-007: weekday and hour use Jerusalem local time for calendar correctness.
    Only non-UNKNOWN, non-excluded statuses are counted.
    """
    matrix: dict[str, dict[tuple[int, int], int]] = {}
    for obs in observations:
        if start and obs.observed_at < start:
            continue
        if end and obs.observed_at >= end:
            continue
        if obs.status in ("UNKNOWN", *_EXCLUDABLE_STATUSES):
            continue
        local = obs.observed_at.astimezone(JERUSALEM)
        key = (local.weekday(), local.hour)
        lot = matrix.setdefault(obs.lot_id, {})
        lot[key] = lot.get(key, 0) + 1
    return matrix


def missing_hours_summary(
    observations: Sequence[RawObservation],
    expected_interval_seconds: int = COLLECTION_INTERVAL_SECONDS,
) -> dict[str, dict]:
    """Per-lot missing-hours report.

    DS-007: computes expected vs. received observation counts within the
    observation window for each lot independently.
    """
    per_lot: dict[str, list[datetime]] = {}
    for obs in observations:
        per_lot.setdefault(obs.lot_id, []).append(obs.observed_at)

    summary: dict[str, dict] = {}
    for lot_id, times in per_lot.items():
        times_sorted = sorted(times)
        window_start = times_sorted[0]
        window_end = times_sorted[-1]
        expected = _expected_slots(window_start, window_end, expected_interval_seconds)
        received = len(times_sorted)
        # Count gaps that exceed the outage threshold
        outage_gaps = sum(
            1
            for a, b in zip(times_sorted, times_sorted[1:], strict=False)
            if (b - a).total_seconds() > OUTAGE_MULTIPLE * expected_interval_seconds
        )
        summary[lot_id] = {
            "window_start": window_start.isoformat(),
            "window_end": window_end.isoformat(),
            "expected_slots": expected,
            "received_slots": received,
            "coverage_fraction": received / expected if expected > 0 else 0.0,
            "outage_gaps": outage_gaps,
        }
    return summary


def chronological_split(
    observations: Sequence[RawObservation],
    *,
    train_fraction: float = 0.70,
    val_fraction: float = 0.15,
    cal_fraction: float = 0.075,
    # holdout_fraction is implicitly 1 - sum of above
) -> tuple[
    list[RawObservation],  # train
    list[RawObservation],  # validation / tuning
    list[RawObservation],  # calibration
    list[RawObservation],  # final holdout
]:
    """Split observations by time, never by row index.

    DS-028: configurable chronological splits.  All fractions are applied to
    the sorted observation timeline.  Fits nothing — the caller must fit any
    preprocessing only on the returned training set.
    """
    if not observations:
        return [], [], [], []
    sorted_obs = sorted(observations, key=lambda o: o.observed_at)
    n = len(sorted_obs)
    t1 = int(n * train_fraction)
    t2 = t1 + int(n * val_fraction)
    t3 = t2 + int(n * cal_fraction)
    return (
        sorted_obs[:t1],
        sorted_obs[t1:t2],
        sorted_obs[t2:t3],
        sorted_obs[t3:],
    )
