from pathlib import Path

import pytest

from services.cv_edge_service.gate import Detection

FRAMES = 30
SIZE = (64, 48)


def write_tiny_video(path: Path, frames: int = FRAMES, fps: float = 30.0) -> Path:
    """A real (tiny) mp4: a box moving up the frame, decoded by OpenCV like any upload."""
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    w, h = SIZE
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    assert writer.isOpened()
    for i in range(frames):
        img = np.zeros((h, w, 3), dtype=np.uint8)
        y = int(h - 1 - (i % 10) * h / 10)
        cv2.rectangle(img, (20, max(y - 8, 0)), (44, y), (255, 255, 255), -1)
        writer.write(img)
    writer.release()
    return path


class ScriptedDetector:
    """Stands in for YOLO: replays a script of tracked detections, one entry per frame.

    Frames 0-9 car 1 drives up (enters), 10-19 car 2 drives up (enters),
    20-29 car 3 drives down (exits).
    """

    def __init__(self) -> None:
        self.calls = 0
        self.shapes: set[tuple[int, ...]] = set()

    def track(self, frame) -> list[Detection]:  # type: ignore[no-untyped-def]
        self.shapes.add(tuple(frame.shape))
        i = self.calls
        self.calls += 1
        step = i % 10
        track_id = i // 10 + 1
        y = 0.95 - step * 0.09 if track_id < 3 else 0.05 + step * 0.09
        return [Detection(track_id, 2, 0.88, (0.4, y - 0.05, 0.6, y + 0.05))]
