# Production Data, Authentication, and Frontend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Deliver a verified local system that ingests real Tel Aviv parking data, exposes the same records through authenticated APIs and the frontend, learns forecasts from real history, and contains English-only source files.

**Architecture:** Layer 970 remains the live occupancy source. PostgreSQL stores provider timestamps, raw tariffs, snapshots, and derived statistics. Google OAuth establishes a verified identity, JWT authorizes APIs, and the frontend refreshes its user state from `/auth/me`. A local poller calls the existing protected ingest endpoint every two minutes.

**Tech Stack:** FastAPI, async SQLAlchemy, PostgreSQL 16, Alembic, React, TypeScript, Docker Compose, pytest, Vitest

**Spec:** `docs/superpowers/specs/2026-11-29-just4park-mvp-design.md`

## Global Constraints

- Source files and documentation contain no literal Hebrew characters. UI strings use Unicode escapes.
- Runtime availability never comes from demo records.
- Provider observation time controls freshness. Fetch time records transport time.
- Forecasts require real historical samples and identify themselves as forecasts.
- Existing CV capacity and manual appeal submission invariants remain intact.

## Tasks

- [x] Normalize all repository text to English-only source files and verify zero Hebrew code points.
- [x] Complete GIS timestamp, tariff, and metadata persistence with regression tests.
- [x] Complete verified Google identity and frontend session synchronization.
- [x] Add the two-minute local poller and real-history forecast aggregation.
- [x] Load live GIS data, verify PostgreSQL and authenticated API equality, and capture sample output.
- [x] Run backend, frontend, migration, type, lint, and build verification.
- [x] Add repository-local parking-data and auth-integration skills.
- [ ] Commit the coherent branch and create a reviewable PR after all checks pass.
