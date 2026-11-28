# WherePark - Product Requirements Document

**Version:** 3.0 (English working translation)  
**Date:** 28 November 2026  
**Status:** Product direction approved; commercial policy, permissions and launch gates remain open.

## 1. Executive Summary

WherePark helps drivers find parking before they arrive. It combines public parking information, flexible reservations for private spaces, and an AI assistant that explains options and helps users choose.

The product starts in Tel Aviv as a course project that can become the foundation for a startup. Public parking is discovery information; private parking is the transaction layer, with reservations by hour, day or night. The course version uses explicit user confirmation and mock payments. Autonomous booking is future-only.

**Product promise:** Better certainty, not fake certainty.

| Stakeholder | Value |
|---|---|
| Driver | Less search time, transparent price and distance, higher confidence |
| Host | Income from unused parking time, control over availability and access |
| Platform | Successful parking sessions, trust, local liquidity and positive unit economics |

## 2. Problem and Opportunity

Drivers arriving in high-demand areas of Tel Aviv often do not know whether a space will be available, how much it will cost, or how far they will walk. Private-space owners struggle to sell partial availability conveniently and safely. Information and transactions are fragmented.

**Primary job to be done:** When planning a trip to Tel Aviv, choose parking that fits the destination, time and budget in order to arrive without unnecessary circling or price surprises.

Public parking creates demand and free discovery. Private parking creates reservations and revenue. Reliable source labeling, transparent uncertainty and post-booking support create trust.

## 3. Personas and User Journey

| Persona | Need | Success |
|---|---|---|
| Dana - regular driver | Predictable arrival and price | Gets a useful suggestion before leaving |
| Yossi - host | Monetize a space while retaining control | Publishes availability without overlap |
| Omer - night visitor | Clear price and overnight access | Reserves in advance and understands entry |
| Parking operator - future | Manage larger inventory | Receives reliable occupancy insights |

```mermaid
flowchart LR
    A[Enter destination, time and budget] --> B[Search public and private sources]
    B --> C[Apply hard constraints]
    C --> D[Rank by availability, price, distance and preferences]
    D --> E{Public or private?}
    E -->|Public| F[Show source and freshness]
    F --> G[Navigate - no reservation guarantee]
    E -->|Private| H[Quote and temporary hold]
    H --> I[Explicit confirmation]
    I --> J[Mock booking confirmation]
    G --> K[Report parking outcome]
    J --> K
```

## 4. Product Scope

### Course MVP - P0

- Google sign-in with driver and host roles.
- Search by destination, start/end time, budget and radius.
- Synchronized map and list of public and private options.
- Public lots with source, freshness and categorical status.
- Private listings with hourly, daily and nightly availability.
- Flexible quote, atomic hold, mock payment and booking confirmation.
- Cancellation and failure-handling flows.
- Hebrew AI search and grounded RAG answers about tariffs and rules.
- Routine-based suggestion that can be corrected or disabled.
- Navigation link and explicit parking-outcome feedback.
- At least two HTTP services, automated tests and CI on every pull request.

### Explicit non-goals

Full navigation replacement, public-space guarantees, street parking without a trusted source, continuous location tracking, real payments, commercial activity in the course version, real autonomous booking, field camera deployment as a core dependency, and multi-city support before Tel Aviv proves value.

## 5. Functional Requirements

| ID | Priority | Requirement | Acceptance summary |
|---|---:|---|---|
| FR-01 | P0 | Account and roles | One account per `google_sub`; expired tokens and unauthorized access are rejected. |
| FR-02 | P0 | Parking search | Invalid filters are rejected; only matching options are returned; empty results explain next steps. |
| FR-03 | P0 | Map and list | Cards show type, source, freshness, price or unknown, and reservation status. |
| FR-04 | P0 | Listing management | A host can create, edit and pause only their own listing; required fields are validated. |
| FR-05 | P0 | Flexible booking | Total price is shown first; overlap allows at most one booking; retries are idempotent. |
| FR-06 | P0 | AI search | Tool-backed results, clarification when needed, explicit confirmation before booking. |
| FR-07 | P0 | Grounded RAG | Source and validity date are shown; absent evidence is reported as unknown. |
| FR-08 | P0 | Routine suggestion | Saved or seeded routines produce editable suggestions and can be disabled. |
| FR-09 | P0 | Navigation and feedback | Navigation uses valid coordinates; navigation alone is not parking success. |
| FR-10 | P0 | Cancellation and failure | Cancellation releases inventory; access failure offers alternatives and support. |
| FR-11 | P1 | History and forecast | Source timestamps are preserved; forecast is evaluated against a time-based baseline. |
| FR-12 | Pilot | Payments and ratings | Require an authorized provider, refund handling, verification and post-use eligibility. |
| FR-13 | Future | Controlled autonomy | Requires an explicit grant, policy checks, budgets, audit records and a kill switch. |

## 6. Flexible Inventory and Booking

- Hourly reservations use a suggested 30-minute resolution and one-hour minimum.
- Day and night packages are supported; suggested defaults are 08:00-18:00 and 18:00-08:00 the following day.
- Reservations use half-open intervals `[start, end)`; storage is UTC and display is `Asia/Jerusalem`.
- A listing defines host, location, vehicle limits, access type, availability, rates, description and state.
- Full address and gate codes are visible only to an authorized booking.
- All reservation types share one atomic overlap constraint.
- A price change requires a new quote and explicit confirmation.

```mermaid
stateDiagram-v2
    [*] --> QUOTED
    QUOTED --> HELD: create hold
    QUOTED --> EXPIRED: quote timeout
    HELD --> CONFIRMED: mock payment + confirmation
    HELD --> EXPIRED: TTL expires
    HELD --> CANCELLED: finalization failure
    CONFIRMED --> IN_USE: window starts
    CONFIRMED --> CANCELLED: user cancellation
    IN_USE --> COMPLETED: outcome recorded
    CONFIRMED --> DISPUTED: access problem
    DISPUTED --> REFUND_PENDING
    REFUND_PENDING --> REFUNDED
```

## 7. Public Data Contract

Public data is an observation, not a reservation guarantee or automatic commercial permission. Sources include Tel Aviv GIS layer 970, layer 556 without occupancy status, and future partner camera feeds. Private inventory is authoritative only in the marketplace database.

```text
lot_id, source_id, observed_at, fetched_at, status,
source, confidence, tariff_version
```

Allowed statuses: `AVAILABLE`, `LIMITED`, `FULL`, `CLOSED`, `UNKNOWN`.

- Data older than 10 minutes is **not current** and cannot lead the availability ranking.
- Unknown, malformed or missing timestamps produce `UNKNOWN`.
- Closed and full lots are not recommended by default.
- The product must not invent an exact number of free spaces from a categorical source.
- If the source fails, private search continues and public data is marked stale or unavailable.

## 8. AI, Ranking and Personalization

The LLM understands the request and explains results. Deterministic services decide facts, ranking inputs and booking authorization.

```text
S = 0.35A + 0.25(1 - P) + 0.25(1 - D) + 0.15F
```

`A` is availability confidence, `P` is normalized total price, `D` is walking distance divided by allowed radius, and `F` is consented preference fit. The score is not a probability. Ties use freshness, then distance, then stable ID.

```mermaid
flowchart TD
    U[User request] --> I[Intent extraction]
    I --> V[Validate destination, time, budget and constraints]
    V --> S[search_parking]
    S --> R[Hard filters and deterministic ranking]
    R --> A[Grounded answer with evidence]
    A --> C{Private booking?}
    C -->|No| O[Show recommendation]
    C -->|Yes| Q[get_quote and create_hold]
    Q --> X{Explicit UI confirmation?}
    X -->|Yes| B[confirm_booking]
    X -->|No| O
    T[get_tariff_rules] --> A
    RT[get_routine] --> V
```

Tools are `search_parking`, `get_tariff_rules`, `get_routine`, `update_routine`, `get_quote`, `create_hold` and `confirm_booking`. The LangGraph flow is intent -> validation -> tools -> ranking -> grounded response. The AI service must not write directly to the database or payment provider.

Forecasting uses authorized observations and a time-based split; the initial target is the probability of `AVAILABLE` or `LIMITED`, not an invented count. Computer vision is demo-only and sends counts/timestamps, never faces or plates.

## 9. Service Architecture

```mermaid
flowchart TB
    UI[Web UI / PWA] --> GW[API Gateway]
    GW --> US[user-service\naccounts, roles, consent, routines]
    GW --> PS[public-lots-service\nGIS adapters, status, cache, history]
    GW --> MS[marketplace-service\nlistings, quotes, holds, bookings]
    GW --> AS[ai-service\nLangGraph, RAG, tracing]
    AS --> US
    AS --> PS
    AS --> MS
    US --> DB[(PostgreSQL\nlogical domain ownership)]
    MS --> DB
    PS --> HIST[(Occupancy history)]
    AS --> VDB[(pgvector / RAG)]
    ING[Scheduled worker / Lambda] --> GIS[Tel Aviv GIS]
    ING --> MQ[(SQS)]
    MQ --> PS
    DOCS[S3: RAG documents and demo video] --> AS
    AS --> LF[Langfuse]
    UI --> MAPS[Google Maps]
```

| Service | Owns | Must not do |
|---|---|---|
| `user-service` | Accounts, roles, consent, routines and preferences | Decide inventory |
| `public-lots-service` | Source adapters, normalized status, freshness and history | Claim public reservation guarantees |
| `marketplace-service` | Listings, quotes, holds, bookings, mock payments and support | Trust an LLM for authorization |
| `ai-service` | LangGraph orchestration, RAG and tracing | Write directly to DB or payment provider |

## 10. Entity Relationship Diagram

```mermaid
erDiagram
    USER ||--o{ ROUTINE : has
    USER ||--o{ TRIP : makes
    USER ||--o{ LISTING : hosts
    USER ||--o{ BOOKING : creates
    LISTING ||--o{ AVAILABILITY_WINDOW : exposes
    LISTING ||--o{ QUOTE : receives
    LISTING ||--o{ BOOKING : receives
    BOOKING ||--o| PAYMENT : has
    BOOKING ||--o| PARKING_OUTCOME : produces
    BOOKING ||--o{ SUPPORT_CASE : may_create
    PUBLIC_LOT ||--o{ OCCUPANCY_OBSERVATION : records
    USER { uuid id PK; string email; string google_sub UK; string[] roles; boolean routine_consent }
    ROUTINE { uuid id PK; uuid user_id FK; geo destination; int day_of_week; time departure_time; boolean enabled }
    TRIP { uuid id PK; uuid user_id FK; geo destination; timestamp occurred_at; string source }
    LISTING { uuid id PK; uuid host_id FK; geo location; string access_type; string state; json vehicle_limits }
    AVAILABILITY_WINDOW { uuid id PK; uuid listing_id FK; datetime start_at; datetime end_at; string package_type; decimal price }
    QUOTE { uuid id PK; uuid listing_id FK; datetime start_at; datetime end_at; decimal total; timestamp expires_at; string rate_version }
    BOOKING { uuid id PK; uuid listing_id FK; uuid driver_id FK; datetime start_at; datetime end_at; string status; string idempotency_key UK }
    PAYMENT { uuid id PK; uuid booking_id FK; decimal amount; string status; string provider_ref }
    PARKING_OUTCOME { uuid id PK; uuid booking_id FK; string outcome; timestamp reported_at }
    SUPPORT_CASE { uuid id PK; uuid booking_id FK; string issue_type; string status }
    PUBLIC_LOT { string id PK; string source_id; geo location; string status; string source }
    OCCUPANCY_OBSERVATION { uuid id PK; string lot_id FK; timestamp observed_at; timestamp fetched_at; string status; decimal confidence }
```

## 11. API Surface and NFRs

| Endpoint | Behavior |
|---|---|
| `GET /v1/parking/search` | Results, source freshness and partial errors |
| `POST /v1/listings` | Create after ownership validation |
| `POST /v1/quotes` | Price a window with expiry; no charge |
| `POST /v1/bookings` | Confirm with `Idempotency-Key`; `409` for overlap or expired quote |
| `POST /v1/bookings/{id}/cancel` | Check ownership and state; mock cancellation |
| `POST /v1/assistant/query` | Grounded answer and trace ID; safe fallback when AI is unavailable |

| Area | Proposed requirement |
|---|---|
| Performance | Search p95 <= 1 s; assistant p95 <= 8 s |
| Resilience | GIS failure does not stop private search; LLM failure does not stop deterministic search |
| Availability | Pilot target 99.5%; RPO 24 h and RTO 4 h are targets, not an SLA |
| Identity | OAuth/OIDC validation and server-side ownership/role authorization |
| Privacy | Opt-in routines/location; proposed trip-history deletion within 90 days, subject to legal review |
| Accessibility | RTL, keyboard navigation, text in addition to color, map alternative and WCAG 2.2 AA target |
| Security | Defend against IDOR, prompt injection, malicious RAG, replay and rate abuse |

## 12. Testing and AI Evaluation

| Test type | Pass criteria |
|---|---|
| Unit | Ranking, `UNKNOWN`, total price, radius, DST, day/night packages and overlap |
| Integration | Concurrent requests allow at most one confirmation; identical retries return the same transaction |
| Contract | OpenAPI contracts validate each service; GIS schema changes do not crash ingestion |
| E2E | Mock Google login -> search -> quote -> mock confirmation -> navigation -> feedback, including cancellation and access failure |
| Resilience | GIS 503/timeout, stale data, LLM outage and payment failure produce safe fallbacks and release holds |
| Security | IDOR, role/token misuse, rate limits, injection and secret scanning have no critical findings |
| AI evaluation | At least 60 golden cases; >=90% tool routing, 100% source attribution for numeric claims, zero invented availability or confirmations |
| Accessibility | Booking works by keyboard and screen reader; status is not color-only |

### Critical acceptance scenarios

| ID | Scenario | Expected result |
|---|---|---|
| T01 | Fresh public `AVAILABLE` status | Source and timestamp shown; navigation only |
| T02 | Status is 12 minutes old | Marked stale and not current |
| T03 | Two overlapping night/hour requests | One confirmation, one `409`, no double charge |
| T04 | Double click with same idempotency key | One booking and one transaction |
| T05 | Budget query with unknown price | Assistant does not claim it fits the budget |
| T06 | No routine consent | Normal search works without personalization |
| T07 | Gate closed or space occupied | Support case and alternatives; no autonomous booking |
| T08 | Host edits another host's listing | `403` or `404`; no data change |
| T09 | GIS or LLM failure | Deterministic/partial search continues honestly |
| T10 | Navigation without feedback | Outcome remains `UNKNOWN` |

CI runs unit, contract, integration, deterministic AI evaluation and smoke E2E tests on every pull request. Deployment uses health checks, migration checks and rollback.

## 13. Metrics, Business Model and Gates

**North Star:** verified successful parking sessions per week. A click or booking alone is not success.

| Metric | Proposed pilot target |
|---|---:|
| Sessions with known arrival outcome | >= 60% |
| Public availability accuracy | 85%-95% proposed range, to be measured |
| Private access success | >= 95% proposed |
| Valid searches with matching private inventory | >= 40% |
| Listing view to booking conversion | >= 8% |
| Published-hour utilization | >= 25% |
| Host cancellation | < 3% |
| AI tool routing | >= 90% |
| Duplicate booking rate | 0 |

The commission rate is an experiment, not an approved policy. Candidate total commission arms are 10%, 15% and 20%; the decision metric is net contribution per valid search after payment, refund/support, AI and variable infrastructure costs.

```mermaid
flowchart LR
    A[Course MVP\nUX, search, booking, AI, tests] --> B[Discovery\ninterviews and concierge]
    B --> C[Small-area pilot\nliquidity and arrival accuracy]
    C --> D{Gates met?}
    D -->|No| E[Fix supply, trust or operations]
    E --> B
    D -->|Yes| F[Controlled commercial pilot]
    F --> G[Forecasting, partners, cities and autonomy after evidence]
```

Proposed pilot: 30-50 hosts, 100-200 drivers, 50 public arrivals and 50 private transactions. Do not scale if liquidity is below 40%, arrival accuracy below 85%, private access below 95%, contribution is negative, or a privacy incident occurs.

## 14. Future Controlled Autonomy

Autonomy is not part of the course implementation. Future stages are A0 recommendation, A1 proposal for approval, A2 shadow mode, and A3 real autonomous booking for a small opt-in group.

An automation grant specifies destination/area, schedule, vehicle, radius, parking type, maximum total price per booking and month, frequency, expiry and cancellation policy. It is off by default and revocable. A server-side Policy Engine checks grant, ownership, budget, window, vehicle constraints, quote version and atomic limits before every hold and charge. No prompt can override policy. Timeouts require reconciliation, not blind retries. Any unauthorized action or duplicate charge triggers a kill switch.

## 15. Open Decisions and Related Documents

- Confirm legal permission, attribution, storage and sampling rules for the Tel Aviv GIS source.
- Confirm cancellation, refund, tax, insurance and support policies before real transactions.
- Decide whether the course uses four separately deployed services or four logical services in one deployment.
- Confirm team size, LLM budget, cloud budget and map-provider limits.
- Select the first neighborhood only after supply and data permissions are validated.
- Verify the WherePark name, domain, app stores and trademark availability.
- Financial figures and targets are hypotheses or proposed gates until measured.

Technical specification: [`spec.md`](./spec.md)  
Assignment requirements: [`mid_project.md`](./mid_project.md)
