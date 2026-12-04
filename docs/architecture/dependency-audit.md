# DF-052 Architecture Dependency Audit

**Date:** 2026-12-04
**Branch:** `claude/advanced-engineering-sprint`
**Scope:** All six services, shared module, frontend API client

---

## 1. Current-State Architecture

```mermaid
graph LR
    subgraph Frontend
        FE["React + Vite<br/>(port 5173)"]
    end

    subgraph Backend Services
        US["user-service<br/>(port 8001)"]
        PL["public-lots-service<br/>(port 8002)"]
        MK["marketplace-service<br/>(port 8003)"]
        AI["ai-service<br/>(port 8004)"]
        AP["appeals-service<br/>(port 8005)"]
        CV["cv-edge-service<br/>(port 8006)"]
    end

    subgraph External
        GIS["Tel Aviv GIS<br/>(ArcGIS REST)"]
        ANT["Anthropic API"]
        BED["AWS Bedrock"]
        VOY["Voyage AI<br/>(embeddings)"]
        GOOG["Google OAuth"]
    end

    subgraph Data
        PG[("PostgreSQL 16<br/>+ pgvector<br/>(shared DB)")]
    end

    subgraph Shared Code
        SH["services/shared/<br/>auth, config, db,<br/>errors, middleware,<br/>models, schemas, geo"]
    end

    FE -->|"/api/users/*"| US
    FE -->|"/api/lots/*"| PL
    FE -->|"/api/marketplace/*"| MK
    FE -->|"/api/assistant/*"| AI
    FE -->|"/api/appeals/*"| AP
    FE -->|"/api/cv/*"| CV

    AI -->|HTTP| PL
    AI -->|HTTP| MK
    AI -->|HTTP| US
    CV -->|HTTP| PL

    PL -->|HTTP| GIS
    AI --> ANT
    AP --> BED
    AP --> ANT
    AI --> VOY
    US --> GOOG

    US --> PG
    PL --> PG
    MK --> PG
    AI --> PG
    AP --> PG

    US --> SH
    PL --> SH
    MK --> SH
    AI --> SH
    AP --> SH
    CV --> SH
```

### Inter-Service Communication Map

| Caller | Callee | Protocol | Purpose |
|--------|--------|----------|---------|
| ai-service | public-lots-service | HTTP (httpx) | Search lots, get lot details |
| ai-service | marketplace-service | HTTP (httpx) | Search listings, create quotes |
| ai-service | user-service | HTTP (httpx) | Get user routines |
| cv-edge-service | public-lots-service | HTTP (httpx) | Authorize operator, post gate events |
| public-lots-service | Tel Aviv GIS | HTTP (httpx) | Fetch live lot data (layer 970) |
| ai-service | Anthropic API | SDK | LLM chat completions |
| ai-service | Voyage AI | HTTP (httpx) | RAG embeddings |
| appeals-service | Anthropic/Bedrock | SDK | Ticket OCR extraction |
| user-service | Google | HTTP (httpx) | OAuth token exchange |

### Shared Module Usage

Every service except cv-edge-service depends on:
- `services.shared.config` (Settings singleton)
- `services.shared.errors` (AppError, error handlers)
- `services.shared.middleware` (CORS, rate limiting, health checks)
- `services.shared.auth` (JWT creation/verification, get_current_user)
- `services.shared.database` (engine, SessionLocal, get_session, Base)
- `services.shared.models` (all SQLAlchemy models)
- `services.shared.schemas` (Pydantic response models)

cv-edge-service uses a subset: config, errors, auth, models (read-only).

---

## 2. Findings

### F1. Cross-Service Direct Import (MEDIUM)

**Location:** `services/ai_service/agent/tools.py:17`
```python
from services.public_lots_service.services import ranking
```

**Impact:** The ai-service directly imports the ranking module from public-lots-service.
This creates a compile-time coupling: changes to ranking.py signatures or behavior
break ai-service without any visible API contract. When services are deployed
independently, this import requires both services share the same Python package tree.

**Remediation:** The ranking module (`score()`, `rank()`, `availability()`) is pure
computation over `RankedOption` (already in shared schemas). Move ranking logic to
`services/shared/ranking.py` since both services need it.

**Status:** FIX IMPLEMENTED below.

### F2. Shared PostgreSQL Database (KNOWN, LOW RISK)

**Impact:** All five DB-connected services use a single PostgreSQL database via one
`DATABASE_URL`. Every service can read and write every table. No schema-level
isolation exists.

**Remediation (future):** Acceptable for MVP with 5 services and 94 lots. Before
scaling, consider per-service schemas or dedicated databases. No change now.

### F3. Duplicate Clock Modules (LOW)

**Locations:**
- `services/marketplace_service/services/clock.py`
- `services/appeals_service/services/clock.py`

**Impact:** Two identical `utcnow()` functions. Each exists so tests can monkeypatch
the clock per-service. This is intentional test isolation, not accidental duplication.

**Remediation:** No change. Per-service clocks enable independent test control.

### F4. Duplicate Geo Distance Logic (LOW)

**Locations:**
- `services/shared/geo.py` - Python haversine
- `services/public_lots_service/services/geo_query.py` - SQL haversine
- `services/marketplace_service/services/listings.py:170` - uses shared haversine

**Impact:** The Python haversine is used by marketplace for in-memory filtering.
The SQL haversine is used by public-lots for DB-level filtering. This is an
appropriate split: same formula, different execution contexts.

**Remediation:** No change. CLAUDE.md watch item #2 already notes that geo math
should move to DB; this is tracked there.

### F5. Single Database Connection Pool (LOW)

**Location:** `services/shared/database.py:8`

**Impact:** Module-level `create_async_engine(settings.DATABASE_URL)` means the
engine is created at import time. If services share the same process (testing), they
share one pool. In production each service is a separate process with its own pool.

**Remediation:** No change needed for current deployment model.

### F6. Rate Limiter is In-Memory, Per-Process (LOW)

**Location:** `services/shared/middleware.py:25`

**Impact:** `_buckets` is a process-local dict. Multiple replicas of the same service
each have independent rate limit counters. At MVP scale this is acceptable.

**Remediation:** Note for future: use Redis or similar shared store when scaling
horizontally.

### F7. No Circular Dependencies

Verified: no service A imports from service B while B imports from A.
The only cross-service import is F1 (ai -> public_lots ranking), which is unidirectional.

### F8. AI Service: Synchronous Service Chain (MEDIUM)

**Location:** `services/ai_service/agent/tools.py:224-256`

**Impact:** `search_parking` calls public-lots-service and marketplace-service
sequentially. If one is slow, the other waits. Both calls are independent.

**Remediation:** These could be parallelized with `asyncio.gather`. However the
current sequential approach is intentional: it provides clean error isolation and
the total latency (~300ms for both) is acceptable for an LLM-driven flow where
the LLM call itself takes seconds. No change now; flag for P2 optimization.

### F9. cv-edge-service Does Not Use Shared Middleware (LOW)

**Location:** `services/cv_edge_service/main.py`

**Impact:** cv-edge-service registers error handlers but not `register_middleware`
(no CORS, no rate limiting, no request logging). Health check is a plain dict, not
the shared `service_health` that checks DB.

**Remediation:** Intentional. cv-edge is an edge device service that doesn't serve
browser clients or need DB health checks (it has no DB tables of its own). No change.

---

## 3. Proposed Architecture (Post-Remediation)

```mermaid
graph LR
    subgraph Frontend
        FE["React + Vite<br/>(port 5173)"]
    end

    subgraph Backend Services
        US["user-service<br/>(port 8001)"]
        PL["public-lots-service<br/>(port 8002)"]
        MK["marketplace-service<br/>(port 8003)"]
        AI["ai-service<br/>(port 8004)"]
        AP["appeals-service<br/>(port 8005)"]
        CV["cv-edge-service<br/>(port 8006)"]
    end

    subgraph Shared Code
        SH["services/shared/<br/>auth, config, db,<br/>errors, middleware,<br/>models, schemas,<br/>geo, ranking"]
    end

    FE --> US
    FE --> PL
    FE --> MK
    FE --> AI
    FE --> AP
    FE --> CV

    AI -->|HTTP| PL
    AI -->|HTTP| MK
    AI -->|HTTP| US
    CV -->|HTTP| PL

    US --> SH
    PL --> SH
    MK --> SH
    AI --> SH
    AP --> SH
    CV --> SH
```

**Key change:** Ranking module moves from `public_lots_service` to `shared`, eliminating
the only cross-service direct import (F1). All other findings are acceptable at MVP scale.

---

## 4. Fix Implemented: Move Ranking to Shared

The ranking module is pure computation over `RankedOption` (a shared schema) and
`LotStatus` (a shared enum). It has no service-specific dependencies.

**Files changed:**
- `services/shared/ranking.py` (NEW) - moved from public_lots_service
- `services/public_lots_service/services/ranking.py` - re-exports from shared
- `services/ai_service/agent/tools.py:17` - import updated

The re-export preserves backward compatibility so existing imports within
public_lots_service continue to work.
