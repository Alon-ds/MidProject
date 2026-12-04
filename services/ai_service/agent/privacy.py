"""DF-072: Agent memory and privacy controls.

Defines boundaries between conversation history, saved preferences, routines,
and temporary context. Ensures user data can be edited/deleted and prevents
cross-user leakage.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass


class DataCategory(str, enum.Enum):
    CONVERSATION_HISTORY = "conversation_history"
    SAVED_PREFERENCES = "saved_preferences"
    EXPLICIT_ROUTINES = "explicit_routines"
    TEMPORARY_CONTEXT = "temporary_context"


@dataclass(frozen=True)
class DataRetentionPolicy:
    category: DataCategory
    persisted: bool
    user_editable: bool
    user_deletable: bool
    cross_session: bool
    description: str


RETENTION_POLICIES: dict[DataCategory, DataRetentionPolicy] = {
    DataCategory.CONVERSATION_HISTORY: DataRetentionPolicy(
        category=DataCategory.CONVERSATION_HISTORY,
        persisted=False,
        user_editable=False,
        user_deletable=True,
        cross_session=False,
        description="In-memory LangGraph checkpoint, lost on restart. "
        "Scoped by user_id:conversation_id. Never shared across users.",
    ),
    DataCategory.SAVED_PREFERENCES: DataRetentionPolicy(
        category=DataCategory.SAVED_PREFERENCES,
        persisted=False,
        user_editable=False,
        user_deletable=False,
        cross_session=False,
        description="Not implemented. No user preferences are persisted by the agent. "
        "Future implementation must require explicit user opt-in.",
    ),
    DataCategory.EXPLICIT_ROUTINES: DataRetentionPolicy(
        category=DataCategory.EXPLICIT_ROUTINES,
        persisted=True,
        user_editable=True,
        user_deletable=True,
        cross_session=True,
        description="Stored in the user_service DB, scoped by user_id. "
        "CRUD via /v1/routines endpoints. User has full control.",
    ),
    DataCategory.TEMPORARY_CONTEXT: DataRetentionPolicy(
        category=DataCategory.TEMPORARY_CONTEXT,
        persisted=False,
        user_editable=False,
        user_deletable=False,
        cross_session=False,
        description="Per-request AgentContext: auth token, user_id, transport. "
        "Discarded after the request completes.",
    ),
}


def validate_user_isolation(user_id: uuid.UUID, thread_id: str) -> bool:
    """Thread IDs must be prefixed with the user's UUID to prevent cross-user access."""
    return thread_id.startswith(str(user_id) + ":")


def scrub_user_data_from_response(response: str, user_id: uuid.UUID) -> str:
    """Remove the user's UUID from agent responses to avoid accidental leakage."""
    return response.replace(str(user_id), "[user]")


# What the agent must NEVER persist without explicit opt-in:
NEVER_PERSIST = frozenset(
    {
        "exact_home_address",
        "exact_work_address",
        "vehicle_registration",
        "payment_details",
        "personal_schedule_patterns",
        "location_history",
    }
)
