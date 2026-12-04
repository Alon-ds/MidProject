# Integration Verification Checklist

Date: 2026-12-04
Branch: claude/advanced-engineering-sprint

## Verified Offline (no Docker/DB needed)

- [x] ruff format clean
- [x] ruff check clean
- [x] mypy 0 errors
- [x] TypeScript compilation clean
- [x] vitest 68/68 passed
- [x] Ranking engine tests: 40/40
- [x] Prediction service tests: 81/81
- [x] AI agent tests: 73 passed (6 skipped — marked live/yolo)
- [x] Appeals validation tests: 50/50
- [x] Contract regression tests: 23/23
- [x] Existing non-DB tests: 204 passed

## Requires Docker/PostgreSQL

- [ ] 225 DB-dependent pytest tests
- [ ] Full integration tests (marked `integration`)
- [ ] End-to-end service startup sequence
- [ ] Alembic migration forward/backward
- [ ] Inter-service HTTP calls under load

## Requires Paid Providers

- [ ] Anthropic API extraction (appeals OCR)
- [ ] Bedrock extraction (appeals OCR fallback)
- [ ] Langfuse observability export
- [ ] Voyage embeddings (RAG)

## Manual Verification

- [ ] Frontend production build (vite build)
- [ ] Playwright E2E tests (requires running services)
- [ ] Gate camera YOLO inference (requires model download)
- [ ] GIS ingestion from municipality endpoint
