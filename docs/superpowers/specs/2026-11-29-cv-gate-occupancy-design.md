# Gate-camera occupancy (CV) — design

**Goal.** A camera at a parking lot's gate counts cars entering and leaving with YOLO and keeps
the lot's occupancy current: 100 spots, a car enters, 99 free; it leaves, 100 again.
MVP: a video file stands in for the camera, run from a host page in the web app.

**Non-goals.** Real camera deployment, licence-plate or face recognition (counting only; frames
are not stored, only the latest annotated preview is kept in memory during a run),
multi-camera synchronisation.

## Split

```
React /host/camera ──JWT──> cv-edge-service :8006 ──X-Internal-Key──> public-lots-service :8002
   upload video, draw line       YOLO + ByteTrack, gate-line           count per lot, snapshots,
   run, poll run + frame          crossing, debounce, events            lot status
```

* **cv-edge-service** (new, `services/cv_edge_service/`): runs inference, turns tracks into
  `entered` / `exited` events, posts them. Owns no tables. Separate image (`Dockerfile.cv`)
  because torch is large and the other services do not need it.
* **public-lots-service** (extended): already owns `PublicLot` and `OccupancySnapshot`, so the
  count lives there. Keeping the count next to the snapshots means search, ranking and the AI
  agent see camera data with no change.

## public-lots-service

* `public_lots`: `cv_enabled` (bool), `capacity`, `occupied_count`.
  `occupancy_snapshots.free_spots`. New table `gate_events` (id = sender's `event_id`).
  Migration `c3d4e5f6a7b8`.
* `PUT /v1/lots/{id}/gate` (role `host`): `{capacity, occupied, cv_enabled}` — turns counting on
  and sets the starting count.
* `POST /v1/lots/{id}/events` (`X-Internal-Key`, like `/ingest`):
  `{event_id, type: entered|exited, timestamp, confidence}`. One atomic
  `UPDATE … SET occupied_count = least(capacity, greatest(0, occupied_count ± 1)) RETURNING`,
  then the event row with `ON CONFLICT DO NOTHING`; a duplicate `event_id` rolls back, so
  retries count once. Status: FULL at capacity, LIMITED from 90% occupied, else AVAILABLE.
  Each event writes a `cv` snapshot with `free_spots`; `LotOut` gains `capacity`, `free_spots`.
* The GIS poll still refreshes a counted lot's name, location and tariffs but no longer writes
  its status or a snapshot (the camera wins).
* A lot without counting answers `409 CV_NOT_ENABLED`.

## cv-edge-service

* `gate.py` (pure, unit-tested with mock detections): a `GateLine` segment in normalised
  coordinates; moving from its right-hand side to its left-hand side is an entry (`invert` flips
  it). `GateCounter` debounces: confidence threshold (0.4), dead band around the line (2% of the
  frame), the new side must hold for 2 processed frames, a 2 s per-track cooldown (an event in
  the cooldown waits and is emitted only if the car stays), the crossing must fall within the
  segment, vehicle classes only (COCO car, motorcycle, bus, truck), a track first seen past the
  line is never counted.
* `detector.py`: `YoloDetector` = ultralytics YOLOv8n pretrained on COCO + ByteTrack
  (`model.track(persist=True)`); one instance per run. Behind a `Detector` protocol so tests use
  a scripted detector.
* `runs.py`: a run decodes the video with OpenCV (in a worker thread), paced to real time for the
  live demo, posts each event via `LotsClient` (3 retries, same `event_id`), and keeps progress,
  counts, the last 50 events and the latest annotated JPEG in memory. One process
  (`--workers 1`), at most 2 concurrent runs.
* API (role `host`, own videos and runs only): `GET/POST /v1/cv/videos`,
  `GET /v1/cv/videos/{id}/preview`, `POST /v1/cv/runs`, `GET /v1/cv/runs/{id}`,
  `GET /v1/cv/runs/{id}/frame`, `POST /v1/cv/runs/{id}/stop`. Uploads go to `CV_VIDEO_DIR`
  (≤ 100 MB, must decode). The sample clip (`scripts/fetch_cv_sample.py`, Intel
  `car-detection.mp4`, CC BY 4.0) is listed for every host as `sample`.

## Frontend

`/host/camera` (localized gate-camera navigation, hosts only): (1) pick a lot, capacity and current
count, enable; (2) pick the sample or upload; (3) click two points on the first frame to set the
gate line, arrow shows the entry direction, "flip" button; run → big free-spot counter, status
badge, entered/exited, progress, live annotated frame, event log (polling every 0.7 s). Search
lot cards show the counted free spots and capacity for camera-enabled lots.

## Tests

* `tests/cv_edge_service/test_gate.py`: direction (both ways, invert, line orientation,
  vertical), independence of tracks, jitter, single-frame flicker, bounce within cooldown,
  confidence, classes, untracked boxes, outside the segment, first-seen-past-the-line, pruning.
* `tests/cv_edge_service/test_demo_run.py`: end to end with a tiny mp4 written by OpenCV at test
  time and a scripted detector: upload → preview → run → lot count 100 → 99 through the real
  public-lots app on the test DB; failure on a lot without counting; stop; upload validation;
  privacy between hosts.
* `tests/public_lots_service/test_gate_events.py`: counting, status, clamping, idempotency,
  snapshots, auth, GIS poll precedence.
* `tests/cv_edge_service/test_yolo_sample.py` (marker `yolo`): the real model on the sample clip;
  skipped unless ultralytics and the clip are present.

## Known limits / next

* A quiet lot gets no new snapshot, so after 60 minutes without traffic search falls back to the
  forecast. Next: a camera heartbeat endpoint that refreshes the snapshot.
* A tracker ID switch exactly at the line can miss a car; drift is fixed by re-entering the
  current count in step 1. Next: periodic recount from a wide-angle frame.
* Not wired into the EC2 systemd deploy yet (torch on the instance); runs via Docker compose or
  uvicorn. nginx already routes `/api/cv/`.
