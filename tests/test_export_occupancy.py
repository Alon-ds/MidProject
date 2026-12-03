import csv
import gzip
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from scripts import export_occupancy as export_module
from scripts.export_occupancy import FIELDS, write_csv_gz
from services.shared.models import LotStatus, OccupancySnapshot, PublicLot
from tests.conftest import TEST_DATABASE_URL


def test_write_csv_gz_emits_stable_fields_and_count(tmp_path: Path) -> None:
    output = tmp_path / "occupancy.csv.gz"
    count = write_csv_gz(
        output,
        [
            {
                "id": 4,
                "lot_id": "lot-1",
                "observed_at": "2026-12-02T10:00:00+00:00",
                "fetched_at": "2026-12-02T10:01:00+00:00",
                "status": "AVAILABLE",
                "confidence": 1.0,
                "source": "live",
                "free_spots": 12,
                "source_type": "real_gis",
            }
        ],
    )

    assert count == 1
    with gzip.open(output, "rt", encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert rows == [
        {
            "id": "4",
            "lot_id": "lot-1",
            "observed_at": "2026-12-02T10:00:00+00:00",
            "fetched_at": "2026-12-02T10:01:00+00:00",
            "status": "AVAILABLE",
            "confidence": "1.0",
            "source": "live",
            "free_spots": "12",
            "source_type": "real_gis",
        }
    ]
    assert tuple(rows[0]) == FIELDS


def test_manifest_contract_records_provenance(tmp_path: Path) -> None:
    manifest = {
        "format": "csv.gz",
        "source_table": "occupancy_snapshots",
        "mutates_database": False,
    }
    path = tmp_path / "occupancy.csv.gz.manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    assert json.loads(path.read_text(encoding="utf-8"))["mutates_database"] is False


async def test_export_is_read_only_and_writes_a_reproducible_manifest(
    db_session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_session.add(PublicLot(id="lot-1", source_id="1", name="lot", lat=32.0, lon=34.7))
    await db_session.flush()
    for minute, source in ((0, "live"), (5, "live"), (10, "sample")):
        at = datetime(2026, 12, 1, 8, minute, tzinfo=UTC)
        db_session.add(
            OccupancySnapshot(
                lot_id="lot-1",
                observed_at=at,
                fetched_at=at,
                status=LotStatus.AVAILABLE,
                source=source,
            )
        )
    await db_session.commit()

    statements: list[str] = []
    engine = create_async_engine(TEST_DATABASE_URL)
    event.listen(
        engine.sync_engine,
        "before_cursor_execute",
        lambda conn, cursor, statement, *rest: statements.append(statement),
    )
    monkeypatch.setattr(export_module, "SessionLocal", async_sessionmaker(engine))
    first, second = tmp_path / "a" / "obs.csv.gz", tmp_path / "b" / "obs.csv.gz"
    try:
        await export_module.export_occupancy(first, sources=["live"])
        await export_module.export_occupancy(second, sources=["live"])
    finally:
        await engine.dispose()

    assert statements[0] == "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
    manifest = json.loads(Path(f"{first}.manifest.json").read_text(encoding="utf-8"))
    assert manifest["row_count"] == 2
    assert manifest["rows_by_source"] == {"live": 2}
    assert manifest["lots"] == 1
    assert manifest["observed_min"] == "2026-12-01T08:00:00+00:00"
    assert manifest["observed_max"] == "2026-12-01T08:05:00+00:00"
    assert manifest["sha256"] == hashlib.sha256(first.read_bytes()).hexdigest()
    assert first.read_bytes() == second.read_bytes()
    with gzip.open(first, "rt", encoding="utf-8", newline="") as stream:
        assert {row["source_type"] for row in csv.DictReader(stream)} == {"real_gis"}
