# Appeals service (ערור דוחות חניה) — demo plan

PRD v4.1, P2 extension: FR-15, FR-16, FR-17. The system never submits on the user's behalf: it fills
the form in the user's own browser and the user presses "send" themselves.

## Decisions

- **New service** `services/appeals_service/` (FastAPI, port 8005, nginx `/api/appeals/`), JWT auth via
  `services.shared.auth.get_current_user` (tokens issued by user-service).
- **Extraction (FR-15):** Anthropic SDK, vision input (image or PDF `document` block), forced tool call
  `record_ticket_fields` returning value + confidence per field. Server-side validation lowers confidence
  (bad ticket-number format, unknown authority, unparsable date). A field is `uncertain` when its value is
  missing or confidence < 0.8. The user can correct every field; corrected fields are marked `source=user`.
- **Private file:** the upload is stored encrypted (Fernet, `APPEALS_FILE_KEY`) in `appeal_documents`, readable
  only by its owner, with `purge_after = uploaded + 90 days`. `scripts/purge_appeal_files.py` deletes expired
  blobs; the user can delete the file at any time. Size limit 10 MB; JPEG/PNG/WebP/PDF only.
- **Rules (FR-16):** small corpus `docs/rag/appeals/*.md` (one file per authority, sections with ids).
  Retrieval is deterministic: by authority, then by keyword overlap with the violation reason. Deadline is
  computed from the authority's rule (default 90 days from the ticket date) and blocks drafting when passed.
- **Draft (FR-16):** built from a fixed Hebrew template using only confirmed fields, the ground the user picked,
  and facts the user typed. No LLM writes the letter, so no fact or ground can be invented. Each cited rule
  shows its source. Draft is editable; any edit clears approval.
- **Clarifications:** rule-based questions (missing fields, ground needs facts, deadline close or passed,
  evidence description).
- **Submit (FR-17), human in the loop** (scope change from the user, 2026-11-29): after approval the user
  confirms "open the form filled with this text; I will press send myself" (`POST /autofill`, requires the
  approved draft's SHA-256). The service returns an autofill package and the status becomes
  `pending_user_submit`. `scripts/appeal_autofill.py` runs on the user's own computer: Playwright opens a
  visible Chromium at the target site, fills empty fields matched by label, shows a side panel with every
  value and a copy button, and never clicks, ticks a box, or submits. Targets: the demo form served by the
  service (clearly labelled, not any authority's site, shows a `DEMO-` reference after the user presses send)
  or the real Tel Aviv cancellation page (field labels not verified, so the panel covers what is not filled).
  The user then reports `submitted_by_user` with the confirmation number the site showed (the evidence) and
  an idempotency key. There is no status claiming the system submitted. The name and ID number for the
  form are used only to build the package, never stored.
- **Duplicates:** same file (SHA-256) or same (user, authority, ticket number) on a non-cancelled appeal →
  409 `DUPLICATE_APPEAL`, also enforced by a partial unique index.

## Tasks

1. Backend: models + migration, extraction, rules, drafting, routes, tests.
2. Frontend: `/appeals` page (upload → fields → questions/draft → approve → mock submit), Hebrew RTL, tests.
3. Deploy wiring: docker-compose, nginx, systemd, deploy.sh, Vite proxy, env examples, docs.
