"""The real model on the sample clip. Needs the cv extra (ultralytics + torch), the sample video
(scripts/fetch_cv_sample.py) and the YOLO weights, so it is skipped in CI."""

import asyncio
from pathlib import Path

import pytest

from services.cv_edge_service.gate import GateCounter, GateLine, Point
from services.cv_edge_service.runs import Run, process_video
from services.shared.config import settings

pytestmark = pytest.mark.yolo


def test_yolo_counts_cars_in_the_sample_video():
    pytest.importorskip("ultralytics")
    sample = Path(settings.CV_SAMPLE_VIDEO)
    if not sample.is_file():
        pytest.skip("sample video missing: run scripts/fetch_cv_sample.py")
    from services.cv_edge_service.detector import YoloDetector

    try:
        detector = YoloDetector(settings.CV_MODEL)
    except Exception as exc:  # weights not on disk and no network
        pytest.skip(f"YOLO weights unavailable: {exc}")
    counter = GateCounter(GateLine(Point(0.0, 0.5), Point(1.0, 0.5)))
    events: list = []

    async def on_event(e) -> None:  # type: ignore[no-untyped-def]
        events.append(e)

    run = Run(id="t", owner_id="t", lot_id="t", video_id="sample", realtime=False)
    asyncio.run(process_video(sample, detector, counter, run, on_event, frame_stride=2))
    assert run.frames_done > 0
    assert events, "expected the sample's traffic to cross the middle line"
