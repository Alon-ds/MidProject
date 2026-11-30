# Just4Park — Smart Parking for Tel Aviv

> Spec for the mid-course project. A slice buildable in 2 weeks, on an architecture ready to scale.

## 1. Business

Parking in Tel Aviv is a daily pain: drivers circle between lots not knowing where there's space, wasting time and fuel. Meanwhile private spots and un-instrumented lots sit empty for part of the day.

- **Users:** TLV drivers who need parking; owners of private spots/lots who want to earn from them. Onboarding via **Sign in with Google**.
- **Problem:** "Where do I park *right now*, near where I'm going, without driving lot-to-lot?"
- **Revenue:** commission on each private-spot booking.

## 2. The solution

One app that unifies **multi-source parking inventory** and puts an **AI agent** on top that knows your habits and suggests parking proactively.

- 🅿️ **Public lots** — Ahuzot HaHof lots, **live status** from the TLV open GIS API (verified, public, no key).
- 📹 **"Dumb" lots** — private/commercial TLV lots with no sensors; connected via a **camera + car-counting (CV)** that streams occupancy — another occupancy-provider.
- 🏠 **Private spots ("Airbnb for parking")** — owners list a spot per day/night; drivers book + pay.
- 🔮 **Forecast** — when there's no live reading, fill in **predicted occupancy** from historical stats, flagged as an estimate.
- 🤖 **AI agent** — learns your routine (or takes a manual destination) and recommends/books the best option by availability, price, distance. Chat + proactive suggestions; RAG for lot questions. Traced with Langfuse. **Built: the agent never books** — it proposes a `pending_action` (quote + confirm) and the user confirms in the UI. Services do search + **ranking** deterministically; the **LangGraph agent orchestrates** (picks tools, phrases the answer).

**Scope for the slice:** real payments → **mock**; public lots → status only (no reservation); multi-city → TLV only (designed for expansion); ratings → minimal. **Built: CV cameras / "dumb" lots are not implemented** (future); reviews are not implemented.

## 3. Main user flow

```mermaid
sequenceDiagram
    actor D as Driver
    participant UI as Web UI
    participant AI as ai-service
    participant P as public-lots-service
    participant M as marketplace-service
    D->>UI: opens app
    UI->>AI: context (routine / manual destination)
    AI->>P: get lots status near destination
    alt live status fresh
        P-->>AI: live status (confidence = 1)
    else missing, UNKNOWN or older than 60 min, or arrival > 30 min ahead
        P-->>AI: predicted occupancy (confidence < 1, flagged "estimate")
    end
    AI->>M: find private spots (area, date, price)
    AI-->>UI: ranked suggestions (public + camera + predicted + private)
    D->>UI: picks a spot -> book
    UI->>M: create booking + mock payment
    M-->>UI: confirmation + nav link
```

**Built:** `GET /v1/lots/search` and `GET /v1/lots/{id}` take an optional `at` (arrival time). A live snapshot is used only when it is not UNKNOWN and at most 60 min old (10-60 min old: still `live` but flagged `is_stale`; 10 min or less: fresh). Otherwise, or when `at` is more than 30 min in the future, the `LotStat` forecast for that Asia/Jerusalem local weekday and hour is served (`source: forecast`). The web search and the AI `search_parking` tool pass their start time as `at`. Bundled demo data carries `source: sample` and is labelled as such.

Host flow: create a listing or connect a camera → data enters inventory → appears in suggestions and ranking.

## 4. Service architecture

```mermaid
graph TD
    subgraph Client["Client"]
        UI[Web UI / PWA]
    end
    subgraph Svc["Backend services · HTTP/REST"]
        USR["user-service<br/>OAuth · routines · habits"]
        PUB["public-lots-service<br/>live · forecast · ranking"]
        MKT["marketplace-service<br/>listings · bookings · mock-pay"]
        AI["ai-service<br/>LangGraph agent · RAG"]
    end
    subgraph Ingest["Async ingestion"]
        LAM[Lambda + EventBridge]
    end
    subgraph Edge["Edge · dumb lots (future)"]
        CAM[Camera + YOLO on-device]
    end
    subgraph Store["Data stores"]
        PG[(RDS Postgres + pgvector)]
    end
    subgraph Ext["External"]
        TLV[TLV GIS API]
        OSM[OpenStreetMap tiles]
        GO[Google OAuth]
        LF[Langfuse]
    end
    UI --> USR
    UI --> AI
    UI --> MKT
    UI --> PUB
    AI --> USR
    AI --> PUB
    AI --> MKT
    LAM -->|POST /v1/lots/ingest| PUB
    PUB -->|fetch| TLV
    CAM -.->|future| PUB
    PUB --> PG
    USR --> PG
    MKT --> PG
    AI --> PG
    AI --> LF
    USR --> GO
    UI --> OSM
```

`public-lots-service` runs an abstract **occupancy-provider** with three outcomes: `live` (API/camera), `forecast` (real collected history), or `unknown`. **Built:** fresh GIS snapshots → forecast bins trained only from repeated real observations → unknown; no camera adapter yet. Seed commands never substitute sample parking data for a failed GIS request. Adding a city or camera = a new adapter, no change elsewhere.

| Service | Responsibility | Owns (data / external) |
|---|---|---|
| `user-service` | Google OAuth 2.0, roles, profiles, routines, trips, habit detection | Users, routines, trips; ext: Google OAuth |
| `public-lots-service` | Live status + forecast + ranking via occupancy-provider; ingests camera events; seeded fallback | Lots cache, occupancy history; ext: TLV GIS, CV cameras |
| `marketplace-service` | Listings, availability, bookings, **mock** payment, reviews | Listings, bookings |
| `ai-service` | LangGraph agent (calls the 3 services as tools) + RAG + Langfuse tracing | Vector store |
| `appeals-service` | Parking-ticket appeals: OCR extraction, rule matching, draft generation | Appeals; ext: Anthropic (Claude) |
| `cv-edge-service` | Gate camera car-counting (YOLO), entry/exit events → occupancy | Camera events |

**Legal / shared-parking constraints (PRD v4.1):** Listings carry `parking_right_type` (ownership / tama38 / tenant / commercial) and `rental_eligibility` (eligible / restricted / unknown). Spots under National Outline Plan 38 or tenant agreements may be restricted from subletting. The marketplace validates eligibility before confirming a booking. Commercial lots are treated as a first-class inventory source (P1).

**Data sources (verified):** TLV GIS **layer 970** — 94 lots, name/address/lat-lon, **live status** (free/few/full/active/closed), day+night tariff, public ArcGIS REST, **no key** (status is a coarse flag; ~38/94 lack occupancy → forecast). **Layer 556** — 249 lots, location only. **CV cameras** — entry/exit counting at the edge, counting only (no faces/plates). **Forecast:** occupancy snapshots are aggregated into a per-lot `hour × day-of-week` profile with a confidence score; when no live snapshot exists, predicted occupancy is served (flagged), and confidence feeds the ranking. **Built details:** `LotStat` is keyed by Asia/Jerusalem local weekday (Mon=0) and hour; a snapshot older than 10 min keeps its status but is flagged stale and its confidence is halved in ranking; one older than 60 min, or UNKNOWN, is ignored in favour of the forecast; a future arrival time (> 30 min ahead) uses the forecast only; lots without a tariff get a neutral price score.

## 5. Functional & non-functional requirements

**Functional**
- Sign in with Google (OAuth 2.0); a user can be driver and/or host.
- Host: create/edit a listing (location, days, price/day).
- Driver: search private spots (area + dates + max price), book, mock-pay, get confirmation. **Built:** the bookings page lists the driver's bookings (`GET /v1/bookings/mine`) with navigate and cancel; hosts see the bookings of each listing (`GET /v1/listings/{id}/bookings`). A user becomes a host via `POST /auth/me/become-host` (button on the host page).
- Show public lots with live/predicted status + navigate link.
- Agent: proactive suggestion from learned routine **or** manual destination; chat. "Proactive" means rendered on app open. **Built (thin):** on opening the search page, if the user has a saved routine for today (Asia/Jerusalem, Sunday = 0) departing later today, a localized card pre-fills and runs the search. A routines panel lists, adds and deletes routines.
- Habit learning: (a) manual routine; (b) log trips + detect patterns. **Built: manual routines only. Habit learning, trip logging and pattern detection are not implemented in the MVP (the `Trip` model exists, nothing writes or reads it).** The seeded demo routines stand in for learned ones.
- Forecast when no usable live reading (none, UNKNOWN, or older than 60 min) or for a future arrival time, flagged "estimate" with confidence.
- RAG: answer NL questions about lots (price/hours/rules).

**Non-functional**
- Automated tests in CI; TLV API + payment mocked.
- Live status polled every ~2–3 min; a reading >10 min is flagged "not current"; UI marks predicted/fallback data.
- Instant bookings (no host approval in the slice); DB prevents overlapping dates. Lifecycle: **built** as quote (15 min TTL) → idempotent booking `confirmed` → `cancelled`/`completed` (enum also holds `held`, `in_use`, `disputed`).
- CI on every PR; CD to EC2 on merge to `main`.
- All LLM calls traced in Langfuse (cloud). Auth: Google OAuth 2.0 + JWT (**built:** `POST /auth/dev-login` exists only when `ENV=dev`; non-dev refuses to start with default secrets; `ENV` defaults to `prod`, local development sets `ENV=dev`).
- Structured errors + defined non-happy-path behavior. Multi-city ready (city as a first-class field).

## 6. Data model

```mermaid
erDiagram
    USER ||--o{ ROUTINE : has
    USER ||--o{ TRIP : makes
    USER ||--o{ LISTING : hosts
    USER ||--o{ BOOKING : books
    LISTING ||--o{ BOOKING : receives
    BOOKING ||--o| REVIEW : has
    PUBLIC_LOT ||--o{ OCCUPANCY_SNAPSHOT : records
    PUBLIC_LOT ||--o| LOT_STAT : "aggregates to"
    PUBLIC_LOT ||--o| CAMERA : "may have"
    USER {
        uuid id
        string email
        string google_sub
        string_arr roles
        geo home
        geo work
    }
    ROUTINE {
        uuid id
        uuid user_id
        geo origin
        geo dest
        int day_of_week
        time at
    }
    TRIP {
        uuid id
        uuid user_id
        geo origin
        geo dest
        timestamp ts
    }
    LISTING {
        uuid id
        uuid host_id
        geo location
        string city
        money price_per_day
        json availability
        string parking_right_type
        string rental_eligibility
    }
    BOOKING {
        uuid id
        uuid listing_id
        uuid driver_id
        date start_date
        date end_date
        money price
        string status
        string payment_status
    }
    REVIEW {
        uuid id
        uuid booking_id
        int rating
        string text
    }
    PUBLIC_LOT {
        string id
        string name
        geo location
        string status
        string source
        int capacity
    }
    OCCUPANCY_SNAPSHOT {
        uuid id
        string lot_id
        timestamp ts
        string status
        float occ_ratio
        string source
    }
    LOT_STAT {
        string lot_id
        int day_of_week
        int hour
        float avg_occ
        float confidence
    }
    CAMERA {
        uuid id
        uuid lot_id
        string stream_ref
        string status
        timestamp last_seen
    }
```

Relational data (USER/LISTING/BOOKING) in RDS; `OCCUPANCY_SNAPSHOT` is high-volume time-series; `LOT_STAT` is the forecast summary.

## 7. Cloud architecture (AWS)

| Concern | AWS service |
|---|---|
| Services + CD target | EC2: systemd units + nginx (+ Let's Encrypt), no Docker (`docs/deployment.md`) |
| Ingest city status (poll layer 970) | EventBridge (every 2 min) → Lambda → `POST /v1/lots/ingest` on `public-lots-service` over HTTPS with `X-Internal-Key` (**built**, see `docs/aws-setup.md`; SQS decoupling is a future step) |
| Aggregate history → LOT_STAT | **Built:** ingestion aggregates repeated real observations; at least three distinct samples are required per local weekday/hour bin |
| Relational data | RDS (Postgres) |
| Occupancy history (time-series) | **Built:** Postgres table (Timestream if volume warrants) |
| Camera event ingestion | Future |
| RAG docs | **Built:** `docs/rag` in the repo, indexed into pgvector (S3 / CV video future) |
| Vector store for RAG | pgvector in Postgres; embeddings from Voyage when `VOYAGE_API_KEY` is set, else an offline hashing embedder |
| Logs / metrics | CloudWatch |
| LLM tracing | Langfuse (cloud) |
| Sign-in | Google OAuth 2.0 |
| Agent LLM | Claude (`claude-sonnet-5-5`) |
| Map + geocoding + navigation | **Built:** OpenStreetMap tiles via Leaflet, a bundled Tel Aviv places list for geocoding, and a Google Maps deep link for navigation |

## 8. Test plan

- **Unit** per service; external calls (TLV API, payment, camera) mocked.
- **Integration** for the key flow: search → book → confirm.
- **Contract** checks against each service's OpenAPI (optional).
- **AI evals:** a query routes the agent to the right tools (**hard pass/fail gate** in CI); RAG answers stay grounded (soft report).
- **Ranking test:** golden fixtures assert score/ordering of known sets, independent of the LLM.
- **Forecast test:** given known history, prediction + confidence fall in the expected range.
- All run in **CI on every PR**.

---

### Assumptions
- Name **Just4Park** — pending domain/app-store and **trademark** check (note: visually close to JustPark, so verify before launch).
- RDS Postgres + pgvector for everything at first; time-series split out if volume warrants.
- Payment = mock shaped like a real one, swappable later. Reviews minimal.
- Habit learning = pattern detection (no trained ML); forecast = historical average (upgradable).
- Auth **Google OAuth only** (Google verifies email). Future: magic-link as a second method.
- **TLV API verified** (layer 970, no key, 94 lots). Open risks: feed refresh cadence, commercial-use terms.
