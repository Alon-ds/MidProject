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
.venv/bin/uvicorn services.appeals_service.main:app --port 8005

cd frontend && npm install && npm run dev  # http://localhost:5173
```

`ENV` defaults to `prod` (fail closed): without `ENV=dev` in `.env` the services refuse to start
with the dev JWT secret, and `/auth/dev-login` is disabled.

Demo logins (dev-login, no Google needed): `driver@demo.just4park` (has routines),
`host@demo.just4park` (owns 3 listings), `both@demo.just4park` (driver and host, owns 2 listings).

Tests: `.venv/bin/pytest -q` (needs Postgres at `TEST_DATABASE_URL`, default
`just4park_test`). End-to-end flows live in `tests/integration/` (marker `integration`).

## Parking-ticket appeals (ערור דוחות חניה)

`/appeals` in the app: upload a photo or PDF of a ticket, review the fields the vision model read
(uncertain ones are marked), pick a ground and describe what happened, then edit and approve the
letter. **Just4Park never submits for you.** After approval you download an autofill file and run,
on your own computer:

```bash
pip install playwright && playwright install chromium   # once
python scripts/appeal_autofill.py appeal-<id>.json
```

A normal browser window opens on the demo form (or the real Tel Aviv page), fills what it can by
field label, shows a side panel with every value to copy, and never presses "send". You read the
form, tick the declarations and press send yourself, then enter the confirmation number back in
Just4Park. Rules live in `services/appeals_service/rules/*.md` (sample content, verify before use).
Ticket files are encrypted at rest (`APPEALS_FILE_KEY`) and purged after 90 days
(`python -m scripts.purge_appeal_files`, a daily systemd timer in production).
