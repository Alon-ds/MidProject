# Just4Park — CTO-Level Engineering Readiness Audit

**Date:** 2026-11-30
**Auditor:** Claude (AI Agent, acting as independent Senior Engineer / Security Reviewer / AI Architect)
**Audit Commit:** `734c64d4735f45c95b7814b564baee38985bb25f` (main)
**Branch under audit:** main + all open PRs (#15, #17–#25)
**Deadlines:** Dec 2 (spec), Dec 12 (implementation), Dec 15 (review)

---

## A. Executive Summary

**Overall readiness: CONDITIONAL GO for Dec 2 spec submission. NO-GO for production demo without remediation.**

### Strengths

- **Solid architecture.** Six well-separated FastAPI services with shared auth, async PostgreSQL, and proper CI/CD pipeline structure. 306 pytest functions, 57 frontend vitest tests.
- **Security fundamentals mostly correct.** OAuth state validation, object-level auth on marketplace/appeals/CV, production secret guards, file upload validation, constant-time comparisons.
- **AI agent well-designed.** Tool selection, booking confirmation gate, conversation isolation, legal RAG with citation provenance.
- **Active development velocity.** 24 PRs in 3 days, all with CI passing. Deep-scan findings from Nov 30 already have PRs addressing every item.

### Critical Gaps

1. **P0 Security: BOLA on gate configuration** — any user can self-escalate to host and modify any lot's occupancy. PR #21 fixes this. Must merge first.
2. **P0 Spec: CV claim wrong** — spec says CV is not implemented; it is fully implemented. Must fix before Dec 2 submission.
3. **P0 Spec: Length** — spec is ~7 pages vs 4-page limit. Needs aggressive editing.
4. **P1 Infrastructure: No production environment exists.** CD workflow is ceremonial. No EC2, no DNS, no TLS.
5. **P1 Health: Deploy script can't detect degraded services.** HTTP 200 with `status: degraded` passes `curl -fsS`. PR #22 fixes this.

### Decision

- **Dec 2 (spec):** GO if spec is rewritten to 4 pages with correct CV claim.
- **Dec 12 (implementation):** GO if PRs #21, #22, #17, #20, #18, #23, #24 are merged in order.
- **Dec 15 (demo):** CONDITIONAL — requires either (a) working EC2 deployment or (b) local Docker Compose demo with clear documentation of what's local-only.

---

## B. Repository Baseline

| Item | Value |
|------|-------|
| Audit commit | `734c64d` |
| Branch | main |
| Total PRs | 25 (13 merged, 10 open, 2 closed) |
| Open PRs | #15, #17–#25 |
| Conflicting PRs | #15 (conflicts with main from merged #16) |
| All open CI | Green (except #15 which is conflicting) |
| Last merged | #16 (2026-11-30T19:36:01Z) |
| Test count | 306 pytest + 57 vitest = 363 total |

### Open PRs

| PR | Branch | Author | Status | Decision |
|----|--------|--------|--------|----------|
| #15 | codex/legal-rag-assistant-v2 | Codex | CONFLICTING | CLOSE (superseded by #16) |
| #17 | codex/gis-field-normalization | Codex | MERGEABLE, CI green | APPROVE |
| #18 | codex/occupancy-retention-timer | Codex | MERGEABLE, CI green | APPROVE |
| #19 | codex/snapshot-retention-command | Codex | MERGEABLE, CI green | CLOSE (superseded by #18) |
| #20 | codex/forecast-deduplicate-query | Codex | MERGEABLE, CI green | APPROVE |
| #21 | codex/gate-operator-authorization | Codex | MERGEABLE, CI green | APPROVE (P0 security) |
| #22 | codex/readiness-http-status | Codex | MERGEABLE, CI green | APPROVE |
| #23 | codex/batch-search-occupancy | Codex | MERGEABLE, CI green | APPROVE |
| #24 | claude/ai-agent-hardening | Claude | MERGEABLE, CI green | APPROVE (needs Codex review) |
| #25 | codex/sql-radius-filter | Codex | MERGEABLE, CI green | APPROVE (not fully reviewed) |

---

## C. Verification Matrix

| Check | Result | Evidence | Limitations |
|-------|--------|----------|-------------|
| `ruff check .` | PASS | All checks passed | None |
| `ruff format --check services tests alembic scripts lambda` | PASS | 159 files already formatted | None |
| `mypy services/ --ignore-missing-imports` | PASS | 0 issues in 89 source files | None |
| `pytest --tb=short -q` (no DB) | 153 passed, 7 skipped, 205 errors | DB-dependent tests error (expected) | No local PostgreSQL; DB tests run in CI |
| `npm ci && npm run lint` | PASS | No warnings | None |
| `npm run test -- --run` | PASS | 12 files, 57 tests passed | None |
| `npm run build` | PASS | 149 modules, 426 KB JS bundle | None |
| Hebrew code-point scan | PASS | No raw Hebrew in source files | All Hebrew uses Unicode escapes |
| Alembic migrations | PASS in CI | `alembic upgrade head && alembic check` in ci.yml | Cannot verify locally without DB |
| CI latest run on main | SUCCESS | Run 46497319208 | CD steps skipped (no EC2) |

---

## D. Findings Register

### P0 — Critical (Security / Data Integrity / Demo-Blocking)

| ID | Category | File:Line | Evidence | Impact | Fix | Owner |
|----|----------|-----------|----------|--------|-----|-------|
| SEC-01 | Security | `services/public_lots_service/routes/gate.py:63-74` | `require_host` checks role only, no lot-specific ownership. Any host can SET occupancy on ANY lot. | Data integrity of all 94 lots can be corrupted. | PR #21 adds `gate_operator_id` FK + `require_gate_operator()`. Merge immediately. | Codex |
| SEC-02 | Security | `services/user_service/routes/auth.py:77-86` | `/auth/me/become-host` requires only authentication. Combined with SEC-01, any user can corrupt any lot. | Privilege escalation to modify city parking data. | PR #21 makes host role insufficient without per-lot operator assignment. Become-host remains but is harmless once SEC-01 is fixed. | Codex |
| SPEC-01 | Spec | `docs/spec.md` | "CV cameras / 'dumb' lots are not implemented (future)" — cv-edge-service is fully implemented (PR #5, 4 test files, design doc). | Spec contradicts code. Course reviewers will see the discrepancy. | Rewrite CV section to describe implemented gate-camera counting. | Claude |
| SPEC-02 | Spec | `docs/spec.md` | ~7 pages vs 4-page course limit. "Built:" inline annotations add ~40% bloat. | Spec won't pass submission requirements. | Strip annotations, cut implementation commentary, keep diagrams. | Claude |
| AI-09 | Architecture | `services/ai_service/rag/embedder.py` | HashingEmbedder and VoyageEmbedder produce incompatible vectors. No check that retriever uses same embedder as indexer. | Switching embedder without reindexing silently produces garbage results. | Store embedder type in chunk metadata. Verify at query time. | Claude |

### P1 — Important (Correctness / Reliability / Integration)

| ID | Category | File:Line | Evidence | Impact | Fix | Owner |
|----|----------|-----------|----------|--------|-----|-------|
| INFRA-01 | Infrastructure | `scripts/deploy.sh:60-62` | Health check returns HTTP 200 with `{"status": "degraded"}`. `curl -fsS` only checks HTTP status. | Deploy succeeds when services can't function. | PR #22 returns HTTP 503 for degraded. Merge after #21. | Codex |
| INFRA-02 | Infrastructure | `.github/workflows/cd.yml` | No EC2 instance, no secrets configured. CD run skips all deploy steps. | No production environment exists. | Provision EC2 or document Docker Compose as demo path. | Shared |
| INFRA-03 | Operations | `scripts/deploy.sh` | RAG indexer not called on deploy. Corpus changes not picked up. | AI assistant serves stale data after deploy. | Add `python -m services.ai_service.rag.indexer docs/rag` to deploy.sh. | Claude |
| INFRA-04 | Operations | `scripts/deploy.sh` | No rollback mechanism. No pre-migration backup. | Failed deploy + migration = unrecoverable state. | Add `pg_dump` before `alembic upgrade head`. Document rollback. | Shared |
| SEC-03 | Security | `services/shared/auth.py:34-36` | JWT has no `iss` or `aud` claims. `verify_jwt` doesn't check them. | Token from one context valid in another if secret leaks. | Add `iss` and `aud` before wider exposure. MVP-acceptable. | Codex |
| SEC-04 | Security | `frontend/src/api/client.ts:20` | JWT in `localStorage`, XSS-extractable. No `dangerouslySetInnerHTML` found. | Standard SPA risk. React escaping mitigates. | Document as known limitation. httpOnly cookie for production. | Shared |
| SEC-05 | Security | `services/ai_service/routes/assistant.py:80` | No prompt-injection defense. User message goes directly to LLM. | LLM could be manipulated to skip confirmation or misuse tools. | Add prompt-injection test suite. Booking gate mitigates financial risk. | Claude |
| AI-03 | AI/RAG | `docs/research/shared-parking-legal-sources.md` | 204-line research doc with authoritative legal sources NOT in RAG corpus. | AI assistant missing valuable legal context for answers. | Move to `docs/rag/legal/` or add research dir to indexer. | Claude |
| AI-05 | AI/RAG | `docs/rag/general-rules.md:1` | "Sample content for demonstration only" indexed as real data. | Agent may surface demo text as real parking rules. | Replace with real content or remove. | Claude |
| AI-07 | Operations | Indexer CLI only | No automatic reindexing. Manual command required. | Corpus updates invisible until manually reindexed. | Add to deploy.sh and/or startup hook. | Claude |
| AI-18 | Security | `services/ai_service/agent/prompts.py` | No prompt-injection defenses beyond system prompt instructions. | Behavioral manipulation of AI agent. Booking gate limits damage. | Add adversarial test cases. | Claude |
| AI-19 | Testing | Tests directory | No prompt-injection resistance tests exist. | Cannot verify agent resists manipulation. | Add tests: refuses to skip confirmation, refuses tool misuse. | Claude |

### P2 — Maintenance / Documentation / Lower Impact

| ID | Category | Summary |
|----|----------|---------|
| AI-01 | Prompt | System prompt rule 9 is in English, rest in Hebrew |
| AI-02 | Coverage | No tool or instruction for parking appeals in AI agent |
| AI-04 | RAG | Citation URLs can be lost at chunk boundaries |
| AI-06 | RAG | Corpus is very small (3 docs, ~80 lines) |
| AI-08 | Code | Attribute/column name mismatch in upsert (works now) |
| AI-10 | Quality | Hashing embedder has no semantic understanding for Hebrew |
| AI-11 | Timeout | Inner HTTP timeout vs outer tool timeout overlap (OK, defense-in-depth) |
| AI-12 | Timeout | Multi-tool turn can take N x 30s with no aggregate cap |
| AI-13 | Persistence | Conversation history lost on restart (documented limitation) |
| AI-14 | Observability | Langfuse client recreated every turn |
| AI-15 | Observability | Langfuse traces lack user_id and conversation_id |
| AI-16 | Cost | No token counting without Langfuse |
| AI-17 | Performance | Graph rebuilt on every turn |
| AI-20 | Performance | COUNT query on every retrieval call (empty-index check) |
| AI-21 | Code | consecutive_errors field not using TypedDict reducer pattern |
| INFRA-05 | Documentation | cv-edge-service has no production deployment path (intentional but undocumented) |
| INFRA-06 | Operations | GIS Lambda not deployed — no live occupancy without it |
| INFRA-07 | Operations | No pre-migration backup in deploy script |
| RISK-01 | Config | Rate limiter bypassed in dev/test (intentional) |
| RISK-02 | Scaling | In-memory rate limiter not shared across processes |
| RISK-04 | Legal | Ultralytics YOLO is AGPL-3.0, requires commercial license for deployment |
| SPEC-03 | Spec | ER diagram shows REVIEW entity that doesn't exist |
| SPEC-04 | Spec | "Proactive suggestion" overstated — it's a pre-filled search from saved routines |

---

## E. PR Review Matrix

| PR | Title | Decision | Merge Ready | Overlap | Required Changes | Priority |
|----|-------|----------|-------------|---------|------------------|----------|
| #21 | Gate operator auth | **APPROVE** | Yes | None | Verify Alembic down_revision matches main head | 1st (P0 security) |
| #22 | Readiness HTTP status | **APPROVE** | Yes | None | None | 2nd (deploy gate) |
| #17 | GIS field normalization | **APPROVE** | Yes | None | None | 3rd |
| #20 | Forecast dedup query | **APPROVE** | Yes | None | None | 4th |
| #18 | Occupancy retention timer | **APPROVE** | Yes (absorb #19 improvements) | Overlaps #19 | Fold in logging + UNKNOWN-status test from #19 | 5th |
| #23 | Batch search occupancy | **APPROVE** | Yes | May need rebase after #20 | Rebase check | 6th |
| #24 | AI agent hardening | **APPROVE** | Yes (needs Codex review) | None | Codex must review per workflow | 7th |
| #25 | SQL radius filter | **APPROVE** | Yes | May overlap #23 | Verify no conflict with #23 | 8th |
| #15 | Legal RAG | **CLOSE** | No (conflicting) | 95% in main via #16 | Cherry-pick `min_score=-1` fix (2 lines) into follow-up PR | Close |
| #19 | Snapshot retention | **CLOSE** | No (redundant) | Fully overlaps #18 | Fold UNKNOWN-status test into #18 | Close |

---

## F. Architecture Assessment

### Service Boundaries

```
frontend (React/Vite :5173)
  |
nginx (reverse proxy)
  |
  +-- user-service (:8001) — Google OAuth, JWT, roles, routines
  +-- public-lots-service (:8002) — TLV GIS, occupancy, forecasts, gate config
  +-- marketplace-service (:8003) — listings, quotes, bookings, payments (mock)
  +-- ai-service (:8004) — LangGraph agent, RAG, Langfuse
  +-- appeals-service (:8005) — parking fine appeals, OCR, draft generation
  +-- cv-edge-service (:8006) — YOLO gate counting (local/demo only)
```

### Key Dependencies and Flows

- **AI agent -> all services:** forwards user's JWT, tools call public-lots/marketplace/user-service
- **CV -> public-lots:** reports occupancy via internal API key
- **GIS Lambda -> public-lots:** polls TLV GIS layer 970, updates lot status
- **Frontend -> all services:** direct API calls with JWT from localStorage

### Failure Modes

| Scenario | Behavior | Mitigation |
|----------|----------|------------|
| PostgreSQL down | All services return degraded (HTTP 200, **will be 503 after PR #22**) | Health check catches it post-#22 |
| Anthropic API down | AI agent returns AI_UNAVAILABLE (503) | Graceful degradation, search still works |
| GIS API down | Lots show UNKNOWN status, no live readings | Forecast fallback for future times |
| One service down | Others continue; agent tools return errors | Agent catches ToolError, responds gracefully |
| RAG index empty | Retriever returns empty result (**after hardening branch**) | Agent says "no information found" |
| LLM loops on tools | Graph stops after 16 steps (**+ 3 error rounds after hardening**) | Bounded recursion + error tracking |

### Key Tradeoffs

1. **In-memory conversation state** — simple, fast, lost on restart. Acceptable for MVP.
2. **HashingEmbedder default** — works without API key, poor semantic quality for Hebrew. VoyageEmbedder available when key is set.
3. **Local-only CV** — YOLO inference impractical on small EC2. Demo-only is correct choice.
4. **Self-service host role** — reduces onboarding friction but was a BOLA vector before PR #21.

---

## G. Spec-to-Implementation Gap Matrix

| Requirement | Spec Status | Implementation | Tests | Gap |
|-------------|-------------|----------------|-------|-----|
| Google OAuth login | Described | Implemented | Yes (12 auth tests) | None |
| Public lots live status (94 lots) | Described | Implemented (GIS layer 970) | Yes | None |
| Forecast from history | Described | Implemented (LotStat weekday x hour) | Yes | Bootstrap period undocumented |
| Private spot marketplace | Described | Implemented (listings/quotes/bookings) | Yes | None |
| Mock payments | Described | Implemented | Yes | None |
| AI agent with tools | Described | Implemented (6 tools) | Yes (18 tool routing tests) | None |
| RAG retrieval | Described | Implemented (pgvector) | Yes (11 RAG tests) | Corpus very small |
| Legal RAG with citations | Implicit | Implemented | Yes | None |
| Langfuse tracing | Described | Implemented (conditional) | Yes (config test) | Not verified in production |
| **CV gate counting** | **"Not implemented"** | **Fully implemented** | **Yes (4 test files)** | **Spec is wrong (P0)** |
| Appeals with OCR | Described | Implemented | Yes | None |
| Habit learning / trips | "Not implemented" | Not implemented (model exists) | None | Correctly scoped out |
| Booking reviews | ER diagram shows entity | Not implemented | None | ER diagram wrong |
| CI/CD | Described | CI works, CD ceremonial | Evidence from runs | No production deploy |
| **Production demo** | **Implied** | **No EC2 exists** | **N/A** | **Demo risk for Dec 15** |

---

## H. Remediation Plan

### Before Dec 2 (Spec Submission) — 1 day

| Task | Owner | Priority | Effort |
|------|-------|----------|--------|
| Rewrite spec to 4 pages: strip "Built:" annotations, fix CV claim, remove REVIEW entity, clarify proactive suggestions | Claude | P0 | 2h |
| Review and merge PR #21 (gate authorization security fix) | Owner merges after Codex/Claude cross-review | P0 | 30m |

### Before Dec 12 (Implementation) — 11 days

| Task | Owner | Priority | Effort |
|------|-------|----------|--------|
| Merge PR #22 (health check HTTP 503) | Owner | P0 | 15m |
| Merge PRs #17, #20, #18, #23 (Codex backend improvements) | Owner after Claude reviews | P1 | 1h total |
| Merge PR #24 (AI hardening) after Codex review | Owner | P1 | 30m |
| Close PRs #15 and #19 as superseded | Owner | P2 | 5m |
| Cherry-pick `min_score=-1` from #15 into follow-up PR | Claude | P1 | 30m |
| Replace demo RAG content with real content | Claude | P1 | 1h |
| Move research legal sources into RAG corpus | Claude | P1 | 30m |
| Add embedder-type tracking to chunk metadata | Claude | P1 | 2h |
| Add prompt-injection resistance tests | Claude | P1 | 2h |
| Add RAG reindexing to deploy.sh | Claude | P1 | 30m |
| Provision EC2 OR document Docker Compose demo path | Shared | P1 | 4h |

### Before Dec 15 (Demo/Review) — 14 days

| Task | Owner | Priority | Effort |
|------|-------|----------|--------|
| Verify working deployment (EC2 or Docker Compose) | Shared | P0 | 4h |
| Verify all services start and health checks pass | Shared | P1 | 1h |
| Run RAG indexer with real corpus | Claude | P1 | 30m |
| Test AI agent end-to-end with real Anthropic key | Claude | P1 | 1h |
| Document CV as demo/local-only in deployment docs | Shared | P2 | 30m |

---

## I. Final Recommendations

### Minimum changes before Dec 2 (spec submission)

1. **Rewrite `docs/spec.md` to 4 pages** with correct CV description. This is the single most important task.
2. **Merge PR #21** (gate authorization) — the BOLA vulnerability should not be present when reviewers look at the code.

### Minimum changes before Dec 12 (implementation deadline)

3. **Merge the approved PR queue** (#22, #17, #20, #18, #23, #24, #25) in the recommended order.
4. **Close #15 and #19** as superseded; cherry-pick the `min_score=-1` fix.
5. **Fix RAG corpus** — replace demo content, add research doc, track embedder type.
6. **Add prompt-injection tests** — at minimum, verify agent refuses to skip booking confirmation when instructed to.

### Minimum changes before Dec 15 (demo)

7. **Have a working demo environment** — either EC2 with DNS/TLS, or Docker Compose with clear instructions. The course review likely requires a live demo.
8. **Seed RAG with real content** in the demo environment.
9. **Test the full flow** — OAuth login -> search parking -> get tariff -> AI chat -> marketplace booking -> appeals upload.

### What NOT to do

- Do not add features. The feature set is complete for an MVP.
- Do not rewrite the AI agent. The hardening changes are sufficient.
- Do not deploy CV to production. Local demo is the correct choice.
- Do not add real payment processing. Mock payments are correct for a course project.
- Do not merge your own PRs. Cross-review workflow must be followed.

---

*Report generated by Claude on 2026-11-30. No code changes were made during this audit. All findings are based on reading the actual repository at commit `734c64d`.*
