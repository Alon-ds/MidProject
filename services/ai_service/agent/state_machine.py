"""DF-071: Agent conversation state machine.

Deterministic state transitions for the parking assistant conversation flow.
Handles changed destination/budget/time, session expiration, stale tool responses.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta


class ConversationState(str, enum.Enum):
    INITIAL = "initial"
    MISSING_INFO = "missing_info"
    CLARIFICATION = "clarification"
    SEARCHING = "searching"
    RESULTS = "results"
    QUOTING = "quoting"
    PENDING_CONFIRMATION = "pending_confirmation"
    ACTION_SUCCESS = "action_success"
    ACTION_FAILED = "action_failed"
    EXPIRED = "expired"


class MissingField(str, enum.Enum):
    DESTINATION = "destination"
    START_TIME = "start_time"
    END_TIME = "end_time"
    LISTING_ID = "listing_id"


QUOTE_TTL = timedelta(minutes=15)
SESSION_TTL = timedelta(hours=1)
STALE_RESULTS_TTL = timedelta(minutes=10)


@dataclass
class ConversationContext:
    state: ConversationState = ConversationState.INITIAL
    destination_lat: float | None = None
    destination_lon: float | None = None
    start_at: str | None = None
    end_at: str | None = None
    max_price: float | None = None
    selected_listing_id: str | None = None
    quote_id: str | None = None
    quote_expires_at: datetime | None = None
    last_search_at: datetime | None = None
    session_started_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    missing_fields: list[MissingField] = field(default_factory=list)

    @property
    def is_session_expired(self) -> bool:
        return datetime.now(UTC) - self.session_started_at > SESSION_TTL

    @property
    def is_quote_expired(self) -> bool:
        if self.quote_expires_at is None:
            return True
        return datetime.now(UTC) > self.quote_expires_at

    @property
    def are_results_stale(self) -> bool:
        if self.last_search_at is None:
            return True
        return datetime.now(UTC) - self.last_search_at > STALE_RESULTS_TTL

    @property
    def has_search_params(self) -> bool:
        return all(
            [
                self.destination_lat is not None,
                self.destination_lon is not None,
                self.start_at is not None,
                self.end_at is not None,
            ]
        )


def compute_missing_fields(ctx: ConversationContext) -> list[MissingField]:
    missing: list[MissingField] = []
    if ctx.destination_lat is None or ctx.destination_lon is None:
        missing.append(MissingField.DESTINATION)
    if ctx.start_at is None:
        missing.append(MissingField.START_TIME)
    if ctx.end_at is None:
        missing.append(MissingField.END_TIME)
    return missing


def transition(ctx: ConversationContext, event: str) -> ConversationState:
    """Deterministic state transition based on current state and event."""
    if ctx.is_session_expired:
        return ConversationState.EXPIRED

    transitions: dict[tuple[ConversationState, str], ConversationState] = {
        (ConversationState.INITIAL, "user_message"): ConversationState.INITIAL,
        (ConversationState.INITIAL, "search_requested"): ConversationState.SEARCHING,
        (ConversationState.INITIAL, "missing_info"): ConversationState.MISSING_INFO,
        (ConversationState.MISSING_INFO, "info_provided"): ConversationState.INITIAL,
        (ConversationState.MISSING_INFO, "search_requested"): ConversationState.SEARCHING,
        (ConversationState.SEARCHING, "results_received"): ConversationState.RESULTS,
        (ConversationState.SEARCHING, "search_failed"): ConversationState.ACTION_FAILED,
        (ConversationState.RESULTS, "quote_requested"): ConversationState.QUOTING,
        (ConversationState.RESULTS, "new_search"): ConversationState.SEARCHING,
        (ConversationState.RESULTS, "destination_changed"): ConversationState.INITIAL,
        (ConversationState.RESULTS, "budget_changed"): ConversationState.SEARCHING,
        (ConversationState.RESULTS, "time_changed"): ConversationState.SEARCHING,
        (ConversationState.QUOTING, "quote_received"): ConversationState.PENDING_CONFIRMATION,
        (ConversationState.QUOTING, "quote_failed"): ConversationState.RESULTS,
        (
            ConversationState.PENDING_CONFIRMATION,
            "user_confirmed",
        ): ConversationState.ACTION_SUCCESS,
        (ConversationState.PENDING_CONFIRMATION, "user_declined"): ConversationState.RESULTS,
        (ConversationState.PENDING_CONFIRMATION, "quote_expired"): ConversationState.RESULTS,
        (ConversationState.PENDING_CONFIRMATION, "destination_changed"): ConversationState.INITIAL,
        (ConversationState.ACTION_SUCCESS, "new_search"): ConversationState.INITIAL,
        (ConversationState.ACTION_FAILED, "retry"): ConversationState.SEARCHING,
        (ConversationState.ACTION_FAILED, "new_search"): ConversationState.INITIAL,
        (ConversationState.EXPIRED, "new_session"): ConversationState.INITIAL,
    }

    return transitions.get(
        (ctx.state, event),
        ctx.state,
    )
