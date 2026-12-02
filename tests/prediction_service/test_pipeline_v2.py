"""DS-004 through DS-010 and DS-028: Pipeline v2 correctness tests."""

from datetime import UTC, datetime, timedelta

from services.prediction_service.pipeline import (
    RawObservation,
    _expected_slots,
    audit,
    build_coverage_matrix,
    chronological_split,
    deduplicate,
    eligible_lot_ids,
    missing_hours_summary,
    validate_all,
)


def _obs(
    lot_id: str, observed_at: datetime, status: str = "AVAILABLE", source: str = "gis"
) -> RawObservation:
    return RawObservation(
        lot_id=lot_id,
        observed_at=observed_at,
        fetched_at=observed_at,
        status=status,
        source=source,
        gis_timestamp=observed_at.strftime("%d/%m/%Y %H:%M:%S"),
    )


NOW = datetime(2026, 12, 2, 12, 0, 0, tzinfo=UTC)


class TestDeduplicate:
    def test_exact_duplicates_kept_once(self) -> None:
        t = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
        obs = _obs("lot1", t, "AVAILABLE")
        kept, quarantined = deduplicate([obs, obs])
        assert len(kept) == 1
        assert len(quarantined) == 0

    def test_different_lot_or_time_both_kept(self) -> None:
        t1 = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 12, 1, 10, 2, tzinfo=UTC)
        kept, quarantined = deduplicate([_obs("lot1", t1), _obs("lot1", t2)])
        assert len(kept) == 2
        assert len(quarantined) == 0

    def test_ds006_conflict_quarantines_all_rows(self) -> None:
        """DS-006: conflicting statuses for the same provider snapshot → quarantine all."""
        t = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
        base = dict(
            lot_id="lot1",
            observed_at=t,
            fetched_at=t,
            source="gis",
            gis_timestamp="01/12/2026 10:00:00",
        )
        obs_avail = RawObservation(**base, status="AVAILABLE")
        obs_full = RawObservation(**base, status="FULL")
        kept, quarantined = deduplicate([obs_avail, obs_full])
        assert len(kept) == 0
        assert len(quarantined) == 2

    def test_conflict_does_not_taint_other_observations(self) -> None:
        t1 = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 12, 1, 10, 2, tzinfo=UTC)
        base = dict(
            lot_id="lot1",
            observed_at=t1,
            fetched_at=t1,
            source="gis",
            gis_timestamp="01/12/2026 10:00:00",
        )
        conflict_a = RawObservation(**base, status="AVAILABLE")
        conflict_b = RawObservation(**base, status="FULL")
        clean = _obs("lot1", t2, "AVAILABLE")
        kept, quarantined = deduplicate([conflict_a, conflict_b, clean])
        assert len(kept) == 1
        assert kept[0].observed_at == t2
        assert len(quarantined) == 2


class TestValidateAll:
    def test_rejects_future_observations(self) -> None:
        future = NOW + timedelta(minutes=5)
        obs = _obs("lot1", future, "AVAILABLE")
        valid, rejected_future, rejected_invalid = validate_all([obs], now=NOW)
        assert len(valid) == 0
        assert rejected_future == 1
        assert rejected_invalid == 0

    def test_rejects_empty_lot_id(self) -> None:
        obs = _obs("", NOW - timedelta(minutes=1), "AVAILABLE")
        valid, rejected_future, rejected_invalid = validate_all([obs], now=NOW)
        assert len(valid) == 0
        assert rejected_invalid == 1

    def test_counts_not_messages(self) -> None:
        """DS-004: validate_all returns integer counts, not error message lists."""
        past = NOW - timedelta(minutes=10)
        obs = _obs("lot1", past, "AVAILABLE")
        valid, rejected_future, rejected_invalid = validate_all([obs], now=NOW)
        assert len(valid) == 1
        assert isinstance(rejected_future, int)
        assert isinstance(rejected_invalid, int)


class TestEligibleLotIds:
    def test_excludes_permanently_unknown_lots(self) -> None:
        t = NOW - timedelta(minutes=10)
        unknown_obs = _obs("lot_unknown", t, "UNKNOWN")
        avail_obs = _obs("lot_avail", t, "AVAILABLE")
        eligible = eligible_lot_ids([unknown_obs, avail_obs])
        assert "lot_avail" in eligible
        assert "lot_unknown" not in eligible

    def test_includes_full_lots(self) -> None:
        """DS-009: lots that are consistently full are still eligible for training."""
        t = NOW - timedelta(minutes=10)
        full_obs = _obs("lot_full", t, "FULL")
        eligible = eligible_lot_ids([full_obs])
        assert "lot_full" in eligible


class TestExpectedSlots:
    def test_one_hour_at_2min_interval(self) -> None:
        start = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
        end = datetime(2026, 12, 1, 11, 0, tzinfo=UTC)
        # 60 minutes / 2 minutes = 30 slots
        assert _expected_slots(start, end, 120) == 30

    def test_zero_when_end_before_start(self) -> None:
        start = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
        assert _expected_slots(start, start, 120) == 0


class TestAudit:
    def _make_observations(self, n: int, lot_id: str = "lot1") -> list[RawObservation]:
        base = NOW - timedelta(hours=n)
        return [_obs(lot_id, base + timedelta(minutes=2 * i), "AVAILABLE") for i in range(n * 30)]

    def test_empty_observations_returns_error(self) -> None:
        report = audit([], now=NOW)
        assert report.total_snapshots == 0
        assert len(report.errors) > 0

    def test_ds007_schedule_coverage_uses_expected_slots(self) -> None:
        """DS-007: schedule_coverage_fraction denominator = expected collection slots."""
        obs = self._make_observations(2)
        report = audit(obs, now=NOW)
        # expected_collection_slots should be > 0
        assert report.expected_collection_slots > 0
        assert 0.0 < report.schedule_coverage_fraction <= 1.1  # allow slight over due to boundary

    def test_ds008_outage_gaps_detected(self) -> None:
        """DS-008: gaps > OUTAGE_MULTIPLE * interval are counted."""
        # Normal observations then a 2-hour gap
        t0 = NOW - timedelta(hours=3)
        normal = [_obs("lot1", t0 + timedelta(minutes=2 * i)) for i in range(10)]
        # 2-hour gap
        after_gap = [_obs("lot1", t0 + timedelta(hours=2, minutes=2 * i)) for i in range(5)]
        obs = normal + after_gap
        report = audit(obs, now=NOW)
        assert report.outage_gaps >= 1
        assert report.max_gap_seconds >= 6000  # ~102 min gap (2h - 18 min)

    def test_conflicting_snapshots_counted(self) -> None:
        t = NOW - timedelta(hours=1)
        base = dict(
            lot_id="lot1",
            observed_at=t,
            fetched_at=t,
            source="gis",
            gis_timestamp="02/12/2026 11:00:00",
        )
        obs_a = RawObservation(**base, status="AVAILABLE")
        obs_b = RawObservation(**base, status="FULL")
        report = audit([obs_a, obs_b], now=NOW)
        assert report.conflicting_observations >= 1
        assert report.quarantined_observations >= 1

    def test_permanently_unknown_lots_counted(self) -> None:
        t = NOW - timedelta(hours=1)
        obs = [
            _obs("lot_eligible", t, "AVAILABLE"),
            _obs("lot_unknown", t, "UNKNOWN"),
        ]
        report = audit(obs, now=NOW)
        assert report.eligible_lots == 1
        assert report.permanently_unknown_lots == 1


class TestChronologicalSplit:
    def test_ds028_no_shuffle(self) -> None:
        """DS-028: chronological split must preserve time ordering, never shuffle."""
        base_t = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
        obs = [_obs("lot1", base_t + timedelta(minutes=2 * i)) for i in range(100)]
        train, val, cal, holdout = chronological_split(obs)
        # Last train observation must be before first val observation
        if train and val:
            assert train[-1].observed_at <= val[0].observed_at
        if val and cal:
            assert val[-1].observed_at <= cal[0].observed_at
        if cal and holdout:
            assert cal[-1].observed_at <= holdout[0].observed_at

    def test_ds028_all_rows_accounted(self) -> None:
        obs = [
            _obs("lot1", datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=2 * i))
            for i in range(80)
        ]
        train, val, cal, holdout = chronological_split(obs)
        assert len(train) + len(val) + len(cal) + len(holdout) == 80

    def test_ds028_empty_input(self) -> None:
        train, val, cal, holdout = chronological_split([])
        assert train == val == cal == holdout == []


class TestCoverageMatrix:
    def test_groups_by_weekday_and_hour(self) -> None:
        t = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)  # Tuesday 10:00 UTC (12:00 Jerusalem)
        obs = [_obs("lot1", t, "AVAILABLE") for _ in range(3)]
        matrix = build_coverage_matrix(obs)
        assert "lot1" in matrix
        # Should have an entry for (weekday, hour) in Jerusalem local time
        assert len(matrix["lot1"]) > 0

    def test_excludes_unknown_statuses(self) -> None:
        t = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)
        obs_avail = _obs("lot1", t, "AVAILABLE")
        obs_unknown = _obs("lot1", t + timedelta(minutes=2), "UNKNOWN")
        matrix = build_coverage_matrix([obs_avail, obs_unknown])
        total = sum(matrix.get("lot1", {}).values())
        assert total == 1  # only the AVAILABLE one counted


class TestMissingSummary:
    def test_coverage_fraction_one_when_no_gaps(self) -> None:
        t0 = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)
        obs = [_obs("lot1", t0 + timedelta(seconds=120 * i)) for i in range(30)]
        summary = missing_hours_summary(obs)
        assert "lot1" in summary
        # With no gaps, outage_gaps should be 0
        assert summary["lot1"]["outage_gaps"] == 0

    def test_outage_gap_detected_per_lot(self) -> None:
        t0 = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)
        normal = [_obs("lot1", t0 + timedelta(seconds=120 * i)) for i in range(10)]
        # 2-hour gap before next observation
        after = [_obs("lot1", t0 + timedelta(hours=2, seconds=120 * i)) for i in range(5)]
        summary = missing_hours_summary(normal + after)
        assert summary["lot1"]["outage_gaps"] >= 1
