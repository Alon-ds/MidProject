# DF-069 AI Agent Tool Registry

Date: 2026-12-04
Branch: claude/advanced-engineering-sprint
Status: VERIFIED_OFFLINE

## Tools

### search_parking

| Field | Value |
|-------|-------|
| Purpose | Search public lots and private listings near a destination |
| Parameters | `destination_lat` (float), `destination_lon` (float), `start_at` (ISO 8601), `end_at` (ISO 8601), `radius_m` (int, default 800, max 5000), `max_price` (float, optional) |
| Permissions | Authenticated user (token forwarded) |
| Side effects | None (read-only) |
| Confirmation | Not required |
| Idempotent | Yes |
| Error handling | Partial results when one provider fails; full error when both fail |
| Timeout | 10s per downstream call |
| Retry | No automatic retry; LLM may retry on error |

### get_tariff_rules

| Field | Value |
|-------|-------|
| Purpose | Fetch current tariffs, opening hours, and notes for a specific public lot |
| Parameters | `lot_id` (str, alphanumeric) |
| Permissions | Authenticated user |
| Side effects | None (read-only) |
| Confirmation | Not required |
| Idempotent | Yes |
| Error handling | ToolError on invalid ID or service failure |
| Timeout | 10s |
| Retry | None |

### search_legal_guidance

| Field | Value |
|-------|-------|
| Purpose | RAG search over legal/regulatory documents for parking rental questions |
| Parameters | `question` (str) |
| Permissions | None beyond auth |
| Side effects | None (read-only) |
| Confirmation | Not required |
| Idempotent | Yes |
| Error handling | Falls back to "index unavailable" message |
| Timeout | Default (no explicit cap beyond graph-level 30s) |
| Retry | None |

### get_routine

| Field | Value |
|-------|-------|
| Purpose | Retrieve the user's saved parking routines |
| Parameters | None |
| Permissions | Authenticated user (reads only their data) |
| Side effects | None (read-only) |
| Confirmation | Not required |
| Idempotent | Yes |
| Error handling | ToolError on service failure |
| Timeout | 10s |
| Retry | None |

### get_quote

| Field | Value |
|-------|-------|
| Purpose | Request a price quote for a private listing time slot |
| Parameters | `listing_id` (UUID), `start_at` (ISO 8601), `end_at` (ISO 8601) |
| Permissions | Authenticated user |
| Side effects | Creates a Quote record (time-limited, auto-expires) |
| Confirmation | Not required (quote is not a commitment) |
| Idempotent | No (creates a new quote each call) |
| Error handling | ToolError on invalid listing, unavailable time |
| Timeout | 10s |
| Retry | None |

### create_hold

| Field | Value |
|-------|-------|
| Purpose | Prepare a booking hold pending explicit user confirmation in the UI |
| Parameters | `quote_id` (UUID) |
| Permissions | Authenticated user |
| Side effects | Returns a `pending_action` for UI confirmation; does NOT create a booking |
| Confirmation | **Required** — booking only happens when user confirms in the frontend |
| Idempotent | Yes (returns same pending action) |
| Error handling | ToolError on invalid quote |
| Timeout | 10s |
| Retry | None |

## Findings

### No overlapping tools
Each tool has a distinct purpose. No ambiguity between search_parking and
get_tariff_rules (one searches, the other gets details for a specific lot).

### Key architectural property
The agent CANNOT create bookings directly. `create_hold` only returns a
`pending_action` that the frontend presents for user confirmation. The actual
POST /v1/bookings is called by the frontend, not the agent.

### Potential improvements
1. **Missing cancel tool**: the agent cannot cancel bookings for the user.
   Currently users must use the UI directly.
2. **Missing routine CRUD**: only `get_routine` exists; no create/update/delete.
   Users manage routines through the user service UI.
3. **No lot detail tool**: `get_tariff_rules` only returns pricing. A general
   `get_lot_details` might be useful for capacity, address, etc.
