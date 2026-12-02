"""Run from repository root: python -m scripts.probe_prediction_sources."""

import json
from datetime import UTC, datetime

import httpx

from services.prediction_service.collector import probe_all

if __name__ == "__main__":
    with httpx.Client(timeout=5, follow_redirects=False) as client:
        print(json.dumps(probe_all(client, datetime.now(UTC).year), indent=2))
