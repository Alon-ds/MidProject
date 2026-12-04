"""Run the offline prediction tournament on an observation CSV and write a JSON report.

The input needs lot_id, observed_at and status (or a binary available column);
Explicit timezone-aware fetched_at timestamps are required for evaluation. Nothing is written to a database
and no model is saved or activated.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import sklearn

from services.prediction_service.tournament import HORIZONS_MINUTES, run_experiment

COLUMNS = {"lot_id", "observed_at", "fetched_at", "status", "available", "source_type"}


def run_file(path: Path, issue_stride_minutes: int | None = 60) -> dict[str, Any]:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    df = pd.read_csv(path, usecols=lambda c: c in COLUMNS, keep_default_na=False)
    if "fetched_at" in df.columns:
        df["fetched_at"] = df["fetched_at"].replace("", None)
    df["observed_at"] = df["observed_at"].replace("", None)
    return {
        "input": {"file_name": path.name, "sha256": digest.hexdigest(), "rows": len(df)},
        "issue_stride_minutes": issue_stride_minutes,
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scikit_learn": sklearn.__version__,
        },
        "horizons": [run_experiment(df, h, issue_stride_minutes) for h in HORIZONS_MINUTES],
        "production_activation": False,
    }


def json_safe(value: Any) -> Any:
    """Replace NaN and infinity (undefined metrics) with null."""
    if isinstance(value, dict):
        return {k: json_safe(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [json_safe(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--issue-stride-minutes", type=int, default=60)
    args = parser.parse_args()
    report = run_file(args.input, args.issue_stride_minutes)
    text = json.dumps(json_safe(report), indent=2, default=float, allow_nan=False)
    args.output.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
