"""End to end: upload a tiny video, run it against a lot, and watch the lot's count move.

The cv-edge-service and the public-lots-service both run in-process on the test database;
only YOLO is replaced by a scripted detector, so OpenCV really decodes the uploaded file.
"""

from collections.abc import AsyncGenerator, Awaitable, Callable
from pathlib import Path

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from services.cv_edge_service import main as cv_main
from services.cv_edge_service.lots_client import LotsClient
from services.cv_edge_service.runs import RunManager
from services.public_lots_service.main import app as lots_app
from services.shared.config import settings
from services.shared.models import User
from tests.cv_edge_service.conftest import SIZE, ScriptedDetector, write_tiny_video
from tests.public_lots_service.conftest import add_lot

pytest.importorskip("cv2")

KEY = "edge-key"
LINE = {"x1": 0.0, "y1": 0.5, "x2": 1.0, "y2": 0.5}


@pytest.fixture
def detectors() -> list[ScriptedDetector]:
    return []


@pytest.fixture
async def cv_app(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    async_client: Callable[..., httpx.AsyncClient],
    detectors: list[ScriptedDetector],
) -> AsyncGenerator[None]:
    monkeypatch.setattr(settings, "INTERNAL_API_KEY", KEY)
    monkeypatch.setattr(settings, "CV_VIDEO_DIR", str(tmp_path / "videos"))
    monkeypatch.setattr(settings, "CV_SAMPLE_VIDEO", str(tmp_path / "no-sample.mp4"))
    async_client(lots_app)  # point the lots app at the test session

    def factory() -> ScriptedDetector:
        detectors.append(ScriptedDetector())
        return detectors[-1]

    lots = LotsClient("http://lots", KEY, transport=httpx.ASGITransport(app=lots_app))
    cv_main.configure(cv_main.app, lots=lots, detector_factory=factory)
    yield
    await cv_main.app.state.runs.shutdown()
    await lots.aclose()
    del cv_main.app.state.runs


@pytest.fixture
async def host(make_user: Callable[..., Awaitable[User]]) -> User:
    return await make_user(roles=["driver", "host"])


@pytest.fixture
async def cv(
    cv_app: None, host: User, authed_client_factory: Callable[..., httpx.AsyncClient]
) -> AsyncGenerator[httpx.AsyncClient]:
    async with authed_client_factory(cv_main.app, host) as client:
        yield client


@pytest.fixture
async def lots(
    cv_app: None, host: User, authed_client_factory: Callable[..., httpx.AsyncClient]
) -> AsyncGenerator[httpx.AsyncClient]:
    async with authed_client_factory(lots_app, host) as client:
        yield client


async def add_operator_lot(
    db_session: AsyncSession, host: User, lot_id: str
) -> None:
    lot = await add_lot(db_session, lot_id, 32.0853, 34.7818)
    lot.gate_operator_id = host.id
    await db_session.commit()


async def upload(cv: httpx.AsyncClient, path: Path) -> dict:
    with path.open("rb") as f:
        r = await cv.post("/v1/cv/videos", files={"file": (path.name, f, "video/mp4")})
    assert r.status_code == 201, r.text
    return r.json()


async def run_to_end(cv: httpx.AsyncClient, body: dict) -> dict:
    r = await cv.post("/v1/cv/runs", json=body)
    assert r.status_code == 202, r.text
    runs: RunManager = cv_main.app.state.runs
    await runs.wait(r.json()["id"])
    return (await cv.get(f"/v1/cv/runs/{r.json()['id']}")).json()


async def test_video_run_updates_the_lot_count(
    cv: httpx.AsyncClient,
    lots: httpx.AsyncClient,
    db_session: AsyncSession,
    tmp_path: Path,
    detectors: list[ScriptedDetector],
    host: User,
):
    await add_operator_lot(db_session, host, "gate")
    r = await lots.put("/v1/lots/gate/gate", json={"capacity": 100, "occupied": 0})
    assert r.json()["free_spots"] == 100

    video = await upload(cv, write_tiny_video(tmp_path / "gate.mp4"))
    assert video["is_sample"] is False and video["duration_s"] == pytest.approx(1.0)
    listed = (await cv.get("/v1/cv/videos")).json()
    assert [v["id"] for v in listed] == [video["id"]]

    preview = await cv.get(f"/v1/cv/videos/{video['id']}/preview")
    assert preview.status_code == 200 and preview.content[:2] == b"\xff\xd8"  # JPEG

    run = await run_to_end(
        cv, {"video_id": video["id"], "lot_id": "gate", "line": LINE, "realtime": False}
    )
    assert run["status"] == "done", run
    assert run["frames_done"] == run["frames_total"] == 30
    assert (run["entered"], run["exited"]) == (2, 1)
    assert run["occupancy"]["free_spots"] == 99 and run["occupancy"]["occupied"] == 1
    assert [e["type"] for e in run["events"]] == ["exited", "entered", "entered"]
    assert [e["free_spots"] for e in run["events"]] == [99, 98, 99]
    # every decoded frame reached the detector at the video's real size
    assert detectors[0].shapes == {(SIZE[1], SIZE[0], 3)}

    lot = (await lots.get("/v1/lots/gate")).json()
    assert lot["free_spots"] == 99 and lot["capacity"] == 100 and lot["status"] == "AVAILABLE"

    frame = await cv.get(f"/v1/cv/runs/{run['id']}/frame")
    assert frame.status_code == 200 and frame.headers["content-type"] == "image/jpeg"


async def test_run_against_a_lot_without_a_camera_fails_clearly(
    cv: httpx.AsyncClient, db_session: AsyncSession, tmp_path: Path, host: User
):
    await add_operator_lot(db_session, host, "plain")
    video = await upload(cv, write_tiny_video(tmp_path / "gate.mp4"))
    run = await run_to_end(
        cv, {"video_id": video["id"], "lot_id": "plain", "line": LINE, "realtime": False}
    )
    assert run["status"] == "failed" and run["error"] == "CV_NOT_ENABLED"


async def test_stop_ends_a_run(
    cv: httpx.AsyncClient, lots: httpx.AsyncClient, db_session, tmp_path, host: User
):
    await add_operator_lot(db_session, host, "gate")
    await lots.put("/v1/lots/gate/gate", json={"capacity": 10})
    video = await upload(cv, write_tiny_video(tmp_path / "gate.mp4"))
    r = await cv.post(
        "/v1/cv/runs", json={"video_id": video["id"], "lot_id": "gate", "line": LINE}
    )  # realtime: about a second of video
    stopped = await cv.post(f"/v1/cv/runs/{r.json()['id']}/stop")
    assert stopped.status_code == 200
    await cv_main.app.state.runs.wait(r.json()["id"])
    run = (await cv.get(f"/v1/cv/runs/{r.json()['id']}")).json()
    assert run["status"] == "stopped" and run["frames_done"] < 30


async def test_rejects_files_that_are_not_videos(cv: httpx.AsyncClient, tmp_path: Path):
    junk = tmp_path / "x.mp4"
    junk.write_bytes(b"not a video")
    with junk.open("rb") as f:
        r = await cv.post("/v1/cv/videos", files={"file": ("x.mp4", f, "video/mp4")})
    assert r.status_code == 422
    r = await cv.post("/v1/cv/videos", files={"file": ("x.exe", b"MZ", "application/x-msdownload")})
    assert r.status_code == 422
    assert list((tmp_path / "videos").glob("*")) == []


async def test_upload_size_limit(
    cv: httpx.AsyncClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cv_main.app.state.video_store.max_bytes = 10
    path = write_tiny_video(tmp_path / "gate.mp4")
    with path.open("rb") as f:
        r = await cv.post("/v1/cv/videos", files={"file": (path.name, f, "video/mp4")})
    assert r.status_code == 413


async def test_bad_gate_line_is_rejected(cv: httpx.AsyncClient, tmp_path: Path):
    video = await upload(cv, write_tiny_video(tmp_path / "gate.mp4"))
    same = {"x1": 0.5, "y1": 0.5, "x2": 0.5, "y2": 0.5}
    r = await cv.post("/v1/cv/runs", json={"video_id": video["id"], "lot_id": "x", "line": same})
    assert r.status_code == 422
    r = await cv.post("/v1/cv/runs", json={"video_id": "nope", "lot_id": "x", "line": LINE})
    assert r.status_code == 404


async def test_videos_and_runs_are_private_to_their_host(
    cv: httpx.AsyncClient,
    cv_app: None,
    tmp_path: Path,
    make_user: Callable[..., Awaitable[User]],
    authed_client_factory: Callable[..., httpx.AsyncClient],
    db_session: AsyncSession,
    host: User,
):
    await add_operator_lot(db_session, host, "plain")
    video = await upload(cv, write_tiny_video(tmp_path / "gate.mp4"))
    run = await run_to_end(
        cv, {"video_id": video["id"], "lot_id": "plain", "line": LINE, "realtime": False}
    )
    other = await make_user(roles=["driver", "host"])
    async with authed_client_factory(cv_main.app, other) as them:
        assert (await them.get("/v1/cv/videos")).json() == []
        assert (await them.get(f"/v1/cv/videos/{video['id']}/preview")).status_code == 404
        assert (await them.get(f"/v1/cv/runs/{run['id']}")).status_code == 404
    driver = await make_user()
    async with authed_client_factory(cv_main.app, driver) as d:
        assert (await d.get("/v1/cv/videos")).status_code == 403


async def test_other_host_cannot_start_camera_run_on_unassigned_lot(
    cv: httpx.AsyncClient,
    db_session: AsyncSession,
    tmp_path: Path,
    make_user: Callable[..., Awaitable[User]],
) -> None:
    another_host = await make_user(roles=["driver", "host"])
    await add_operator_lot(db_session, another_host, "other-gate")
    video = await upload(cv, write_tiny_video(tmp_path / "gate.mp4"))

    denied = await cv.post(
        "/v1/cv/runs",
        json={"video_id": video["id"], "lot_id": "other-gate", "line": LINE},
    )
    assert denied.status_code == 403
    assert cv_main.app.state.runs.active() == 0
