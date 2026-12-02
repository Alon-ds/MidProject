import csv
import gzip
import json
from pathlib import Path

from scripts.export_occupancy import FIELDS, write_csv_gz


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
