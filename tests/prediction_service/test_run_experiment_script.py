"""CX-R24/R27: the offline experiment runner binds results to the input file."""

import gzip
import hashlib
from pathlib import Path

from scripts.run_prediction_experiment import run_file
from services.prediction_service.synthetic import generate_research_dataset


def test_report_records_input_file_and_all_horizons(tmp_path: Path) -> None:
    df, _ = generate_research_dataset(seed=3, n_days=4, n_lots=3, interval_seconds=300)
    path = tmp_path / "observations.csv.gz"
    with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
        df.to_csv(stream, index=False)

    report = run_file(path, issue_stride_minutes=15)

    assert report["input"]["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert report["input"]["rows"] == len(df)
    assert [r["horizon_minutes"] for r in report["horizons"]] == [15, 30, 60, 120]
    assert all(r["synthetic_only"] for r in report["horizons"])
    assert report["production_activation"] is False
