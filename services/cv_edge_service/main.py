from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from services.cv_edge_service.detector import Detector, YoloDetector
from services.cv_edge_service.lots_client import LotsClient
from services.cv_edge_service.routes import cv
from services.cv_edge_service.runs import DetectorFactory, RunManager
from services.cv_edge_service.storage import VideoStore
from services.shared.config import check_production_settings, settings
from services.shared.errors import register_error_handlers

check_production_settings()


def yolo_detector() -> Detector:
    return YoloDetector(settings.CV_MODEL, confidence=settings.YOLO_CONFIDENCE)


def configure(
    app: FastAPI,
    *,
    lots: LotsClient | None = None,
    detector_factory: DetectorFactory | None = None,
) -> None:
    """Wire the video store and run manager (tests pass a fake lots transport / detector)."""
    app.state.video_store = VideoStore(
        Path(settings.CV_VIDEO_DIR),
        max_bytes=settings.CV_MAX_UPLOAD_MB * 1024 * 1024,
        sample=Path(settings.CV_SAMPLE_VIDEO),
    )
    app.state.runs = RunManager(
        lots or LotsClient(settings.PUBLIC_LOTS_SERVICE_URL, settings.INTERNAL_API_KEY),
        detector_factory or yolo_detector,
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    if not hasattr(app.state, "runs"):
        configure(app)
    yield
    runs: RunManager = app.state.runs
    await runs.shutdown()
    await runs.lots.aclose()


app = FastAPI(title="cv-edge-service", lifespan=lifespan)
register_error_handlers(app)
app.include_router(cv.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "cv-edge-service"}
