# Just4Park — MVP Design Document

**Date:** 2026-11-29
**Approach:** Foundation First
**Timeline:** 2 weeks (29 Nov – 12 Dec 2026)
**Author:** אלו + Claude

---

## Intent and Why

Just4Park helps Tel Aviv drivers find parking before they arrive. It combines public lot data (Tel Aviv GIS API), a private parking marketplace ("Airbnb for parking"), and an AI assistant that explains options and helps choose.

This is a mid-course project that could become a startup foundation. The course requires 2+ HTTP services, automated tests in CI, CD to EC2, and an AI feature with Langfuse tracing. The goal: a working demo that impresses — real data, real search, real bookings, real AI.

## Goals

1. **Working end-to-end demo** by Dec 12: search → map → book → confirm → navigate.
2. **Solid foundation**: clean service boundaries, typed contracts, CI/CD from day 1.
3. **AI that adds value**: Hebrew natural language search with grounded answers, not a chatbot on the side.
4. **Course requirements met**: 4 services over HTTP, tests, CI on every PR, CD to EC2, Langfuse tracing.

## Non-Goals

- Real payments (mock only, shaped like a real flow).
- Public lot reservations (info + navigation only).
- Multi-city (Tel Aviv only, but city is a first-class field).
- Push notifications.
- CV camera field deployment (demo on sample video only).
- Autonomous booking.
- Mobile app (PWA-ready web UI).

## Anti-Goals (would make it a failure even if it works)

- An AI chatbot that doesn't use real data.
- Fake availability presented as real.
- A demo that breaks mid-presentation.
- Spaghetti code that can't be extended.

## Constraints

- **Deadline:** Dec 12, 2026. Internal review Dec 15.
- **Team:** 1 developer (אלו) + Claude as AI pair programmer.
- **Budget:** Course-level AWS (free tier where possible).
- **Data:** TLV GIS layer 970 (94 lots, public, no key). Layer 556 (249 lots, location only).
- **Legal:** Private parking rental eligibility must be declared by host. Shared/restricted parking blocked in MVP.

---

## Approaches Considered

### A. Full Stack Vertical
Build the complete flow across all 4 services from day 1. High reward if everything works, high risk if anything stalls. **Rejected:** too risky for a solo 2-week build.

### B. Foundation First ✅ (chosen)
Week 1: infrastructure — repo structure, DB schema, CI/CD pipeline, auth, API contracts, and public lots from GIS. Week 2: marketplace features, AI agent, and UI polish. **Chosen because:** אלו wants a strong, clean foundation. The risk of running out of time on AI is accepted — a solid base with partial AI is better than fragile full stack.

### C. WOW Demo First
Every day ends with a working demo. Features added in display-value order. **Rejected:** אלו prefers a methodical, clean build over incremental demo polish.

---

## Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12 + FastAPI |
| Frontend | React (Vite) |
| Database | PostgreSQL 16 + pgvector |
| Cloud | AWS: EC2, RDS, Lambda, EventBridge, SQS, S3 |
| Auth | Google OAuth 2.0 → JWT |
| AI Model | Claude (claude-sonnet-5-5) |
| AI Framework | LangGraph |
| AI Tracing | Langfuse (cloud) |
| Maps | Google Maps JavaScript API |
| CI/CD | GitHub Actions → EC2 |
| Language | Hebrew UI, English code |

---

## Service Architecture

Four services, each with its own FastAPI app, sharing one PostgreSQL instance with logical schema separation.

### user-service
- **Owns:** users, roles, routines, trips, consent
- **Endpoints:** Google OAuth callback, JWT validation, CRUD routines, trip logging
- **Must not:** decide inventory or pricing

### public-lots-service
- **Owns:** public lot cache, occupancy snapshots, lot stats (forecast)
- **Endpoints:** search lots by area, get lot status, lot history
- **Ingestion:** Lambda polls TLV GIS layer 970 every 2-3 min → SQS → service
- **Must not:** claim reservation guarantees for public lots

### marketplace-service
- **Owns:** listings, availability windows, quotes, bookings, mock payments
- **Endpoints:** CRUD listings, search private spots, create quote, create booking, cancel
- **Booking lifecycle:** QUOTED → HELD → CONFIRMED → IN_USE → COMPLETED (+ CANCELLED, DISPUTED paths)
- **Must not:** trust LLM for authorization; must enforce overlap constraint atomically

### ai-service
- **Owns:** LangGraph orchestration, RAG vector store, Langfuse tracing
- **Tools:** search_parking, get_tariff_rules, get_routine, get_quote, create_hold, confirm_booking
- **Endpoints:** POST /v1/assistant/query
- **Must not:** write directly to DB or payment provider

---

## Data Model

As defined in the spec and PRD — USER, ROUTINE, TRIP, LISTING, AVAILABILITY_WINDOW, QUOTE, BOOKING, PAYMENT, PARKING_OUTCOME, SUPPORT_CASE, PUBLIC_LOT, OCCUPANCY_OBSERVATION, LOT_STAT, CAMERA.

Key decisions:
- All timestamps stored in UTC, displayed in Asia/Jerusalem.
- Reservations use half-open intervals `[start, end)`.
- Booking idempotency via unique `idempotency_key`.
- Overlap prevention via atomic DB constraint (SELECT FOR UPDATE or advisory lock).

---

## Ranking Formula

```
S = 0.35·A + 0.25·(1 - P) + 0.25·(1 - D) + 0.15·F
```

A = availability confidence, P = normalized price, D = normalized walking distance, F = preference fit. Deterministic, not LLM-driven. Ties broken by freshness → distance → stable ID.

---

## What's Left to the Builder

- Exact API request/response schemas (to be defined in OpenAPI during week 1)
- UI component structure and design system
- Exact Lambda configuration and EventBridge schedule
- RAG document corpus and chunking strategy
- Forecast aggregation query specifics
- Error response format standardization
- Deployment script details (Docker vs. direct, nginx config)

---

## Foundation First — High-Level Plan

### Week 1: Foundation (Nov 29 – Dec 5)
- Monorepo structure with 4 service directories + shared libs
- PostgreSQL schema (all migrations)
- CI pipeline (GitHub Actions: lint, test, type-check)
- CD pipeline (deploy to EC2 on merge to main)
- Google OAuth + JWT auth in user-service
- API contracts (OpenAPI) for all services
- public-lots-service with GIS ingestion (Lambda → SQS → service)
- Basic API tests for each service

### Week 2: Features + AI (Dec 6 – Dec 12)
- marketplace-service: listings, quotes, bookings, cancellation
- ai-service: LangGraph agent with tools, RAG, Langfuse
- React UI: map, search, listing cards, booking flow, chat
- Integration tests for key flows
- Polish, error handling, demo preparation

---

*This document is the brainstorming design output. After approval, a detailed day-by-day implementation plan will follow.*
