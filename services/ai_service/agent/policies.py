"""DF-070: Deterministic action policies.

Separates LLM reasoning from deterministic execution rules. The LLM decides
*what* the user wants; policies enforce *whether* it is allowed and *what
confirmation* is needed. An LLM response must never bypass backend auth.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass


class ActionType(str, enum.Enum):
    SEARCH = "search"
    GET_TARIFF = "get_tariff"
    GET_ROUTINE = "get_routine"
    LEGAL_SEARCH = "legal_search"
    CREATE_QUOTE = "create_quote"
    CREATE_HOLD = "create_hold"
    CANCEL_BOOKING = "cancel_booking"
    SAVE_ROUTINE = "save_routine"
    DELETE_ROUTINE = "delete_routine"
    CREATE_APPEAL_DRAFT = "create_appeal_draft"


class ConfirmationLevel(str, enum.Enum):
    NONE = "none"
    INFORM = "inform"
    EXPLICIT = "explicit"


@dataclass(frozen=True)
class ActionPolicy:
    action: ActionType
    confirmation: ConfirmationLevel
    is_destructive: bool
    is_financial: bool
    requires_auth: bool
    side_effects: str


POLICIES: dict[ActionType, ActionPolicy] = {
    ActionType.SEARCH: ActionPolicy(
        action=ActionType.SEARCH,
        confirmation=ConfirmationLevel.NONE,
        is_destructive=False,
        is_financial=False,
        requires_auth=True,
        side_effects="none",
    ),
    ActionType.GET_TARIFF: ActionPolicy(
        action=ActionType.GET_TARIFF,
        confirmation=ConfirmationLevel.NONE,
        is_destructive=False,
        is_financial=False,
        requires_auth=True,
        side_effects="none",
    ),
    ActionType.GET_ROUTINE: ActionPolicy(
        action=ActionType.GET_ROUTINE,
        confirmation=ConfirmationLevel.NONE,
        is_destructive=False,
        is_financial=False,
        requires_auth=True,
        side_effects="none",
    ),
    ActionType.LEGAL_SEARCH: ActionPolicy(
        action=ActionType.LEGAL_SEARCH,
        confirmation=ConfirmationLevel.NONE,
        is_destructive=False,
        is_financial=False,
        requires_auth=True,
        side_effects="none",
    ),
    ActionType.CREATE_QUOTE: ActionPolicy(
        action=ActionType.CREATE_QUOTE,
        confirmation=ConfirmationLevel.INFORM,
        is_destructive=False,
        is_financial=False,
        requires_auth=True,
        side_effects="creates_quote_record",
    ),
    ActionType.CREATE_HOLD: ActionPolicy(
        action=ActionType.CREATE_HOLD,
        confirmation=ConfirmationLevel.EXPLICIT,
        is_destructive=False,
        is_financial=True,
        requires_auth=True,
        side_effects="prepares_booking_hold",
    ),
    ActionType.CANCEL_BOOKING: ActionPolicy(
        action=ActionType.CANCEL_BOOKING,
        confirmation=ConfirmationLevel.EXPLICIT,
        is_destructive=True,
        is_financial=True,
        requires_auth=True,
        side_effects="cancels_booking_triggers_refund",
    ),
    ActionType.SAVE_ROUTINE: ActionPolicy(
        action=ActionType.SAVE_ROUTINE,
        confirmation=ConfirmationLevel.INFORM,
        is_destructive=False,
        is_financial=False,
        requires_auth=True,
        side_effects="creates_routine_record",
    ),
    ActionType.DELETE_ROUTINE: ActionPolicy(
        action=ActionType.DELETE_ROUTINE,
        confirmation=ConfirmationLevel.EXPLICIT,
        is_destructive=True,
        is_financial=False,
        requires_auth=True,
        side_effects="deletes_routine_record",
    ),
    ActionType.CREATE_APPEAL_DRAFT: ActionPolicy(
        action=ActionType.CREATE_APPEAL_DRAFT,
        confirmation=ConfirmationLevel.INFORM,
        is_destructive=False,
        is_financial=False,
        requires_auth=True,
        side_effects="creates_draft_record",
    ),
}

TOOL_TO_ACTION: dict[str, ActionType] = {
    "search_parking": ActionType.SEARCH,
    "get_tariff_rules": ActionType.GET_TARIFF,
    "get_routine": ActionType.GET_ROUTINE,
    "search_legal_guidance": ActionType.LEGAL_SEARCH,
    "get_quote": ActionType.CREATE_QUOTE,
    "create_hold": ActionType.CREATE_HOLD,
}


def get_policy(tool_name: str) -> ActionPolicy | None:
    action = TOOL_TO_ACTION.get(tool_name)
    if action is None:
        return None
    return POLICIES.get(action)


def requires_confirmation(tool_name: str) -> bool:
    policy = get_policy(tool_name)
    if policy is None:
        return False
    return policy.confirmation == ConfirmationLevel.EXPLICIT


def is_financial(tool_name: str) -> bool:
    policy = get_policy(tool_name)
    return policy is not None and policy.is_financial


def is_destructive(tool_name: str) -> bool:
    policy = get_policy(tool_name)
    return policy is not None and policy.is_destructive
