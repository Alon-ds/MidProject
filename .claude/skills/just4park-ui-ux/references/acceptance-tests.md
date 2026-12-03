# Acceptance test map

Use the canonical backlog for task IDs and the product specification for exact
behavior. Select only applicable flows and record skips.

Search flows include GPS success, denial, timeout, manual origin, saved origin,
map origin, unresolved/ambiguous address, route failure, manual arrival,
duration and fixed-exit modes, radius, hard budget, unknown tariff, public-only,
private-only and both modes.

Result flows include top-three public recommendations, stable map/list
selection, availability freshness, separate driving/walking times, candidate
arrival pricing, unavailable-price messaging, empty results, retry and provider
degradation.

Marketplace flows include authorized request creation, pending state, owner
approval/rejection, overlap conflict, cancellation and role isolation.

Routine and appeals flows include consent, edit/disable/delete, deterministic
suggestion dismissal, upload validation, extraction correction, duplicate
handling, review and manual submission. Do not claim live legal or provider
coverage when only mocks were exercised.

Run the applicable repository-pinned checks: Vitest, ESLint, TypeScript,
production build, Playwright, Ruff, mypy, pytest and isolated PostgreSQL tests.
