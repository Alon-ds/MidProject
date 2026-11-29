# Just4Park

Smart-parking platform for Tel Aviv (MVP). See [docs/deployment.md](docs/deployment.md) for
production deployment and [docs/aws-setup.md](docs/aws-setup.md) for the AWS setup.

## Running locally / demo

```bash
cp .env.example .env                      # sets ENV=dev (enables /auth/dev-login)
docker compose up -d postgres             # or use a local Postgres 16 with pgvector + btree_gist
python -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/alembic upgrade head
.venv/bin/python -m scripts.seed_lots     # public lots + occupancy stats (GIS, else bundled sample)
.venv/bin/python -m scripts.seed_demo     # demo users, listings, bookings, routines (idempotent)
.venv/bin/python -m services.ai_service.rag.indexer docs/rag   # RAG index (hashing embedder; set VOYAGE_API_KEY for Voyage embeddings)

# one terminal each (or `docker compose up`)
.venv/bin/uvicorn services.user_service.main:app --port 8001
.venv/bin/uvicorn services.public_lots_service.main:app --port 8002
.venv/bin/uvicorn services.marketplace_service.main:app --port 8003
.venv/bin/uvicorn services.ai_service.main:app --port 8004

cd frontend && npm install && npm run dev  # http://localhost:5173
```

`ENV` defaults to `prod` (fail closed): without `ENV=dev` in `.env` the services refuse to start
with the dev JWT secret, and `/auth/dev-login` is disabled.

Demo logins (dev-login, no Google needed): `driver@demo.just4park` (has routines),
`host@demo.just4park` (owns 3 listings), `both@demo.just4park` (driver and host, owns 2 listings).

## Gate camera demo (cv-edge-service)

A camera at a lot's gate counts cars crossing a virtual line with YOLO: a car entering takes a
spot, a car leaving frees one. For the MVP a video file stands in for the camera. Design:
[docs/superpowers/specs/2026-11-29-cv-gate-occupancy-design.md](docs/superpowers/specs/2026-11-29-cv-gate-occupancy-design.md).

```bash
.venv/bin/pip install -e '.[dev,cv]'      # ultralytics + torch (CPU is fine)
.venv/bin/python -m scripts.fetch_cv_sample   # demo clip (CC BY 4.0) -> data/cv_sample/
.venv/bin/uvicorn services.cv_edge_service.main:app --port 8006 --workers 1
```

or `docker compose up cv-edge-service` (Dockerfile.cv bakes in the weights and the clip). Then,
logged in as a host, open **מצלמת שער** (`/host/camera`): pick a lot, set its capacity and turn
counting on, choose the sample (or upload a video), draw the gate line on the first frame, and
press **הרץ הדגמה**. The free-spot count, the processed frame and the event log update live, and
the lot's card in search shows "X מתוך Y (ספירת מצלמה)". The YOLO weights (`yolov8n.pt`) are
downloaded by ultralytics on first use. Note that ultralytics is AGPL-3.0 licensed.

Tests: `.venv/bin/pytest -q` (needs Postgres at `TEST_DATABASE_URL`, default
`just4park_test`). End-to-end flows live in `tests/integration/` (marker `integration`).
