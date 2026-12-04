# DF-053: API Contract Audit

**Date:** 2026-12-04
**Status:** VERIFIED_OFFLINE

## Method

Compared Pydantic response/request schemas (`services/shared/schemas/`) against
TypeScript interfaces (`frontend/src/types/index.ts`) and API client calls
(`frontend/src/api/services.ts`), field by field.

## Findings

### 1. Schema Drift Detected

| Domain | Field / Type | Python (Pydantic) | TypeScript | Severity |
|--------|-------------|-------------------|------------|----------|
| `Listing` | `city` field in `ListingCreate` | Present (`city: str = DEFAULT_CITY`) | **Missing** (TS `ListingCreate` lacks `city`) | Low (server defaults) |
| `Listing` | `vehicle_limits` in `ListingCreate` | Present (`dict[str, Any] \| None`) | **Missing** | Low (optional, server defaults to None) |
| `ListingUpdate` | Entire schema | Exists (supports `access_type`, `state`, `vehicle_limits`, `availability_windows`) | **Not modelled** -- frontend sends bare `{ state }` via `setListingState` | Medium -- frontend cannot send `availability_windows` updates through `setListingState` |
| `Routine` | `city` field in `RoutineCreate` | Not in create schema (server defaults) | Also absent | OK |
| `AppealFieldsUpdate` | `violation_date` | Python: `date` (ISO date, no time) | TS: `string` | Low (compatible at wire level) |
| `AppealFieldsUpdate` | `payment_deadline` | Python: `date \| None` | TS: `string \| null` | Low (compatible at wire level) |
| `Appeal` | `deadline.deadline` | Python `DeadlineOut.deadline: date` | TS: `string` | Low (JSON date is a string) |
| `Appeal` | `autofill_sites` | Python: `list[str]` | TS: `("demo" \| "authority")[]` | Low (TS is stricter, good) |
| `Lot` | `freshness_minutes` | Python: `float \| None` | TS: `number \| null` | OK |

### 2. Missing Frontend Coverage

- `ListingUpdate` is never sent from the frontend API client. The `setListingState`
  function sends only `{ state }` and cannot update `availability_windows`,
  `access_type`, or `vehicle_limits`. If the HostPage needs these, a dedicated
  method is needed.
- `RankedOption` (search schema) has no TS counterpart -- not consumed by frontend.

### 3. URL Path Consistency

All frontend API paths in `services.ts` match the FastAPI route prefixes exactly.
No mismatched endpoints found.

### 4. Serialisation Conventions

- `Decimal` fields (prices, totals) are serialised as JSON strings by FastAPI.
  TypeScript correctly types these as `string`. Consistent.
- `uuid.UUID` fields are serialised as strings. TS types them as `string`. Consistent.
- `datetime` fields come through as ISO-8601 strings. TS types them as `string`. Consistent.
- `date` fields (appeal dates) serialise as `"YYYY-MM-DD"` strings. TS types as `string`. Consistent.

### 5. Auto-Generation Feasibility

**Can frontend contracts be generated from OpenAPI?**

Yes, but with caveats:
- FastAPI auto-generates OpenAPI 3.1 schemas at `/openapi.json` per service.
- Tools like `openapi-typescript` can produce TS types from these schemas.
- **Blocker:** There are 6 independent services, each with its own OpenAPI doc.
  The frontend proxy merges them under path prefixes. A build step would need to
  fetch all 6 schemas and merge them, or generate per-service type files.
- **Recommendation:** Add a CI step that generates TS types from the running
  OpenAPI schemas and diffs against `types/index.ts`. This catches drift
  automatically without replacing the hand-written types.

### 6. Contract Regression Test

Added `tests/contract/test_schema_fields.py` -- a pure-Python test that
introspects Pydantic model fields and asserts they match a pinned field list.
Any schema change that adds, removes, or renames a field will fail this test,
forcing an update to the TS types as well.

## Remediation

| Issue | Action | Risk |
|-------|--------|------|
| `ListingCreate` missing `city` + `vehicle_limits` in TS | Add optional fields to TS interface | None |
| `ListingUpdate` not modelled in TS | Add `ListingUpdate` interface and `updateListing` API method | Low |
| No auto-drift detection | Add CI schema snapshot test | None |

## Impact

Low overall. The frontend works because missing fields have server defaults
and the main drift is optional fields. The `ListingUpdate` gap is the most
significant -- it limits host functionality from the UI.
