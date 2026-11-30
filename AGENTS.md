# Just4Park agent instructions

All source code, tests, configuration, prompts, and documentation must contain English text only. Localized UI strings may use Unicode escapes. Verify this with a repository-wide Hebrew code-point scan.

Use the relevant repository skill before changing these areas:

- Parking GIS, occupancy, forecasts, database records, or public-lots APIs use `skills/just4park-live-data/SKILL.md`.
- OAuth, JWT, user sessions, roles, or frontend authentication use `skills/just4park-auth-integration/SKILL.md`.

Use FastAPI conventions for API changes and test behavior through normal service entry points. Preserve manual appeal submission and vehicle-counting privacy boundaries.

---

# Shared workflow rules (Claude Code + Codex)

This section exists identically in `AGENTS.md` (read by Codex) and
`CLAUDE.md` (read by Claude Code). Keep both copies identical. If
they drift, `AGENTS.md` wins, and the drift itself is a bug to fix.

## 1. What this repo is

Smart parking platform for Tel Aviv, working MVP. Live public-lot
status from the municipality GIS, a private-spot marketplace, a gate
camera counting cars (YOLO), a parking-fine appeals service, and a
proactive AI agent.

- Backend: Python 3.12, FastAPI, SQLAlchemy (async), Alembic,
  PostgreSQL 16 + pgvector
- Services (ports 8001–8006): user, public-lots, marketplace, ai,
  appeals, cv-edge
- Frontend: React + Vite (`frontend/`, vitest)
- AI: LangGraph agent + RAG, Langfuse, Anthropic
- Infra: Docker Compose, GitHub Actions CI/CD, deploy to EC2
- Tests: 306 pytest functions. Deploy ships exactly the commit CI
  tested — never the moving branch tip.

Default runtime environment is **production**: the system refuses to
start with dev secrets unless a dev environment is set explicitly.
That default is a safety feature. Never weaken it.

## 2. How the two agents work together

- Each agent works **on its own branch**, on its own machine.
  Branch names: `claude/<task>` and `codex/<task>`.
- The agent that wrote the code **never merges its own work** and
  never reviews it.
- Flow: implementer opens a PR → the other agent reviews the whole
  PR with the mutual-review template → implementer fixes → reviewer
  re-checks → only then merge.
- Roles swap on the next task: whoever reviewed last time implements
  next time.
- Muse (Alonzo) coordinates through GitHub: reads PRs, summarises
  what needs fixing for the other side, and verifies lint/tests are
  green before merge. It cannot run Claude Code or Codex directly.

## 3. Before every push — no exceptions

```bash
ruff format .
ruff check .
```

- Lint is two CI steps, both must pass:
  `ruff check .` and `ruff format --check services tests alembic scripts lambda`
- Ruff config (`pyproject.toml [tool.ruff]`): line-length 100,
  target py312, select E, F, I, UP, B; ignore E501.
- **Lesson from 30.11.2026:** a PR failed format on 22 files, was
  fixed 3 minutes later, but re-running the old CI run kept failing —
  a re-run always re-checks the *original* commit, not the branch
  tip. Never re-run a stale run to "fix" lint; push the fix and let a
  fresh run check the new tip. And run `ruff format` before pushing,
  or add a pre-commit hook that does it automatically.
- Pin dev-tool versions. Ruff and mypy are currently installed
  unpinned in CI and locally, so a future tool release can change
  format rules and break CI with zero code changes. Pin them in the
  dev dependencies (`pyproject.toml [project.optional-dependencies] dev`).

## 4. Tests

- Every logic change ships with tests for exactly the logic it
  changed. That is the established standard in this repo — the
  30.11.2026 PR arrived with new tests for freshness, forecasts
  and auth.
- CI gates, all green before merge: pytest, mypy, frontend vitest,
  ruff check, ruff format check.
- Tests passing while lint fails means the code works but is not
  clean — fix the lint lines, do not argue the code is fine.

## 5. Known watch items — check these in every review

From the deep scan of 30.11.2026 (`deep-scan-2026-11-30.md`):

1. **Forecast rebuild** (`services/public_lots_service/services/forecast_training.py` —
   `refresh_real_stats`, called by `ingest_lots` every poll, ~every
   2 min): reloads 90 days of live occupancy snapshots into memory,
   deletes all forecast rows for those lots and rebuilds them fully.
   The snapshots table has no retention/deletion at all and grows
   every poll. Any change here must move toward incremental builds
   and periodic deletion of snapshots older than the 90-day window.
2. **Lot search** (`services/public_lots_service/routes/lots.py` —
   `search`, `services/.../occupancy_provider.py` — `get_occupancy`):
   loads all city lots into memory, computes distances in code, and
   runs one occupancy query per candidate lot. Works at 94 lots;
   does not scale. Geo math belongs in the DB; occupancy queries
   must be batched.
3. **GIS ingestion** (`services/public_lots_service/services/gis_client.py` —
   `_parse_feature`): raw municipality values go into typed columns
   without conversion — capacity into an int column, tariff text
   fields can receive a raw number. Add defensive int conversion,
   like the decimal conversion already there. A municipality type
   change must degrade gracefully, not fail at the DB layer.
4. **Lot status semantics**: a lot with no live reading now shows as
   *unknown* instead of falling back to the last stored status.
   Deliberate hardening — do not "fix" it back, and do not change it
   silently; it is user-visible.
5. **Auth** (`services/shared/auth.py` — `create_jwt` /
   `require_role`): roles in the token are redundant — roles are
   always read from the DB per request, which is the correct and
   safe behaviour. Do not start trusting the token's role list.
   Token has no issuer/audience fields yet — acceptable for an MVP,
   tighten before wider exposure.
6. **Secrets**: the system refuses to boot in production with the
   default JWT secret or without the internal inter-service key,
   checked at startup and at every signing. Never add a fallback
   that lets it boot without them. Dev login is blocked entirely
   outside a dev environment, with a closed allow-list of roles.

## 6. Branch and PR hygiene

- Delete a branch after its PR merges. Remote currently holds
  merged work, including three `claude/project-thread-*` branches
  and three `fix/*` branches from 30.11.2026.
- Do not open a PR from a branch whose content already merged
  through another PR. Open PR #2 (Part 1 spec, branch
  `feat/initial-spec`) is superseded by merged PR #1 — close it,
  do not review it.
- PRs stay small and single-purpose. A PR that touches auth,
  forecasts and search at once gets split before review.

## 7. Definition of done

- [ ] `ruff format` + `ruff check` clean, mypy clean, pytest +
      vitest green — on a fresh CI run of the branch tip
- [ ] Tests added for the changed logic
- [ ] Reviewed by the other agent with the mutual-review template,
      all "must fix" items addressed
- [ ] No secrets, no default-secret fallback, no change to the
      production-default environment behaviour without explicit
      discussion
- [ ] Branch deleted after merge; roles swap for the next task
