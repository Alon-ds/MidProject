"""Vehicle detection + tracking. The YOLO import is lazy: only the real detector needs torch."""

from typing import Any, Protocol

from services.cv_edge_service.gate import VEHICLE_CLASSES, Detection


class Detector(Protocol):
    """Detects and tracks vehicles; ``track`` is called once per processed frame, in order."""

    def track(self, frame: Any) -> list[Detection]: ...


class YoloDetector:
    """Pretrained COCO YOLO (ultralytics) with its ByteTrack tracker. One instance per video:
    the tracker keeps state between frames."""

    def __init__(
        self,
        model: str,
        *,
        confidence: float = 0.25,
        imgsz: int = 640,
        classes: list[int] | None = None,
    ) -> None:
        from ultralytics import YOLO  # heavy (torch); only the cv extra installs it

        self._model: Any = YOLO(model)
        self._classes = classes or list(VEHICLE_CLASSES)
        self._confidence = confidence
        self._imgsz = imgsz

    def track(self, frame: Any) -> list[Detection]:
        result: Any = self._model.track(
            frame,
            persist=True,
            classes=self._classes,
            conf=self._confidence,
            imgsz=self._imgsz,
            tracker="bytetrack.yaml",
            verbose=False,
        )[0]
        boxes: Any = result.boxes
        if boxes is None or boxes.id is None:
            return []
        ids = boxes.id.int().cpu().tolist()
        classes = boxes.cls.int().cpu().tolist()
        confs = boxes.conf.cpu().tolist()
        coords = boxes.xyxyn.cpu().tolist()
        return [
            Detection(track_id=i, cls=c, confidence=float(p), box=tuple(b))  # type: ignore[arg-type]
            for i, c, p, b in zip(ids, classes, confs, coords, strict=True)
        ]
