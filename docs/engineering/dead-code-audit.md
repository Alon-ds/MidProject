# DF-054 Dead Code & Technical Debt Audit

Date: 2026-12-04
Branch: claude/advanced-engineering-sprint
Status: VERIFIED_OFFLINE

## Summary

The main branch codebase is relatively clean. No significant dead code, unused
endpoints, deprecated implementations, legacy search logic, obsolete feature
flags, or unreachable code paths were found.

## Findings

### Dead code: None actionable

All public functions are either:
- Route handlers (referenced dynamically by FastAPI)
- FastAPI dependencies (referenced via `Depends()`)
- Called within their own module

No feature flags exist. No research scripts on main (prediction research lives
on separate branches).

### DB models with no service-layer consumers

- `Trip` (services/shared/models/user.py:40) - table definition exists, no
  service code reads/writes it. Needed for Alembic schema tracking.
- `ParkingOutcome` (services/shared/models/booking.py:90) - same situation.

**Decision needed**: these may be planned for future use or may be leftover
schema. Do NOT remove without an Alembic migration to drop the tables.

### Technical debt items

1. **Forecast rebuild** (CLAUDE.md watch item #1): `refresh_real_stats` still
   does full 90-day reload + delete-rebuild every 2 minutes. No retention on
   snapshots table.

2. **Lot search** (CLAUDE.md watch item #2): loads all lots into memory,
   computes distances in Python, one occupancy query per lot. 94 lots today.

3. **GIS parsing** (CLAUDE.md watch item #3): missing defensive int conversion
   for capacity field.

4. **Dev tool pinning**: ruff and mypy ARE pinned in pyproject.toml dev deps
   (ruff==0.8.6, mypy==1.13.0). This was fixed previously.

### Unused frontend components

On main, all components in frontend/src/components/ are actively imported.
Components like LotComparePanel, RecommendedLotCard, SavedLocationsPanel exist
only on the UI sprint branch (claude/ui-sprint-phase1).

## Error Handling (DF-055)

Error handling is already standardized across all services:
- Consistent `AppError(code, message, status)` pattern
- Four exception handlers: AppError, RequestValidation, HTTP, catch-all
- JSON format: `{"error": {"code": ..., "message": ..., "details": ...}}`
- No services bypass the pattern (zero `raise HTTPException` outside errors.py)
- Catch-all returns generic 500 without stack traces
- All specific catches use typed exceptions, not bare `except:`

No changes needed for error handling standardization.
